"""Run against a local Unix socket. All state lives in a disposable private schema."""

import os
import time
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path
from uuid import uuid4

from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.types.json import Jsonb

from analysis_engine import connect

from .rollout import AMOUNT, OPENING, TRANSFER, encode, migration, token

SCHEMA = Path(__file__).with_name("schema.sql")
SPAWN = get_context("spawn")
BEFORE_COMMIT = 72
AFTER_COMMIT = 73


def ensure_local():
    if url := os.environ.get("RI_DATABASE_URL"):
        options = conninfo_to_dict(url)
        host = options.get("host", "")
        if (
            not host.startswith("/")
            or "," in host
            or "hostaddr" in options
            or "service" in options
        ):
            raise ValueError(
                "Ledger drills require a single local PostgreSQL Unix socket"
            )
    if os.environ.get("PGHOSTADDR") or os.environ.get("PGSERVICE"):
        raise ValueError("Unset PGHOSTADDR and PGSERVICE for the local drill")


@contextmanager
def session(schema):
    with connect() as db:
        db.autocommit = True
        db.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        db.execute("SET statement_timeout TO '25s'")
        db.execute("SET synchronous_commit TO on")
        yield db


@contextmanager
def fixture():
    ensure_local()
    schema = "ri_ledger_" + uuid4().hex
    name = sql.Identifier(schema)
    with session(schema) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(name))
        try:
            db.execute(SCHEMA.read_text())
            yield schema, db
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(name))


def seed(db, account):
    db.execute(
        "INSERT INTO accounts VALUES (%s, 'USD', %s, %s)", (account, OPENING, OPENING)
    )


@dataclass(frozen=True)
class Request:
    account: str
    attempt: int = 1
    version: str = "v1"
    transfer: str = TRANSFER
    amount: int = AMOUNT
    currency: str = "USD"


def post(db, request, crash=None):
    """Serialize by wallet, bind a token to its input, then commit balance and receipt."""
    if not db.autocommit or db.info.transaction_status:
        raise ValueError("Posting requires its own top-level transaction")
    key = token(request.transfer, request.version, request.attempt)
    with db.transaction():
        wallet = db.execute(
            "SELECT available, currency FROM accounts WHERE id=%s FOR UPDATE",
            (request.account,),
        ).fetchone()
        if wallet is None:
            return "invalid"
        balance, currency = wallet
        if (
            not request.transfer
            or currency != request.currency
            or type(request.amount) is not int
            or request.amount <= 0
        ):
            return "invalid"
        prior = db.execute(
            "SELECT transfer, minor FROM debits WHERE account=%s AND token=%s",
            (request.account, key),
        ).fetchone()
        if prior is not None:
            return (
                "replayed"
                if prior == (request.transfer, request.amount)
                else "conflict"
            )
        if balance < request.amount:
            return "declined"
        available = balance - request.amount
        db.execute(
            "UPDATE accounts SET available=%s WHERE id=%s", (available, request.account)
        )
        db.execute(
            "INSERT INTO debits (account, transfer, token, minor, currency, available_after) VALUES (%s,%s,%s,%s,%s,%s)",
            (
                request.account,
                request.transfer,
                key,
                request.amount,
                currency,
                available,
            ),
        )
        if crash == BEFORE_COMMIT:
            os._exit(BEFORE_COMMIT)
    if crash == AFTER_COMMIT:
        os._exit(AFTER_COMMIT)
    return "posted"


def snapshot(db, account):
    balance, opening = db.execute(
        "SELECT available, opening FROM accounts WHERE id=%s", (account,)
    ).fetchone()
    rows = db.execute(
        "SELECT token, minor FROM debits WHERE account=%s ORDER BY token", (account,)
    ).fetchall()
    if balance + sum(row[1] for row in rows) != opening:
        raise RuntimeError("Balance and receipts disagree")
    return {"balance": balance, "tokens": [row[0] for row in rows]}


def _worker(pipe, schema, request, crash, start):
    with pipe, session(schema) as db:
        pipe.send((os.getpid(), db.info.backend_pid))
        if start is not None and not start.wait(timeout=25):
            raise TimeoutError("No delivery received")
        pipe.send(post(db, request, crash))


@contextmanager
def worker(schema, request, crash=None, start=None):
    incoming, outgoing = SPAWN.Pipe(duplex=False)
    child = SPAWN.Process(
        target=_worker, args=(outgoing, schema, request, crash, start)
    )
    child.start()
    outgoing.close()
    try:
        if not incoming.poll(15):
            raise TimeoutError("Worker could not connect")
        pid, backend = incoming.recv()
        if pid != child.pid:
            raise RuntimeError("Wrong process returned a result")
        yield child, incoming, backend
    finally:
        incoming.close()
        if child.is_alive():
            child.terminate()
        child.join(5)
        if child.is_alive():
            child.kill()
            child.join()
        child.close()


