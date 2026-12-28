"""The PostgreSQL adapter, concurrency exercise and destructive recovery controls."""

import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from multiprocessing import get_context
from pathlib import Path
from threading import Barrier

import psycopg
from psycopg.types.json import Jsonb

from examples.theatre.cases import BUY, CLEANUP, FIRST, NEXT
from examples.theatre.reservations import Build, Command, Seat, transition

DDL = """
create table inventory (
    id integer primary key,
    state jsonb not null default '{}',
    revision integer not null default 0
);
create table dispatch (
    seat integer references inventory,
    revision integer not null,
    state jsonb not null,
    primary key (seat,revision)
);
create table tickets (
    seat integer primary key references inventory,
    holder text not null
);
create table board (
    seat integer primary key references inventory,
    revision integer not null,
    state jsonb not null
);
"""
CONFIRM = Command(42, "Confirm", "Jo", "H1")


def apply(db, key: int, cmd: Command) -> str:
    """The caller owns the transaction, including the receipt and event."""
    row = db.execute(
        "select state from inventory where id=%s for update", (key,)
    ).fetchone()
    if row is None:
        raise ValueError("Unknown seat")
    before = Seat(**row[0])
    seat, outcome = transition(before, cmd, Build.FIXED)
    if seat != before:
        db.execute(
            """with updated as (
                update inventory set state=%s, revision=revision+1 where id=%s
                returning id,revision,state
            ) insert into dispatch select * from updated""",
            (Jsonb(asdict(seat)), key),
        )
        if outcome == "Ticket issued":
            db.execute("insert into tickets values(%s,%s)", (key, cmd.hold))
    return outcome


def snapshot(db, key):
    row = db.execute(
        """select i.state,i.revision,t.holder,
         (select count(*) from dispatch d where d.seat=i.id)
        from inventory i left join tickets t on t.seat=i.id where i.id=%s""",
        (key,),
    ).fetchone()
    return {"seat": row[0], "revision": row[1], "ticket": row[2], "events": row[3]}


def verify(condition, issue):
    if not condition:
        raise ValueError(issue)


def transact(params, seat, cmd):
    with psycopg.connect(**params) as db:
        return apply(db, seat, cmd)


def inspect(params, seat):
    with psycopg.connect(**params) as db:
        return snapshot(db, seat)


def _worker(params):
    transact(params, 2, CONFIRM)
    os._exit(73)  # Exit after COMMIT, before returning an acknowledgement.


def _restart_private(params):
    # Only the fixture created by durable.cluster() can reach this call.
    socket = Path(params["host"]).resolve()
    folder = socket / "db"
    verify(socket.name.startswith("ri-drill-"), "Refusing a non-drill socket")
    with psycopg.connect(**params) as db:
        directory, addresses = db.execute(
            "select current_setting('data_directory'),current_setting('listen_addresses')"
        ).fetchone()
        verify(
            not addresses
            and folder == Path(directory).resolve()
            and folder.parent == socket
            and not folder.is_symlink(),
            "Private socket cluster required",
        )
    subprocess.run(
        [
            "pg_ctl",
            "-D",
            str(folder),
            "-l",
            str(folder / "log"),
            "-m",
            "fast",
            "-w",
            "restart",
        ],
        check=True,
        timeout=45,
        stdout=subprocess.DEVNULL,
    )


def interruption(params):
    transact(params, 1, FIRST)
    held = inspect(params, 1)
    pending = psycopg.connect(**params)
    try:
        result = apply(pending, 1, CONFIRM)
        verify(
            result == "Ticket issued" and snapshot(pending, 1)["ticket"] == "H1",
            "Missing uncommitted ticket",
        )
        _restart_private(params)
        disconnected = False
        try:
            pending.commit()
        except psycopg.OperationalError:
            disconnected = True
    finally:
        pending.close()
    recovered = inspect(params, 1)
    verify(
        disconnected and recovered == held and recovered["ticket"] is None,
        "Uncommitted purchase survived restart",
    )
    retry = transact(params, 1, CONFIRM)
    final = inspect(params, 1)
    verify(
        retry == "Ticket issued" and final["ticket"] == "H1" and final["events"] == 2,
        "Retry did not issue exactly one ticket",
    )
    return {
        "steps": [
            "Stock locked",
            "Restart before commit",
            "Hold recovered",
            "Retry issued one ticket",
        ],
        "measure": "1 ticket",
        "evidence": {
            "lost_connection": disconnected,
            "before": held,
            "recovered": recovered,
            "after": final,
        },
    }


