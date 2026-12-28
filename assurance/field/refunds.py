"""Two real PostgreSQL writers, controlled lock order and independent receipts."""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from uuid import uuid4

from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from analysis_engine import connect

CAP = 10_000
WALLET = 6_000
PORTALS = (5_000, 4_000, 4_001)
POLICIES = ("candidate", "guarded")


def check_target():
    """Limit this interactive drill to native sockets and the bundled Compose DSN."""
    if os.getenv("PGHOSTADDR") or os.getenv("PGSERVICE"):
        raise ValueError("Unsupported database override")
    if url := os.getenv("RI_DATABASE_URL"):
        target = conninfo_to_dict(url)
        host = target.get("host", "")
        socket = host.startswith("/") and "," not in host
        compose = (
            host == "db"
            and target.get("port") == "5432"
            and target.get("dbname") == target.get("user") == "reviewer"
        )
        if "hostaddr" in target or "service" in target or not (socket or compose):
            raise ValueError("Expected a native socket or the demo database")


@contextmanager
def experiment():
    """Only our random schema is addressable. Remove it on success and failure."""
    check_target()
    schema = sql.Identifier("ri_refund_" + uuid4().hex)
    with connect() as owner, connect() as follower:
        if owner.info.backend_pid == follower.info.backend_pid:
            raise RuntimeError("Two PostgreSQL sessions required")
        for db in (owner, follower):
            db.autocommit = True
            db.execute("SET default_transaction_isolation = 'read committed'")
            db.execute("SET lock_timeout = '3s'")
            db.execute("SET statement_timeout = '5s'")
            db.execute("SET idle_in_transaction_session_timeout = '10s'")
            db.execute("SET synchronous_commit = on")
            db.execute(sql.SQL("SET search_path TO {}").format(schema))
        with owner.transaction():
            owner.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
            owner.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC").format(schema))
            owner.execute("""
                CREATE TABLE payment (
                    id integer PRIMARY KEY CHECK (id = 240),
                    remaining integer NOT NULL
                );
                CREATE TABLE journal (
                    position integer PRIMARY KEY CHECK (position IN (1, 2)),
                    channel text UNIQUE NOT NULL,
                    requested integer NOT NULL,
                    opening integer NOT NULL,
                    posted integer NOT NULL,
                    balance integer NOT NULL
                )
            """)
        try:
            yield owner, follower
        finally:
            with owner.transaction():
                owner.execute("DROP TABLE journal, payment")
                owner.execute(sql.SQL("DROP SCHEMA {}").format(schema))


def _balance(db):
    return db.execute("SELECT remaining FROM payment WHERE id = 240").fetchone()[0]


def _update(db, policy, amount, opening):
    # Both versions use the same row, so both must wait. Only the guarded version
    # lets PostgreSQL re-evaluate affordability against the latest row after waiting.
    start = time.monotonic_ns()
    if policy == "guarded":
        result = db.execute(
            """UPDATE payment SET remaining = remaining - %s
               WHERE id = 240 AND remaining >= %s RETURNING remaining""",
            (amount, amount),
        ).fetchone()
    elif policy == "candidate" and amount <= opening:
        result = db.execute(
            """UPDATE payment SET remaining = remaining - %s
               WHERE id = 240 RETURNING remaining""",
            (amount,),
        ).fetchone()
    else:
        raise ValueError("Unknown refund or request exceeds opening payment")
    elapsed = (time.monotonic_ns() - start) // 1_000
    return (amount, result[0], elapsed) if result else (0, _balance(db), elapsed)


def _wait_for_block(owner, follower, pending):
    deadline = time.monotonic() + 2
    while not pending.done() and time.monotonic() < deadline:
        observed = owner.execute(
            "SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))",
            (follower.info.backend_pid,),
        ).fetchone()[0]
        if observed:
            return
        time.sleep(0.001)
    raise RuntimeError("Required lock wait was not observed")


def _record(db, position, request, opening, posted, remaining):
    db.execute(
        "INSERT INTO journal VALUES (%s, %s, %s, %s, %s, %s)",
        (position, *request, opening, posted, remaining),
    )


def _trial(owner, follower, policy, requests):
    first, second = requests
    with owner.transaction():
        owner.execute("DELETE FROM journal")
        owner.execute("DELETE FROM payment")
        owner.execute("INSERT INTO payment VALUES (240, %s)", (CAP,))

    # The outer transaction commits second. On an exception the owner rolls back
    # before the worker is joined, releasing any lock the worker is waiting for.
    with follower.transaction(), ThreadPoolExecutor(max_workers=1) as pool:
        with owner.transaction():
            left, right = _balance(owner), _balance(follower)
            posted, remaining, _ = _update(owner, policy, first[1], left)
            _record(owner, 1, first, left, posted, remaining)
            pending = pool.submit(_update, follower, policy, second[1], right)
            _wait_for_block(owner, follower, pending)
        posted, remaining, elapsed = pending.result(timeout=5)
        # Observing the other transaction's journal entry establishes commit order.
        if not follower.execute("SELECT 1 FROM journal WHERE position = 1").fetchone():
            raise RuntimeError("Missing first commit")
        _record(follower, 2, second, right, posted, remaining)

    # Read both rows back from the first session only after the second committed.
    rows = owner.execute(
        """SELECT channel, requested, opening, posted, balance
           FROM journal ORDER BY position"""
    ).fetchall()
    balance = _balance(owner)
    expected = [first[1]]
    if first[1] + second[1] <= CAP:
        expected.append(second[1])
    required = [first[1], second[1]] if policy == "candidate" else expected
    amounts = required if len(required) == 2 else [*required, 0]
    if rows != [
        (*request, CAP, amounts[i], CAP - sum(amounts[: i + 1]))
        for i, request in enumerate(requests)
    ] or balance != CAP - sum(required):
        raise RuntimeError("Committed journal or balance did not match the control")
    return {
        "policy": policy,
        "waitObserved": True,
        "secondUpdateMicros": elapsed,
        "attempts": [
            {
                "channel": ch,
                "requested": amt,
                "opening": opened,
                "posted": paid,
                "balance": after,
            }
            for ch, amt, opened, paid, after in rows
        ],
        "total": sum(row[3] for row in rows),
        "remaining": balance,
        "expected": expected,
    }


def run():
    trials = []
    with experiment() as sessions:
        for amount in PORTALS:
            pair = (("Wallet", WALLET), ("Portal", amount))
            for requests in (pair, pair[::-1]):
                for policy in POLICIES:
                    trials.append(_trial(*sessions, policy, requests))
    return {
        "format": "ri-refund-race-1",
        "limit": CAP,
        "sessions": 2,
        "isolation": "READ COMMITTED",
        "trials": trials,
    }
