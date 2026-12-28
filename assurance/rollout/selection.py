"""Measure selected and full suites independently. Never infer safety from speed."""

from statistics import median
from time import perf_counter_ns

from assurance import rollout

from . import CHALLENGES, traffic
from .oracle import contract, posted_total
from .policy import violation

PROBES = ("receipt", "individual", "conservation", "serial", "concurrent")


def serve(row, version):
    """Resolve the installed service for each observation, as replay does."""
    return rollout.serve(row, version)


def execute(orders, version, selected):
    failed = set()
    for row in orders:
        if "individual" in selected:
            for amount in row.amounts:
                single = type(row)(row.number, row.original, (amount,), False)
                if not contract(single).matches(serve(single, version)):
                    failed.add("individual")
        check = "concurrent" if row.concurrent else "serial"
        if not {"receipt", "conservation", check}.intersection(selected):
            continue
        result = serve(row, version)
        if "receipt" in selected and len(result[0]) != len(row.amounts):
            failed.add("receipt")
        if "conservation" in selected:
            total = posted_total(result[1])
            if total is None or total > row.original:
                failed.add("conservation")
        if check in selected:
            expected = contract(row)
            if violation(
                expected.matches(serve(row, "stable")), expected.matches(result)
            ):
                failed.add(check)
    return sorted(failed)


def measure(selected, version="candidate", rounds=3):
    if (
        not selected
        or set(selected) - set(PROBES)
        or len(selected) != len(set(selected))
    ):
        raise ValueError("Expected distinct known probes")
    if type(rounds) is not int or not 1 <= rounds <= 10:
        raise ValueError("Use 1 to 10 rounds")
    samples = {"full": [], "selected": []}
    plans = {"full": PROBES, "selected": selected}
    results = {}
    orders = list(traffic())
    for step in range(rounds):
        for name in ["full", "selected"] if step % 2 else ["selected", "full"]:
            begin = perf_counter_ns()
            failures = execute(orders, version, plans[name])
            samples[name].append(perf_counter_ns() - begin)
            if results.setdefault(name, failures) != failures:
                raise RuntimeError("Inconsistent results between runs")
    saved = median(samples["full"]) - median(samples["selected"])
    return {
        "probes": list(selected),
        "version": version,
        "orders": len(orders),
        "times_ns": samples,
        "median_difference_ns": saved,
        "failures": results,
        "missed": sorted(set(results["full"]) - set(results["selected"])),
        "escaped": bool(results["full"] and not results["selected"]),
    }


def regression(case):
    """Produce a bounded pytest case from a replay, with no user-supplied source."""
    number = case["id"]
    if type(number) is not int or not 1 <= number <= len(CHALLENGES):
        raise ValueError("Unknown synthetic case")
    # Generate from immutable local expectations, independent of returned observations.
    trial = CHALLENGES[number - 1]
    return f'''"""Generated from synthetic refund case {number}. Run with pytest."""

import os

from assurance.rollout import Order, serve


def test_refund_{number}():
    order = Order({number}, {trial.original}, {trial.requests}, True)
    responses, posted = serve(order, os.environ.get("RI_RELEASE", "repair"))
    assert all(type(value) is int for value in (*responses, *posted))
    assert list(responses) == {list(trial.expected)}
    assert list(posted) == {trial.credits}
    assert sum(posted) <= order.original
'''


def map_probes():
    """Derive each browser toggle from the executed checks on both builds."""
    labels = {
        "receipt": "Receipt count",
        "individual": "Individual amounts",
        "serial": "Sequential refunds",
        "concurrent": "Concurrent requests",
        "conservation": "Total credits",
    }
    orders = list(traffic())
    observed = {v: execute(orders, v, PROBES) for v in ("candidate", "repair")}
    return [
        {
            "probe": key,
            "label": label,
            "failed": key in observed["candidate"],
            "repaired": key not in observed["repair"],
        }
        for key, label in labels.items()
    ]
