"""Practice rounds and a bounded, disposable live trace. Never records reviewer decisions."""

import secrets
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Lock
from time import monotonic, perf_counter_ns
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from analysis_engine import connect
from assurance import replay
from assurance import reviewer_study as study
from assurance.lab.api import Actor, access
from assurance.proofs import Strict
from intelligence import evaluate

router = APIRouter(prefix="/showcase", dependencies=[Depends(access)])
rounds = OrderedDict()
guard = Lock()
capacity = BoundedSemaphore(2)


class Vote(Strict):
    ticket: str = Field(pattern=r"^[a-f0-9]{32}$")
    choice: Literal["Ready", "Needs review", "Insufficient evidence"]


def deal(user, deck, correct=0):
    ticket = secrets.token_hex(16)
    packet = study.evidence(deck[0], False)
    with guard:
        while len(rounds) >= 128:
            rounds.popitem(last=False)
        rounds[ticket] = (user, monotonic() + 1800, deck, correct)
    return {
        "ticket": ticket,
        "packet": packet,
        "round": 4 - len(deck),
        "correct": correct,
    }


@router.post("/practice")
def start(actor: Actor):
    return deal(actor.user, secrets.SystemRandom().sample(range(len(study.TASKS)), 3))


@router.post("/vote")
def vote(body: Vote, actor: Actor):
    with guard:
        entry = rounds.get(body.ticket)
        if not entry or entry[0] != actor.user or entry[1] < monotonic():
            raise HTTPException(409, "This round is closed. Start a new set.")
        _, _, deck, score = rounds.pop(body.ticket)
    current = study.TASKS[deck[0]]
    score += int(body.choice == current.verdict)
    return {
        "expected": current.verdict,
        "reason": current.reason,
        "correct": score,
        "following": deal(actor.user, deck[1:], score) if len(deck) > 1 else None,
    }


class Trace(Strict):
    variant: Literal["stable", "repaired", "original"]
    interaction: str = Field(pattern=r"^[a-f0-9]{32}$")


def worker(variant, trace, stages):
    def marker(name, started, detail):
        stages.append(
            {
                "name": name,
                "detail": detail,
                "ms": round((perf_counter_ns() - started) / 1e6, 3),
                "trace": trace,
            }
        )

    started = perf_counter_ns()
    data, files = replay.prepare(variant)
    name = "timeout_2500" if variant == "original" else "high_50001"
    selected = next(t for t in data["tests"] if t["name"] == name)
    marker(
        "Replay worker",
        started,
        f"Executed {len(data['tests'])} isolated bank cases on the {variant} provider.",
    )
    started = perf_counter_ns()
    # Store exactly what the worker observed, then collect from the database.
    with connect() as db:
        db.execute(
            "CREATE TEMP TABLE trace_run (run_id text PRIMARY KEY, observed jsonb NOT NULL) ON COMMIT DROP"
        )
        db.execute("INSERT INTO trace_run VALUES (%s,%s)", (trace, Jsonb(data)))
        marker(
            "PostgreSQL",
            started,
            f"Wrote the run under this trace ID in a private temporary table. The {name} balance is {selected['proof']['balance']} cents.",
        )
        started = perf_counter_ns()
        stored = db.execute(
            "SELECT observed FROM trace_run WHERE run_id=%s", (trace,)
        ).fetchone()[0]
        if replay.encoded(stored["tests"]) != files["assertions.json"]:
            raise RuntimeError("Round-trip mismatch")
        marker(
            "Evidence collector",
            started,
            "Read back all ten observations and compared them with assertions.json before assessment.",
        )
    started = perf_counter_ns()
    result = evaluate(stored, data["revision"])
    marker(
        "Decision engine",
        started,
        f"{result['policy']} returned {result['status']} with {len(result['failures'])} failed comparisons. Temporary storage is now gone.",
    )
    return {
        "trace": trace,
        "status": result["status"],
        "stages": stages,
        "case": name,
        "observed": selected["proof"],
        "revision": data["revision"],
    }


@router.post("/trace")
def execute_trace(body: Trace, actor: Actor):
    started = perf_counter_ns()
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "Two traces are already running. Try again shortly.")
    try:
        stages = [
            {
                "name": "FastAPI",
                "trace": body.interaction,
                "ms": round((perf_counter_ns() - started) / 1e6, 3),
                "detail": f"Accepted the {body.variant} sandbox request after scope and input validation.",
            }
        ]
        with ThreadPoolExecutor(1, thread_name_prefix="trace-replay") as pool:
            return pool.submit(worker, body.variant, body.interaction, stages).result()
    finally:
        capacity.release()
