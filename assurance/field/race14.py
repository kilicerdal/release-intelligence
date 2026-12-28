"""Drive two real writers on synthetic data. A third connection only observes."""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from psycopg import errors, sql
from psycopg.pq import TransactionStatus

from assurance.proofs import Strict

from . import refunds

SOURCE = Path(__file__).resolve().parents[2] / "evaluation/v14/race.json"
FORMAT = "ri-race-1"
CHANNELS = ("Wallet", "Portal")
CENTS = {"Wallet": 6000, "Portal": 5000}
MODES = ("wait", "rollback", "stale", "serial")
CAP = 10_000
OTHER = {"Wallet": "Portal", "Portal": "Wallet"}


class Refund(Strict):
    schedule: Literal["wait", "rollback", "stale", "serial"]
    first: Literal["Wallet", "Portal"]
    policy: Literal["candidate", "guarded"]


class Transfer(Strict):
    schedule: Literal["deadlock"]


Schedule = Refund | Transfer


def schedules():
    for timing in MODES:
        for channel in CHANNELS:
            for policy in refunds.POLICIES:
                yield Refund(schedule=timing, first=channel, policy=policy)
    yield Transfer(schedule="deadlock")


@contextmanager
def _sessions():
    with refunds.experiment() as (left, right), refunds.connect() as witness:
        namespace = left.execute("SELECT current_schema()").fetchone()[0]
        if len({c.info.backend_pid for c in (left, right, witness)}) != 3:
            raise RuntimeError("Expected two writers and an independent observer")
        witness.autocommit = True
        witness.execute("SET default_transaction_isolation = 'read committed'")
        witness.execute("SET default_transaction_read_only = on")
        witness.execute("SET statement_timeout = '3s'")
        witness.execute(
            sql.SQL("SET search_path TO {}").format(sql.Identifier(namespace))
        )
        yield left, right, witness


def _observed_payment(witness):
    # Keep the journal and balance on one snapshot even during a blocked update.
    with witness.transaction():
        witness.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        return {
            "remaining": refunds._balance(witness),
            "journal": [
                list(row)
                for row in witness.execute(
                    "SELECT position, channel, requested, opening, posted, balance "
                    "FROM journal ORDER BY position"
                ).fetchall()
            ],
        }


def _post(db, policy, channel, opening, position):
    amount = CENTS[channel]
    if policy == "candidate" and amount > opening:
        # The stale-read implementation still refuses an unaffordable *fresh* read.
        paid, after = 0, refunds._balance(db)
    else:
        paid, after, _ = refunds._update(db, policy, amount, opening)
    refunds._record(db, position, (channel, amount), opening, paid, after)
    return after


def _refund(left, right, witness, plan):
    first = plan.first
    second = OTHER[first]
    left.execute("INSERT INTO payment VALUES (240, %s)", (CAP,))
    waiting = plan.schedule in {"wait", "rollback"}
    blocked_by = None

    with right.transaction(), ThreadPoolExecutor(max_workers=1) as pool:
        with left.transaction(force_rollback=plan.schedule == "rollback"):
            opening = refunds._balance(left)
            if plan.schedule != "serial":
                following = refunds._balance(right)
            held = _post(left, plan.policy, first, opening, 1)
            if waiting:
                pending = pool.submit(_post, right, plan.policy, second, following, 2)
                refunds._wait_for_block(left, right, pending)
                blocked_by = first
            during = _observed_payment(witness)
        # No second commit can occur before this sample, even if the worker
        # has already staged its result in the second transaction.
        released = _observed_payment(witness)
        if waiting:
            pending.result(timeout=5)
        else:
            if plan.schedule == "serial":
                following = refunds._balance(right)
            _post(right, plan.policy, second, following, 2)
    return {
        "opening": [opening, following],
        "held": held,
        "blockedBy": blocked_by,
        "during": during,
        "released": released,
        "final": _observed_payment(witness),
    }


@contextmanager
def _accounts(db):
    with db.transaction():
        db.execute("""
            CREATE TABLE account (
                name text PRIMARY KEY, balance integer NOT NULL CHECK (balance >= 0)
            );
            CREATE TABLE leg (
                sender text NOT NULL, account text NOT NULL REFERENCES account(name),
                attempt integer NOT NULL CHECK (attempt IN (1, 2)),
                delta integer NOT NULL CHECK (delta <> 0),
                PRIMARY KEY (sender, account)
            );
            INSERT INTO account VALUES ('Wallet',10000), ('Portal',10000)
        """)
    try:
        yield
    finally:
        db.execute("DROP TABLE leg, account")


def _leg(db, sender, account, attempt):
    delta = CENTS[sender] * (-1 if account == sender else 1)
    row = db.execute(
        "UPDATE account SET balance = balance + %s "
        "WHERE name = %s AND balance + %s >= 0 RETURNING balance",
        (delta, account, delta),
    ).fetchone()
    if not row:
        raise RuntimeError("Incomplete transfer")
    db.execute(
        "INSERT INTO leg VALUES (%s,%s,%s,%s)", (sender, account, attempt, delta)
    )
    return row[0]


def _balances(witness):
    with witness.transaction():
        witness.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        return {
            "balances": dict(
                witness.execute("SELECT name, balance FROM account").fetchall()
            ),
            "legs": [
                list(row)
                for row in witness.execute(
                    "SELECT sender, account, attempt, delta FROM leg ORDER BY attempt, delta"
                ).fetchall()
            ],
        }


