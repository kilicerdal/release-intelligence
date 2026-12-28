"""Destructive fault drills are confined to a private, newly initialized PostgreSQL cluster."""

import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from random import Random
from threading import Event
from time import perf_counter

import psycopg
from psycopg import sql

from artifacts import sha
from assurance.lab.benchmark import percentile
from assurance.replay import encoded

SEED = 8461
SCHEMA = """
create table wallets(id int primary key, cents int not null check(cents>=0));
create table transfers(id int primary key, wallet int references wallets, amount int not null check(amount>0),
    status text not null default 'pending' check(status in ('pending','debited','settled')));
create table postings(payment int primary key references transfers, cents int not null);
create table outbox(id bigint generated always as identity primary key, payment int references transfers, kind text not null,
    unique(payment,kind));
create table delivered(event bigint primary key references outbox);
create table receipts(payment int primary key references transfers, state text not null);
create table collection(run int primary key, stored text not null);
"""


@contextmanager
def cluster():
    with tempfile.TemporaryDirectory(prefix="ri-drill-") as folder:
        data = Path(folder) / "db"

        def pg(*cmd):
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, timeout=45)

        pg(
            "initdb",
            "-D",
            str(data),
            "-U",
            "drill",
            "--auth-local=trust",
            "--auth-host=reject",
            "--locale=C",
            "-E",
            "UTF8",
        )
        pg(
            "pg_ctl",
            "-D",
            str(data),
            "-l",
            str(data / "log"),
            "-o",
            f"-h '' -k '{folder}' -c max_connections=24",
            "-w",
            "start",
        )
        try:
            yield {
                "host": folder,
                "dbname": "postgres",
                "user": "drill",
                "connect_timeout": 5,
                "options": "-c statement_timeout=6000",
            }
        finally:
            pg("pg_ctl", "-D", str(data), "-m", "fast", "-w", "stop")


def seed(db, key, amount=2500):
    db.execute("insert into wallets values (%s,100000)", (key,))
    db.execute(
        "insert into transfers(id,wallet,amount) values (%s,%s,%s)", (key, key, amount)
    )


def settle(params, key, crash=False):
    # This transaction commits a debit and its event as a unit. A receipt is separate.
    with psycopg.connect(**params) as db:
        wallet, amount, status = db.execute(
            "select wallet,amount,status from transfers where id=%s for update", (key,)
        ).fetchone()
        if status == "pending":
            if not db.execute(
                "update wallets set cents=cents-%s where id=%s and cents>=%s returning id",
                (amount, wallet, amount),
            ).fetchone():
                return "declined"
            db.execute("insert into postings values(%s,%s)", (key, amount))
            db.execute("update transfers set status='debited' where id=%s", (key,))
            db.execute("insert into outbox(payment,kind) values(%s,'debited')", (key,))
    if crash:
        os._exit(73)
    with psycopg.connect(**params) as db:
        if db.execute(
            "update transfers set status='settled' where id=%s and status='debited' returning id",
            (key,),
        ).fetchone():
            db.execute("insert into outbox(payment,kind) values(%s,'settled')", (key,))
        return db.execute(
            "select status from transfers where id=%s", (key,)
        ).fetchone()[0]


def snapshot(params, key=1):
    with psycopg.connect(**params) as db:
        status, balance, n, events = db.execute(
            """select t.status,w.cents,
         (select count(*) from postings where payment=t.id),(select count(*) from outbox where payment=t.id)
         from transfers t join wallets w on t.wallet=w.id where t.id=%s""",
            (key,),
        ).fetchone()
    return {"state": status, "balance": balance, "debits": n, "events": events}


def crash_drill(params):
    with psycopg.connect(**params) as db:
        db.execute(SCHEMA)
        seed(db, 1, 100000)
    worker = [sys.executable, "-m", "assurance.lab.durable"]

    def process(mode):
        return subprocess.run(
            [*worker, mode, params["host"]], timeout=20, check=False
        ).returncode

    code = process("crash")
    before = snapshot(params)
    if code != 73 or before != {
        "state": "debited",
        "balance": 0,
        "debits": 1,
        "events": 1,
    }:
        raise AssertionError(before)
    started = perf_counter()
    if process("recover") != 0:
        raise RuntimeError("Restart failed")
    after = snapshot(params)
    ms = round((perf_counter() - started) * 1000, 2)
    if (
        settle(params, 1) != "settled"
        or after != snapshot(params)
        or after != {"state": "settled", "debits": 1, "balance": 0, "events": 2}
    ):
        raise AssertionError(after)
    return {
        "exit": code,
        "payment": 1,
        "amount": 100000,
        "at_commit": before,
        "after_restart": after,
        "after_retry": snapshot(params),
        "recovery_ms": ms,
    }


