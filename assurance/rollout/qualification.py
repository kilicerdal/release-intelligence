"""Reproducible local measurements for the synthetic refund exercise."""

import ast
from types import SimpleNamespace

from assurance import rollout

from . import CHALLENGES, VERSIONS, Order, selection
from .mutations import _isolated_function, audit
from .oracle import contract
from .policy import decision

# Labels from the scenario design, independent of observations and the oracle.
RACE_ORDERS = frozenset((240, 1240, 2240, 3240, 4240, 5240, 6240, 7240, 8240, 9240))
SHORT_SUITE = ("receipt", "individual", "serial")


def reproduced_race(incidents):
    """Other discrepancies cannot stand in for the original failure mode."""
    return (
        len(incidents) == len(RACE_ORDERS)
        and {row["id"] for row in incidents} == RACE_ORDERS
        and all(
            row["baseline"] == [200, 409]
            and row["actual"] == [200, 200]
            and row["postings"] == [6000, 5000]
            and row["centDelta"] == 1000
            and all(type(value) is int for value in (*row["actual"], *row["postings"]))
            and row.get("referenceCorrect", True)
            for row in incidents
        )
    )


def trace():
    order = next(row for row in rollout.traffic() if row.number == 240)
    expected = contract(order)
    result = {
        "id": order.number,
        "original": order.original,
        "requests": list(order.amounts),
        "oracle": {
            "statuses": list(expected.statuses),
            "postings": list(expected.credits),
        },
    }
    for release in VERSIONS:
        statuses, postings = rollout.serve(order, release)
        result[release] = {"statuses": list(statuses), "postings": list(postings)}
    return result


def _faults(statuses, postings):
    yield "omitted", statuses, postings[1:]
    yield "duplicate", statuses, postings + postings[:1]
    yield "amount", statuses, (postings[0] - 1, *postings[1:])
    yield "noninteger", statuses, (float(postings[0]), *postings[1:])
    yield "receipt", (409, *statuses[1:]), postings
    if len(postings) == 2:
        yield "reordered", statuses, postings[::-1]
        yield "offsetting", statuses, (postings[0] - 1, postings[1] + 1)


def validate_regression(number):
    """Execute only our bounded local template, never supplied source or a file."""
    source = selection.regression({"id": number})
    trial = CHALLENGES[number - 1]
    order = Order(number, trial.original, trial.requests, True)
    expected = contract(order)
    if expected.statuses != trial.expected or list(expected.credits) != trial.credits:
        raise ValueError("Frozen scenario conflicts with the refund contract")
    namespace = {
        "Order": Order,
        "__builtins__": {
            "all": all,
            "int": int,
            "type": type,
            "list": list,
            "sum": sum,
        },
    }
    test = _isolated_function(ast.parse(source), f"test_refund_{number}", namespace)

    def exercise(version, output):
        calls = []

        def observe(row, release):
            calls.append((row, release))
            return output

        # Isolate each test from process-wide environment and service bindings.
        namespace.update(
            serve=observe, os=SimpleNamespace(environ={"RI_RELEASE": version})
        )
        passed = True
        try:
            test()
        except AssertionError:
            passed = False
        if calls != [(order, version)] or passed != expected.matches(output):
            raise ValueError(f"Generated case {number} failed independent validation")
        return passed

    outcomes = {}
    for version in VERSIONS:
        outcomes[version] = exercise(version, rollout.serve(order, version))
    if not outcomes["stable"] or not outcomes["repair"]:
        raise ValueError("Reference or repair failed the generated regression")
    caught = []
    for name, replies, posts in _faults(expected.statuses, expected.credits):
        if exercise("repair", (replies, posts)):
            raise ValueError(f"Generated case {number} allowed {name}")
        caught.append(name)
    return source, {"case": number, "passed": outcomes, "rejectedFaults": caught}


def _score(seeded, flagged):
    escaped = seeded - flagged
    verdict = decision(bool(flagged), review=False, simulated=True)
    return {
        "decision": verdict,
        "falseApproval": bool(seeded and verdict == "CLEAR IN SIMULATION"),
        "falseRejection": bool(not seeded and verdict == "BLOCK"),
        "falseApprovals": len(escaped),
        "falseRejections": len(flagged - seeded),
        "trueRejections": len(seeded & flagged),
        "trueApprovals": 10000 - len(seeded | flagged),
        "firstEscape": min(escaped, default=None),
        "escapedDefects": ["PAYMENT-482"] if seeded and not (seeded & flagged) else [],
    }


def release_metrics(version):
    seeded = RACE_ORDERS if version == "candidate" else frozenset()
    replay = rollout.replay(version)
    flagged = {incident["id"] for incident in replay["incidents"]}
    probes = {}
    for name, suite in (("selected", SHORT_SUITE), ("full", selection.PROBES)):
        failures = {
            order.number
            for order in rollout.traffic()
            if selection.execute([order], version, suite)
        }
        probes[name] = _score(seeded, failures)
    return {
        "version": version,
        "orders": replay["waves"][-1]["exposed"],
        "unsafeOrders": len(seeded),
        "safeOrders": 10000 - len(seeded),
        **probes,
        "replay": _score(seeded, flagged),
    }


def metrics():
    return {
        "scope": "Synthetic refund orders, one seeded race, no production traffic",
        "trace": trace(),
        "selectedProbes": list(SHORT_SUITE),
        "fullProbes": list(selection.PROBES),
        "releases": [release_metrics(version) for version in VERSIONS],
        "regressions": [
            validate_regression(n)[1] for n in range(1, len(CHALLENGES) + 1)
        ],
        "mutations": audit(),
    }
