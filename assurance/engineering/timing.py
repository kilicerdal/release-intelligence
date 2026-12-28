"""Measure committed seat-reservation operations, including queueing on row locks."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from threading import Barrier
from time import perf_counter_ns, sleep

import psycopg

from examples.theatre.reservations import Command

from .drills import apply, verify

WORKERS = 4
ATTEMPTS = 160
DELAY_MS = 10
WORKLOADS = (
    ("Opening night", "Each buyer requests a different seat.", "Reserved"),
    (
        "Competing requests",
        "Four customers compete for each of 40 seats.",
        "Unavailable",
    ),
    ("Duplicate requests", "Each of 40 holds arrives four times.", "Same hold"),
)
PROTOCOL = {
    "version": 1,
    "attempts": ATTEMPTS,
    "connections": WORKERS,
    "delay_ms": DELAY_MS,
    "slowdown_pct": 30,
    "latency_delta_us": 1500,
    "p95_ratio": 1.25,
}


def summary(samples_us, elapsed_us):
    if not samples_us or any(
        type(t) is not int or t <= 0 for t in [elapsed_us, *samples_us]
    ):
        raise ValueError("Timings must be positive integer microseconds")
    ordered = sorted(samples_us)
    return {
        **{f"p{n}": ordered[ceil(len(ordered) * n / 100) - 1] for n in (50, 95, 99)},
        "rate": round(len(ordered) * 1_000_000 / elapsed_us, 2),
    }


def comparison(base, observed):
    """Require a material change in both p95 and throughput to flag a slowdown."""
    lost = 100 * (base["rate"] - observed["rate"]) / base["rate"]
    delta = observed["p95"] - base["p95"]
    return {
        "p95_delta_us": delta,
        "throughput_delta_pct": round(-lost, 1),
        "regression": lost >= PROTOCOL["slowdown_pct"]
        and delta >= PROTOCOL["latency_delta_us"]
        and observed["p95"] >= PROTOCOL["p95_ratio"] * base["p95"],
    }


def workload(params, category, delayed):
    isolated = category == 0
    seats = ATTEMPTS if isolated else ATTEMPTS // WORKERS
    with psycopg.connect(**params) as db:
        db.execute("truncate board, tickets, dispatch, inventory")
        db.execute(
            "insert into inventory (id) select generate_series(1,%s)",
            (seats + WORKERS,),
        )
    start = []
    barrier = Barrier(
        WORKERS, action=lambda: start.append(perf_counter_ns()), timeout=10
    )

    def run(worker):
        observations = []
        counts = Counter()
        # Preparation and connection establishment are excluded from the run.
        with psycopg.connect(**params, autocommit=True) as db:
            with db.transaction():
                apply(db, seats + worker + 1, Command(0, "Reserve", "Warmup", "Warmup"))
            barrier.wait()
            for step in range(ATTEMPTS // WORKERS):
                request = step * WORKERS + worker + 1
                key = request if isolated else step + 1
                token = key if category == 2 else request
                cmd = Command(0, "Reserve", f"Buyer {token}", f"H{token}")
                begin = perf_counter_ns()
                if delayed:
                    sleep(DELAY_MS / 1000)
                with db.transaction():
                    result = apply(db, key, cmd)
                observations.append(max(1, (perf_counter_ns() - begin) // 1000))
                counts[result] += 1
            return observations, counts, perf_counter_ns()

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        rows = list(pool.map(run, range(WORKERS)))
    elapsed = (max(x[2] for x in rows) - start[0]) // 1000
    samples = [us for seq, _, _ in rows for us in seq]
    counts = sum((x[1] for x in rows), Counter())
    with psycopg.connect(**params) as db:
        locks, events = db.execute(
            "select count(*),sum(revision) from inventory where id<=%s and state->>'hold' is not null",
            (seats,),
        ).fetchone()
        emitted = db.execute(
            "select count(*) from dispatch where seat<=%s", (seats,)
        ).fetchone()[0]
    verify(
        locks == events == emitted == seats,
        "Incorrect number of successful reservations",
    )
    result = {
        "elapsed_us": elapsed,
        "samples_us": samples,
        "counts": dict(counts),
        **summary(samples, elapsed),
    }
    validate_run(category, result)
    return result


def validate_run(category, run):
    success = ATTEMPTS if category == 0 else ATTEMPTS // WORKERS
    expected = {"Reserved": success}
    if category:
        expected[WORKLOADS[category][2]] = ATTEMPTS - success
    verify(run["counts"] == expected, "Unexpected workload result")
    verify(len(run["samples_us"]) == ATTEMPTS, "Incomplete workload")
    for key, value in summary(run["samples_us"], run["elapsed_us"]).items():
        verify(run[key] == value, f"Inconsistent metric {key}")


def measure(params):
    result = []
    for index, (name, description, _) in enumerate(WORKLOADS):
        baseline, repeat, control = [
            workload(params, index, delay) for delay in (False, False, True)
        ]
        result.append(
            {
                "name": name,
                "description": description,
                "baseline": baseline,
                "repeat": repeat,
                "delayed": control,
                "repeat_delta": comparison(baseline, repeat),
                "delayed_delta": comparison(baseline, control),
            }
        )
    return result


def validate_workloads(rows):
    for index, (row, definition) in enumerate(zip(rows, WORKLOADS, strict=True)):
        verify(row["name"] == definition[0], "Wrong workload sequence")
        for label in ("baseline", "repeat", "delayed"):
            validate_run(index, row[label])
            if label != "baseline":
                verify(
                    row[f"{label}_delta"] == comparison(row["baseline"], row[label]),
                    "Comparison changed",
                )
        verify(row["delayed_delta"]["regression"], "Injected slowdown was missed")