def consume(db, event):
    # A reader records the event and projects a monotonic terminal state in one transaction.
    if not db.execute(
        "insert into delivered values(%s) on conflict do nothing returning event",
        (event,),
    ).fetchone():
        return False
    db.execute(
        """insert into receipts select payment,kind from outbox where id=%s
        on conflict(payment) do update set state=excluded.state where receipts.state!='settled'""",
        (event,),
    )
    return True


def events(params, seed_value=SEED):
    with psycopg.connect(**params, autocommit=True) as db:
        first, last = db.execute(
            "select id,kind from outbox where payment=1 order by id"
        ).fetchall()
        order = [last, first, last, first]
        Random(seed_value).shuffle(order)
        order = [last, *order, first]
        log = []
        for tick, (event, kind) in enumerate(order):
            with db.transaction():
                applied = consume(db, event)
                projection = db.execute(
                    "select state from receipts where payment=1"
                ).fetchone()[0]
                if projection != "settled":
                    raise AssertionError("Terminal state reversed")
                log.append(
                    {
                        "tick_ms": tick * 250,
                        "event": event,
                        "kind": kind,
                        "applied": applied,
                        "state": projection,
                    }
                )
    # Smallest witness for a last-write-wins projection, kept as a negative control.
    witness = [last[1], first[1]]
    if sum(r["applied"] for r in log) != 2 or snapshot(params)["debits"] != 1:
        raise AssertionError(log)
    return {
        "seed": seed_value,
        "timeline": log,
        "negative_control": witness,
        "naive_final": witness[-1],
        "correct_final": projection,
    }


def financial(db):
    rows = {}
    for name, cols in {
        "wallets": "id,cents",
        "transfers": "id,wallet,amount,status",
        "postings": "payment,cents",
        "outbox": "id,payment,kind",
        "delivered": "event",
        "receipts": "payment,state",
    }.items():
        rows[name] = db.execute(
            sql.SQL("SELECT {} FROM {} ORDER BY 1").format(
                sql.SQL(",").join(map(sql.Identifier, cols.split(","))),
                sql.Identifier(name),
            )
        ).fetchall()
    return {
        "digest": sha(encoded(rows)),
        "accounts": len(rows["wallets"]),
        "balance": sum(r[1] for r in rows["wallets"]),
        "payments": [r[0] for r in rows["transfers"]],
        "audit": len(rows["outbox"]),
    }


def migration(params):
    with psycopg.connect(**params, autocommit=True) as db:
        seed(db, 2)
        settle(params, 2)
        before = financial(db)
        path = Path(params["host"]) / "restore.dump"
        subprocess.run(
            [
                "pg_dump",
                "-h",
                params["host"],
                "-U",
                "drill",
                "-Fc",
                "-f",
                str(path),
                "postgres",
            ],
            check=True,
            timeout=30,
        )
        point = datetime.now(UTC).isoformat()
        db.execute("alter table transfers add column amount_cents int")
        db.execute("update transfers set amount_cents=amount where id=1")
        legacy = db.execute("select amount from transfers order by id").fetchall()
        current = db.execute(
            "select coalesce(amount_cents,amount) from transfers order by id"
        ).fetchall()
        if legacy != current:
            raise AssertionError("Mixed clients disagree")
        try:
            with db.transaction():
                db.execute(
                    "alter table transfers alter column amount_cents set not null"
                )
        except psycopg.errors.NotNullViolation:
            pass
        else:
            raise AssertionError("Premature constraint allowed")

        def backfill():
            return db.execute(
                "update transfers set amount_cents=amount where amount_cents is null"
            ).rowcount

        updated = [backfill(), backfill()]
        if updated != [1, 0] or financial(db) != before:
            raise AssertionError("Unsafe backfill")
        db.execute("update wallets set cents=cents+1 where id=2")
        if financial(db) == before:
            raise AssertionError("Lost corruption control")
        started = perf_counter()
        db.execute("create database recovered")
        subprocess.run(
            [
                "pg_restore",
                "--exit-on-error",
                "-h",
                params["host"],
                "-U",
                "drill",
                "-d",
                "recovered",
                str(path),
            ],
            check=True,
            timeout=30,
        )
        with psycopg.connect(**{**params, "dbname": "recovered"}) as recovered:
            after = financial(recovered)
        if before != after:
            raise AssertionError("Unverified restore")
        return {
            "constraint_blocked": True,
            "client_amounts": [r[0] for r in legacy],
            "backfill_updates": updated,
            "snapshot": before,
            "recovered": after,
            "dump_sha256": sha(path.read_bytes()),
            "restore_ms": round((perf_counter() - started) * 1000, 2),
            "point": point,
        }


