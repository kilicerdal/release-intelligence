"""Compare full, change-based and guarded plans on the controlled payment suite."""

import math
import os
import platform
from statistics import median
from time import perf_counter_ns

import psycopg

from assurance.lab.durable import cluster
from assurance.research.suite import FAULTS, PROBES, execute

TRIALS = 3
FIXED_PATH = "bank/settlement.py"
MAPPING = {
    FIXED_PATH: ("T04", "T05", "T12"),
    "bank/previous.py": ("T05", "T06"),
    "bank/repaired.py": ("T06", "T07", "T08", "T09", "T10"),
}
# Retained by the guarded plan even when an impact map considers them unrelated.
SENTINELS = ("T06", "T07", "T08", "T09", "T10")
MODES = ("Full", "Changed paths", "Guarded")
PHASES = (
    "startupMs",
    "discoveryMs",
    "setupMs",
    "executionMs",
    "teardownMs",
    "shutdownMs",
)


def discover(mode, paths=(FIXED_PATH,)):
    """An empty or uncovered change never silently produces a smaller run."""
    if mode not in MODES:
        raise ValueError("Unsupported mode")
    paths = tuple(paths)
    if mode == "Full" or not paths or any(k not in MAPPING for k in paths):
        return tuple(PROBES)
    keys = {test for name in paths for test in MAPPING[name]}
    if mode == "Guarded":
        keys.update(SENTINELS)
    chosen = tuple(p for p in PROBES if p.id in keys)
    if not chosen or len(keys) != len(chosen):
        return tuple(PROBES)
    return chosen


def observations(probes):
    # Run the same oracle, including debit identity, in all three arms.
    for probe in probes:
        expected = {**probe.expected, "ids": ["X", "Y"][: probe.expected["count"]]}
        if execute(probe) != expected:
            raise ValueError("Corrected payment failed during suite selection")
        yield (probe.id, "control", False)
        for name in FAULTS:
            actual = execute(probe, name)
            detected = any(
                actual[field] != expected[field] for field in (*probe.assertions, "ids")
            )
            yield (probe.id, name, detected)


def plan(mode, paths=(FIXED_PATH,)):
    tests = discover(mode, paths)
    found = {fault for _, fault, detected in observations(tests) if detected}
    return {
        "name": mode,
        "tests": len(tests),
        "selected": [p.id for p in tests],
        "missed": len(set(FAULTS) - found),
        "escapes": sorted(set(FAULTS) - found),
        "detected": sorted(found),
    }


def choose(paths, timing):
    """Only offer a bounded verification shortcut. Full remains the release gate."""
    initial = plan("Changed paths", paths)
    guarded = plan("Guarded", paths)
    full = plan("Full", paths)
    report = {
        "change": list(paths),
        "exploratory": initial,
        "guarded": guarded,
        "release": full["selected"],
    }
    if list(paths) != [FIXED_PATH]:
        return {
            **report,
            "presubmit": full["selected"],
            "reason": "Unmeasured change or missing mapping",
        }
    reference, _, smaller = timing["profiles"]
    saves = all(smaller[key] <= 0.90 * reference[key] for key in ("coldMs", "warmMs"))
    if not guarded["missed"] and not full["missed"] and saves:
        return {
            **report,
            "presubmit": guarded["selected"],
            "reason": "Same seeded coverage and at least 10% faster in both arms",
        }
    return {
        **report,
        "presubmit": full["selected"],
        "reason": "Coverage or repeatable time savings not established",
    }


def milliseconds(start, end):
    return round((end - start) / 1_000_000, 5)


def exercise(params, mode):
    t0 = perf_counter_ns()
    tests = discover(mode)
    t1 = perf_counter_ns()
    with psycopg.connect(**params) as db:
        db.execute(
            "CREATE TEMP TABLE results(probe text, fault text, caught bool, PRIMARY KEY(probe,fault))"
        )
        t2 = perf_counter_ns()
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO results VALUES (%s,%s,%s)", observations(tests)
            )
        n = db.execute("SELECT count(*) from results").fetchone()[0]
        found = sorted(
            r[0] for r in db.execute("SELECT DISTINCT fault FROM results WHERE caught")
        )
        if n != len(tests) * (len(FAULTS) + 1):
            raise ValueError("Incomplete payment timing run")
        t3 = perf_counter_ns()
        db.execute("DROP TABLE results")
    t4 = perf_counter_ns()
    return {
        "discoveryMs": milliseconds(t0, t1),
        "setupMs": milliseconds(t1, t2),
        "executionMs": milliseconds(t2, t3),
        "teardownMs": milliseconds(t3, t4),
        "startupMs": 0,
        "shutdownMs": 0,
        "detected": found,
        "observations": n,
    }


def one(mode, temp):
    if temp == "cold":
        t0 = perf_counter_ns()
        with cluster() as params:
            t1 = perf_counter_ns()
            row = exercise(params, mode)
            t2 = perf_counter_ns()
        row["startupMs"] = milliseconds(t0, t1)
        row["shutdownMs"] = milliseconds(t2, perf_counter_ns())
    else:
        row = exercise(temp, mode)
    row["elapsedMs"] = round(sum(row[k] for k in PHASES), 5)
    return row


def measure():
    raw = {mode: {"cold": [], "warm": []} for mode in MODES}
    # Rotate the order to distribute background effects. A cold interval includes
    # private cluster initialization and shutdown. Warm intervals reuse one service.
    for i in range(TRIALS):
        for mode in MODES[i:] + MODES[:i]:
            raw[mode]["cold"].append(one(mode, "cold"))
    with cluster() as warm:
        exercise(warm, "Full")
        for i in range(TRIALS):
            for mode in MODES[i:] + MODES[:i]:
                raw[mode]["warm"].append(one(mode, warm))
    return {
        "hardware": f"{platform.system()} {platform.machine()} · {os.cpu_count()} logical CPUs · Python {platform.python_version()}",
        "trials": TRIALS,
        "path": FIXED_PATH,
        "samples": raw,
    }


def summarize(record):
    data = record["samples"]
    if (
        set(data) != set(MODES)
        or record["trials"] != TRIALS
        or record["path"] != FIXED_PATH
    ):
        raise ValueError("Changed timing design")
    profiles = []
    for mode in MODES:
        expected = plan(mode)
        if set(data[mode]) != {"cold", "warm"}:
            raise ValueError("Missing timing arm")
        for arm, rows in data[mode].items():
            if len(rows) != TRIALS:
                raise ValueError("Missing timing trial")
            for row in rows:
                if row["detected"] != expected["detected"] or row[
                    "observations"
                ] != expected["tests"] * (len(FAULTS) + 1):
                    raise ValueError("Missing measured outcome")
                if any(
                    type(row[k]) not in (int, float)
                    or not math.isfinite(row[k])
                    or row[k] < 0
                    for k in PHASES
                ):
                    raise ValueError("Invalid timing observation")
                if any(
                    (row[k] == 0) != (arm == "warm")
                    for k in ("startupMs", "shutdownMs")
                ) or row["elapsedMs"] != round(sum(row[k] for k in PHASES), 5):
                    raise ValueError("Incomplete lifecycle timing")
            expected[arm + "Ms"] = round(median(row["elapsedMs"] for row in rows), 3)
        profiles.append(expected)
    return {
        "hardware": record["hardware"],
        "trials": TRIALS,
        "profiles": profiles,
        "default": "Full",
        "path": record["path"],
    }