def death(params):
    transact(params, 2, FIRST)
    worker = get_context("spawn").Process(target=_worker, args=(params,))
    worker.start()
    worker.join(20)
    if worker.is_alive():
        worker.kill()
        worker.join()
        raise TimeoutError("Worker failed to stop")
    committed = inspect(params, 2)
    verify(
        worker.exitcode == 73
        and committed["ticket"] == "H1"
        and committed["events"] == 2,
        "Worker did not commit before exit",
    )
    replay = transact(params, 2, CONFIRM)
    verify(
        replay == "Same ticket" and inspect(params, 2) == committed,
        "Worker replay changed durable state",
    )
    return {
        "steps": [
            "Ticket committed",
            "Worker exited with code 73",
            "Confirmation retried",
            "Original ticket returned",
        ],
        "measure": "1 receipt",
        "evidence": {"exit": worker.exitcode, "replay": replay, "committed": committed},
    }


def simultaneous(params):
    barrier = Barrier(8, timeout=10)

    def attempt(n):
        with psycopg.connect(**params) as db:
            barrier.wait()
            cmd = Command(0, "Reserve", f"Guest {n}", f"R{n}")
            return n, apply(db, 3, cmd)

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = dict(pool.map(attempt, range(8)))
    winners = [n for n, result in responses.items() if result == "Reserved"]
    verify(
        len(winners) == 1 and list(responses.values()).count("Unavailable") == 7,
        "Duplicate or missing successful reservation",
    )
    ticket = f"R{winners[0]}"
    purchased = transact(
        params, 3, Command(30, "Confirm", f"Guest {winners[0]}", ticket)
    )
    final = inspect(params, 3)
    verify(
        purchased == "Ticket issued"
        and final["ticket"] == ticket
        and final["events"] == 2,
        "Race returned the wrong winner",
    )
    return {
        "steps": [
            "Eight sessions ready",
            "One seat requested",
            "Seven requests rejected",
            "Winner confirmed",
        ],
        "measure": "1 of 8",
        "evidence": {"results": list(responses.values()), "final": final},
    }


def reordered(params):
    outcomes = [transact(params, 4, c) for c in (FIRST, NEXT, CLEANUP, BUY)]
    verify(
        outcomes == ["Reserved", "Reserved", "Ignored", "Ticket issued"],
        "Delayed expiry damaged reservation",
    )
    timeline = []
    with psycopg.connect(**params, autocommit=True) as db:
        for sequence in [3, 1, 3, 2]:
            if timeline:
                time.sleep(0.02)
            updated = db.execute(
                """insert into board
                select seat,revision,state from dispatch where seat=4 and revision=%s
                on conflict(seat) do update set state=excluded.state,revision=excluded.revision
                where board.revision < excluded.revision returning revision""",
                (sequence,),
            ).fetchone()
            current, sold = db.execute(
                "select revision,state->>'sold' from board where seat=4"
            ).fetchone()
            timeline.append(
                {"delivered": sequence, "accepted": bool(updated), "displayed": current}
            )
            verify(
                current == 3 and sold == "true", "A stale event reopened a sold seat"
            )
        verify(sum(s["accepted"] for s in timeline) == 1, "Duplicate projection")
        verify(snapshot(db, 4)["events"] == 3, "Expiry wrote an extra event")
    return {
        "steps": [
            "Sale arrived first",
            "Old hold delayed",
            "Sale delivered again",
            "Board stayed sold",
        ],
        "measure": "0 reversals",
        "evidence": {"timeline": timeline, "outcomes": outcomes},
    }


def run_drills(params):
    with psycopg.connect(**params) as db:
        db.execute(DDL)
        db.execute("insert into inventory (id) select generate_series(1,4)")
    return [
        {"title": title, "description": description, **check(params)}
        for title, description, check in (
            (
                "Database restart",
                "Restart PostgreSQL during confirmation. Only the committed hold should survive.",
                interruption,
            ),
            (
                "Worker exit",
                "Stop the checkout worker immediately after its commit, before the customer receives a reply.",
                death,
            ),
            (
                "Eight buyers",
                "Release eight independent connections together. Each tries to reserve the last seat.",
                simultaneous,
            ),
            (
                "Delayed delivery",
                "Project versions 3, 1, 3 and 2 in that order, pausing 20 ms between deliveries.",
                reordered,
            ),
        )
    ]