def finish(job, crash=None):
    child, incoming, _ = job
    child.join(timeout=30)
    if child.exitcode != (crash or 0):
        raise RuntimeError(f"Unexpected worker exit {child.exitcode}")
    if crash:
        # No acknowledgment may have crossed the process boundary.
        try:
            incoming.recv()
        except EOFError:
            return child.exitcode
        raise RuntimeError("Crash happened after acknowledgment")
    return incoming.recv()


def race(schema, db, version, count=4):
    """Hold a row until every independent backend is demonstrably blocked on a lock."""
    account = "concurrent-" + version
    seed(db, account)
    with ExitStack() as jobs, session(schema) as gate:
        with gate.transaction():
            gate.execute("SELECT 1 FROM accounts WHERE id=%s FOR UPDATE", (account,))
            pending = [
                jobs.enter_context(worker(schema, Request(account, n + 1, version)))
                for n in range(count)
            ]
            pids = {item[0].pid for item in pending}
            backends = {item[2] for item in pending}
            if len(pids) != count or len(backends) != count:
                raise RuntimeError(
                    "Retry clients unexpectedly shared a process or backend"
                )
            deadline = time.monotonic() + 12
            while True:
                waiting = db.execute(
                    """SELECT count(*) FROM pg_stat_activity
                    WHERE pid = ANY(%s) AND wait_event_type='Lock' AND state='active'""",
                    (list(backends),),
                ).fetchone()[0]
                if waiting == count:
                    break
                if time.monotonic() > deadline:
                    raise TimeoutError(
                        f"Only {waiting} payment clients reached the lock"
                    )
                time.sleep(0.02)
        results = sorted(finish(job) for job in pending)
    return {
        "processes": len(pids),
        "connections": len(backends),
        "waiting": waiting,
        "results": results,
        **snapshot(db, account),
    }


def recovery(schema, db, exit_code):
    account = "crash-" + str(exit_code)
    seed(db, account)
    with worker(schema, Request(account), exit_code) as first:
        observed = finish(first, exit_code)
    with session(schema) as reader:
        before = snapshot(reader, account)
    with worker(schema, Request(account, 2)) as again:
        result = finish(again)
    return {
        "exit": observed,
        "beforeRetry": before,
        "retry": result,
        **snapshot(db, account),
    }


def mixed(schema, db, first, second):
    account = first + "-" + second
    seed(db, account)
    # Both services must be connected before the first request is routed.
    send, resend = SPAWN.Event(), SPAWN.Event()
    with (
        worker(schema, Request(account, 1, first), start=send) as initial,
        worker(schema, Request(account, 2, second), start=resend) as again,
    ):
        if initial[2] == again[2] or initial[0].pid == again[0].pid:
            raise RuntimeError("Mixed service drill reused a worker")
        send.set()
        if finish(initial) != "posted":
            raise RuntimeError("First delivery failed")
        # Drop the receipt at the client and route the retry to a different process.
        resend.set()
        retry = finish(again)
    observed = snapshot(db, account)
    return {
        "first": first,
        "second": second,
        "retry": retry,
        **observed,
        "passed": observed["balance"] == OPENING - AMOUNT
        and len(observed["tokens"]) == 1,
    }


def controls(db):
    account = "exact"
    seed(db, account)
    exact = Request(account, amount=OPENING)
    attempts = [
        Request(account, currency="EUR"),
        Request(account, amount=0),
        exact,
        Request(account, amount=1),
        exact,
        Request(account, transfer="P18"),
    ]
    return {
        "results": [post(db, request) for request in attempts],
        **snapshot(db, account),
    }


def run_database():
    with fixture() as (schema, db):
        for revision in ("legacy", "nested", "dual"):
            db.execute(
                "INSERT INTO journal VALUES (%s,%s)",
                (revision, Jsonb(encode(revision))),
            )
        with session(schema) as reader:
            receipts = dict(reader.execute("SELECT revision, receipt FROM journal"))
        versions = ("v1", "v2")
        return {
            "protected": race(schema, db, "v1"),
            "faulty": race(schema, db, "v2"),
            "before": recovery(schema, db, BEFORE_COMMIT),
            "after": recovery(schema, db, AFTER_COMMIT),
            "controls": controls(db),
            "mixed": [mixed(schema, db, a, b) for a in versions for b in versions],
            "formats": migration(receipts),
        }