def stress(params, retries, base, seed_value=SEED, workers=6, count=24):
    if not (1 <= workers <= 8 and 1 <= count <= 64 and 1 <= retries <= 8):
        raise ValueError("Load bounds exceeded")
    rng = Random(seed_value)
    amounts = [rng.choice([1, 2500, 50001, 100000]) for _ in range(count)]
    with psycopg.connect(**params) as db:
        for k, v in enumerate(amounts, base):
            seed(db, k, v)
    schedule = [k for k in range(base, base + count) for _ in range(retries)]
    rng.shuffle(schedule)

    def work(key, queued):
        started = perf_counter()
        try:
            ok = settle(params, key) == "settled"
        except psycopg.Error:
            ok = False
        return (started - queued) * 1000, (perf_counter() - started) * 1000, ok

    started = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = [pool.submit(work, key, perf_counter()) for key in schedule]
        metrics = [r.result(timeout=15) for r in results]
    elapsed = perf_counter() - started
    with psycopg.connect(**params) as db:
        rows = db.execute(
            """select t.id,w.cents,p.cents,t.status,(select count(*) from outbox where payment=t.id)
            from transfers t join wallets w on w.id=t.wallet left join postings p on t.id=p.payment
            where t.id>=%s and t.id<%s order by 1""",
            (base, base + count),
        ).fetchall()
    violations = sum(
        r != (k, 100000 - v, v, "settled", 2)
        for r, (k, v) in zip(rows, enumerate(amounts, base), strict=True)
    )
    return summary(metrics, elapsed, violations, workers, seed_value) | {
        "payments": count,
        "attempts": retries,
        "amounts_sha256": sha(encoded(amounts)),
    }


def summary(metrics, elapsed, violations, workers, seed):
    latency = [r[1] for r in metrics]
    errors = sum(not r[2] for r in metrics)
    return {
        "requests": len(metrics),
        "seconds": round(elapsed, 4),
        "throughput": round(len(metrics) / elapsed, 1),
        "p95_ms": round(percentile(latency, 0.95), 2),
        "p99_ms": round(percentile(latency, 0.99), 2),
        "queue_p95_ms": round(percentile([r[0] for r in metrics], 0.95), 2),
        "error_rate": round(errors / len(metrics), 5),
        "violations": violations,
        "workers": workers,
        "seed": seed,
        "passed": violations == 0 and errors == 0,
    }


def burst(params):
    # Stall the first consumer while others persist duplicates. No remote fallback.
    from assurance.lab.models import infer
    from assurance.lab.packets import packet, rules

    n = 24
    paused = Event()

    def take(k, queued):
        start = perf_counter()
        if k == 0:
            paused.wait(0.35)
        case = packet(k % n + 1)
        unavailable = infer(None, "offline", None, case)
        if unavailable["state"] != "Unavailable":
            raise AssertionError("Expected offline")
        digest = sha(encoded(rules(case)))
        with psycopg.connect(**params) as db:
            db.execute(
                "insert into collection values (%s,%s) on conflict do nothing",
                (k % n, digest),
            )
        if k == 5:
            paused.set()
        return (start - queued) * 1000, (perf_counter() - start) * 1000, True

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = [pool.submit(take, k, perf_counter()) for k in range(n * 2)]
        metrics = [r.result(timeout=10) for r in results]
    with psycopg.connect(**params) as db:
        rows = db.execute("select * from collection").fetchall()
    actual = dict(rows)
    violations = sum(
        actual.get(i) != sha(encoded(rules(packet(i + 1)))) for i in range(n)
    )
    return summary(metrics, perf_counter() - start, violations, 4, SEED) | {
        "unique": len(actual),
        "fallback": "Rules",
        "stalled": 1,
    }


def drill():
    with cluster() as params:
        result = {
            "crash": crash_drill(params),
            "events": events(params),
            "migration": migration(params),
        }
        restored = {**params, "dbname": "recovered"}
        result["load"] = {
            "ordinary": stress(restored, 1, 100),
            "storm": stress(restored, 5, 200),
            "burst": burst(restored),
        }
        if not all(m["passed"] for m in result["load"].values()):
            raise AssertionError(result["load"])
        return result


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(encoded(drill()).decode())
    else:
        mode, root = sys.argv[1:]
        if mode not in ("crash", "recover") or not Path(root).name.startswith(
            "ri-drill-"
        ):
            raise ValueError("Expected a temporary drill cluster")
        settle(
            {"host": root, "user": "drill", "dbname": "postgres", "connect_timeout": 5},
            1,
            mode == "crash",
        )