def _wait_cycle(witness, writers, jobs):
    deadline = time.monotonic() + 2
    a, b = (db.info.backend_pid for db in writers.values())
    while time.monotonic() < deadline and not any(job.done() for job in jobs.values()):
        if witness.execute(
            "SELECT %s = ANY(pg_blocking_pids(%s)) AND %s = ANY(pg_blocking_pids(%s))",
            (a, b, b, a),
        ).fetchone()[0]:
            return [list(CHANNELS), list(reversed(CHANNELS))]
        time.sleep(0.001)
    raise RuntimeError("The observer missed a reciprocal wait")


def _deadlock(left, right, witness):
    writers = dict(zip(CHANNELS, (left, right), strict=True))
    held, victims = {}, {}
    with _accounts(left):
        before = _balances(witness)
        with ThreadPoolExecutor(max_workers=2) as pool:
            try:
                # Neither writer commits its debit. First observe one waiter,
                # then ask the other to close the cycle. PostgreSQL picks a victim.
                for sender, db in writers.items():
                    db.execute("BEGIN")
                    held[sender] = _leg(db, sender, sender, 1)
                during = _balances(witness)
                jobs = {"Wallet": pool.submit(_leg, left, "Wallet", "Portal", 1)}
                refunds._wait_for_block(right, left, jobs["Wallet"])
                jobs["Portal"] = pool.submit(_leg, right, "Portal", "Wallet", 1)
                cycle = _wait_cycle(witness, writers, jobs)
                for sender, job in jobs.items():
                    try:
                        job.result(timeout=6)
                    except errors.DeadlockDetected as exc:
                        victims[sender] = exc.sqlstate
                if len(victims) != 1:
                    raise RuntimeError("Expected exactly one PostgreSQL victim")
                victim, state = next(iter(victims.items()))
                writers[victim].execute("ROLLBACK")
                writers[OTHER[victim]].execute("COMMIT")
            finally:
                # All queries have finite timeouts. Release any pending debit
                # before dropping the tables, including on failed observation.
                for db in writers.values():
                    if db.info.transaction_status != TransactionStatus.IDLE:
                        db.execute("ROLLBACK")
        survivor = _balances(witness)
        if survivor != _expected_accounts([OTHER[victim]]):
            raise RuntimeError("Unbalanced survivor or partial victim")
        retry = writers[victim]
        with retry.transaction():
            _leg(retry, victim, victim, 2)
            _leg(retry, victim, OTHER[victim], 2)
        return {
            "opening": before,
            "held": held,
            "during": during,
            "cycle": cycle,
            "victim": victim,
            "sqlstate": state,
            "survivor": survivor,
            "retry": victim,
            "final": _balances(witness),
        }


def _expected_accounts(senders):
    balances = dict.fromkeys(CHANNELS, CAP)
    legs = []
    for attempt, sender in enumerate(senders, 1):
        recipient = OTHER[sender]
        amount = CENTS[sender]
        balances[sender] -= amount
        balances[recipient] += amount
        legs.extend(
            [[sender, sender, attempt, -amount], [sender, recipient, attempt, amount]]
        )
    return {"balances": balances, "legs": legs}


def _expected_refund(plan):
    first, second = plan.first, OTHER[plan.first]
    a, b = CENTS[first], CENTS[second]
    kept = plan.schedule != "rollback"
    balance = CAP - a if kept else CAP
    read = balance if plan.schedule == "serial" else CAP
    available = balance if plan.policy == "guarded" else read
    paid = b if b <= available else 0
    first_rows = [[1, first, a, CAP, a, balance]] if kept else []
    after = balance - paid
    return {
        "opening": [CAP, read],
        "held": CAP - a,
        "blockedBy": first if plan.schedule in {"wait", "rollback"} else None,
        "during": {"remaining": CAP, "journal": []},
        "released": {"remaining": balance, "journal": first_rows},
        "final": {
            "remaining": after,
            "journal": first_rows + [[2, second, b, read, paid, after]],
        },
    }


def verify(plan: Schedule, receipt):
    if isinstance(plan, Transfer):
        victim = receipt.get("victim")
        if victim not in CHANNELS:
            raise ValueError("Unknown victim")
        survivor = OTHER[victim]
        expected = {
            "opening": _expected_accounts([]),
            "held": {"Wallet": 4000, "Portal": 5000},
            "during": _expected_accounts([]),
            "cycle": [["Wallet", "Portal"], ["Portal", "Wallet"]],
            "victim": victim,
            "sqlstate": "40P01",
            "survivor": _expected_accounts([survivor]),
            "retry": victim,
            "final": _expected_accounts([survivor, victim]),
        }
    else:
        expected = _expected_refund(plan)
    expected.update(format=FORMAT, **plan.model_dump())
    # JSON distinguishes false from 0, integer cents from floats and arrays from objects.
    if json.dumps(expected, sort_keys=True) != json.dumps(receipt, sort_keys=True):
        raise ValueError("Inconsistent race evidence")


def run(plan: Schedule):
    with _sessions() as sessions:
        data = (
            _deadlock(*sessions)
            if isinstance(plan, Transfer)
            else _refund(*sessions, plan)
        )
    data.update(format=FORMAT, **plan.model_dump())
    verify(plan, data)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--record", action="store_true", help="replace the offline observations"
    )
    args = parser.parse_args()
    plans = list(schedules())
    if not args.record:
        saved = json.loads(SOURCE.read_text(encoding="utf-8"))
        for plan, row in zip(plans, saved, strict=True):
            verify(plan, row)
    receipts = [run(plan) for plan in plans]
    if args.record:
        SOURCE.parent.mkdir(exist_ok=True)
        SOURCE.write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
    print(
        "Verified 16 refund schedules and one deadlock with a full transaction retry."
    )


if __name__ == "__main__":
    main()
