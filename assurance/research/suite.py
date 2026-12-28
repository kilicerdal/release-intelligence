"""Execute the Northstar providers and small injected faults with independent oracles."""

from dataclasses import dataclass
from itertools import combinations

from fastapi import HTTPException

from bank import previous, repaired, settlement


@dataclass(frozen=True)
class Probe:
    id: str
    title: str
    steps: tuple
    expected: dict
    assertions: tuple


def reference(statuses, balance, count, state, attempts):
    return {
        "statuses": statuses,
        "balance": balance,
        "count": count,
        "state": state,
        "attempts": attempts,
    }


FULL = ("statuses", "balance", "count", "state", "attempts")
RETRY = (("X", 41, True), ("X", 41, False))
EXPECTED = reference([504, 200], 59, 1, "settled", 2)
INTERLEAVED = (("X", 41, True), ("Y", 19, False), ("X", 41, False))
MIXED = reference([504, 200, 200], 40, 2, "settled", 2)
PROBES = (
    Probe("T01", "Response codes only", RETRY, EXPECTED, ("statuses",)),
    Probe("T02", "Balance after retry", RETRY, EXPECTED, ("balance",)),
    Probe("T03", "Count after retry", RETRY, EXPECTED, ("count",)),
    Probe("T04", "Retry reconciliation", RETRY, EXPECTED, FULL),
    Probe(
        "T05",
        "Above half the balance",
        (("X", 51, True), ("X", 51, False)),
        reference([504, 200], 49, 1, "settled", 2),
        FULL,
    ),
    Probe("T06", "Interleaved payments", INTERLEAVED, MIXED, FULL),
    Probe(
        "T07",
        "Overdraft rejection",
        (("X", 101, False),),
        reference([409], 100, 0, "new", 0),
        FULL,
    ),
    Probe(
        "T08",
        "Replay after settlement",
        (("X", 12, False), ("X", 12, False)),
        reference([200, 200], 88, 1, "settled", 1),
        FULL,
    ),
    Probe(
        "T09",
        "Exact funds",
        (("X", 100, False),),
        reference([200], 0, 1, "settled", 1),
        FULL,
    ),
    Probe(
        "T10",
        "Lost confirmation",
        (("X", 41, True),),
        reference([504], 59, 1, "unconfirmed", 1),
        FULL,
    ),
    Probe("T11", "Interleaved statuses", INTERLEAVED, MIXED, ("statuses",)),
    Probe(
        "T12",
        "Half-balance retry",
        (("X", 50, True), ("X", 50, False)),
        reference([504, 200], 50, 1, "settled", 2),
        FULL,
    ),
)
FAULTS = {
    "F1": "Original · keys include the attempt",
    "F2": "Prior repair · funds checked too early",
    "F3": "A rejection changes the balance",
    "F4": "Exact funds rejected",
    "F5": "The second transfer erases the first debit",
    "F6": "A settled replay increments attempts",
    "F7": "An extra cent taken on debit",
    "F8": "A timeout loses its pending state",
    "F9": "A retry creates a phantom debit entry",
    "F10": "A second debit stores the wrong ID",
}


def invoke(account, transfer, timeout, fault):
    provider = {"F1": settlement, "F2": previous}.get(fault, repaired)
    before = len(account["debits"])
    replay = transfer["state"] == "settled"
    retry = transfer["state"] == "unconfirmed"
    if (
        fault == "F4"
        and transfer["amount"] == account["balance"]
        and not retry
        and not replay
    ):
        return 409
    try:
        provider.settle(account, transfer, timeout)
        status = 200
    except HTTPException as error:
        status = error.status_code
    if fault == "F3" and status == 409:
        account["balance"] -= 1
    if fault == "F5" and transfer["id"] == "Y":
        account["debits"].pop(0)
    if fault == "F6" and replay:
        transfer["attempts"] += 1
    if fault == "F7" and len(account["debits"]) > before:
        account["balance"] -= 1
    if fault == "F8" and status == 504:
        transfer["state"] = "new"
    if fault == "F9" and retry:
        account["debits"].append("phantom")
    if fault == "F10" and transfer["id"] == "Y":
        account["debits"][-1] = "misfiled"
    return status


def execute(probe, fault=None):
    if fault is not None and fault not in FAULTS:
        raise ValueError("Unknown fault")
    account = {"balance": 100, "debits": []}
    transfers = {}
    statuses = []
    for key, amount, timeout in probe.steps:
        transfer = transfers.setdefault(
            key, {"id": key, "amount": amount, "state": "new", "attempts": 0}
        )
        statuses.append(invoke(account, transfer, timeout, fault))
    x = transfers["X"]
    return {
        **reference(
            statuses,
            account["balance"],
            len(account["debits"]),
            x["state"],
            x["attempts"],
        ),
        "ids": account["debits"],
    }


def measure(probe):
    expected = {**probe.expected, "ids": ["X", "Y"][: probe.expected["count"]]}
    if execute(probe) != expected:
        raise ValueError(f"Repaired control failed for {probe.id}")
    observed = {fault: execute(probe, fault) for fault in FAULTS}
    mismatches = {
        fault: [field for field in expected if actual[field] != expected[field]]
        for fault, actual in observed.items()
        if actual != expected
    }

    def catches(checks):
        return [
            fault
            for fault, differ in mismatches.items()
            if any(key in differ for key in checks)
        ]

    found = catches(probe.assertions)
    return {
        "id": probe.id,
        "title": probe.title,
        "calls": len(probe.steps),
        "steps": [{"id": k, "amount": a, "timeout": t} for k, a, t in probe.steps],
        "expected": expected,
        "asserts": probe.assertions,
        "found": found,
        "mismatches": mismatches,
        "observed": {fault: observed[fault] for fault in mismatches},
        "uniqueChecks": {
            key: [
                fault
                for fault in found
                if fault not in catches(set(probe.assertions) - {key})
            ]
            for key in probe.assertions
        },
        "additional": {
            key: [fault for fault in catches([key]) if fault not in found]
            for key in expected
            if key not in probe.assertions
        },
    }


def coverage(tests):
    return {fault for test in tests for fault in test["found"]}


def minimize(tests):
    """Exact set cover with deterministic call cost and lexical tie breaks."""
    target = coverage(tests)
    rows = sorted(tests, key=lambda t: t["id"])
    for size in range(len(rows) + 1):
        matches = (
            group for group in combinations(rows, size) if coverage(group) == target
        )
        best = min(
            matches, key=lambda group: sum(t["calls"] for t in group), default=None
        )
        if best is not None:
            return list(best)
    raise ValueError("No matching suite")


def validate_plan(rows, strengthened=False):
    """Run selected assertions a second time on clean state, including the survivor."""
    selected = minimize(rows)
    detected = set()
    for row in selected:
        probe = next(p for p in PROBES if p.id == row["id"])
        expected = {**probe.expected, "ids": ["X", "Y"][: probe.expected["count"]]}
        checks = (*probe.assertions, "ids") if strengthened else probe.assertions
        for fault in [None, *FAULTS]:
            actual = execute(probe, fault)
            if any(actual[key] != expected[key] for key in checks):
                detected.add(fault)
    if detected != coverage(rows):
        raise ValueError("Selected tests did not reproduce the full detection set")
    return {
        "selected": [r["id"] for r in selected],
        "calls": sum(r["calls"] for r in selected),
        "detected": [fault for fault in FAULTS if fault in detected],
        "survivors": [fault for fault in FAULTS if fault not in detected],
    }


def suite():
    tests = [measure(probe) for probe in PROBES]
    enhanced = [
        {**row, "found": row["found"] + row["additional"]["ids"]} for row in tests
    ]
    for row in tests:
        other = [test for test in tests if test["id"] != row["id"]]
        row["same"] = [t["id"] for t in other if row["found"] == t["found"]]
        row["exclusive"] = [f for f in row["found"] if f not in coverage(other)]
    return {
        "faults": [{"id": key, "title": name} for key, name in FAULTS.items()],
        "tests": tests,
        "baseline": validate_plan(tests),
        "strengthened": validate_plan(enhanced, True),
    }
