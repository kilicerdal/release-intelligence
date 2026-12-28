"""The obligations for the fixed sandbox are independent of what the runner collected."""

import json
from dataclasses import asdict, dataclass
from types import MappingProxyType

from assurance.proofs import Proof
from observations import SETTLE

VERSION = "settlement-1"
OK = (False, 200)
LOST = (True, 504)
RETRY = (LOST, OK)


@dataclass(frozen=True)
class Obligation:
    name: str
    key: str
    scenario: str
    cents: int
    responses: tuple[tuple[bool, int], ...]
    balance: int
    debits: int = 1
    state: str = "settled"


# Do not generate this list from replay.CASES, Proof.expected or submitted reports.
CASES = (
    Obligation("timeout_2500", "SET-104", "timeout", 2500, RETRY, 97500),
    Obligation("timeout_50000", "SET-104", "timeout", 50000, RETRY, 50000),
    Obligation("high_50001", "SET-104", "high", 50001, RETRY, 49999),
    Obligation("high_99999", "SET-104", "high", 99999, RETRY, 1),
    Obligation("high_100000", "SET-104", "high", 100000, RETRY, 0),
    Obligation(
        "funds_100001",
        "SET-102",
        "funds",
        100001,
        ((True, 409), (False, 409)),
        100000,
        0,
        "pending",
    ),
    Obligation("exact_100000", "SET-105", "exact", 100000, (OK,), 0),
    Obligation("replay_2500", "SET-103", "replay", 2500, (OK, OK), 97500),
    Obligation("repeat_2500", "SET-104", "repeat", 2500, (LOST, LOST, OK), 97500),
    Obligation("normal_2500", "SET-101", "normal", 2500, (OK,), 97500),
)
INDEX = MappingProxyType({c.name: c for c in CASES})


def manifest():
    return json.loads(
        json.dumps({"version": VERSION, "cases": [asdict(c) for c in CASES]})
    )


def links(key, names=INDEX):
    return [case.name for case in CASES if case.key == key and case.name in names]


def issues(data):
    """Missing observations are coverage gaps. Missing obligations invalidate the scope."""
    if not data.get("assurance"):
        if (
            "registry" in data
            or "variant" in data
            or data.get("collector") in {"replay-2", "replay-3", "surefire-1"}
            or any("proof" in t for t in data["tests"])
        ):
            return ["Assertion evidence cannot be downgraded to route coverage."]
        return []
    java = data.get("collector") == "surefire-1" and "variant" not in data
    if java:
        names = list(data.get("custom", {}).get("mapping", {}).values())
        if not names or len(names) != len(set(names)) or set(names) - INDEX.keys():
            return ["Unknown settlement test in the Java configuration."]
    else:
        if (
            not data.get("assurance")
            or data.get("collector") != "replay-3"
            or data.get("registry") != manifest()
        ):
            return [
                "Missing or changed settlement registry. Run the current collector."
            ]
        names = list(INDEX)
    by_key = {INDEX[n].key for n in names}
    rows = [r for r in data["requirements"] if r[0].startswith("SET-")]
    if (
        len(rows) != len(by_key)
        or {r[0] for r in rows} != by_key
        or any(
            r[6] != SETTLE or r[7] != links(r[0], names) or r[4] != "bank/settlement.py"
            for r in rows
        )
        or not by_key <= set(data.get("impact", {}).get("affected", by_key))
        or data["file"] != "bank/settlement.py"
        or not java
        and "impact" not in data
    ):
        return ["Test obligations differ from the registered settlement scope."]
    if any(t["name"] not in names for t in data["tests"]):
        return ["Unregistered settlement test identity."]
    return []


def supports(key, test, collector):
    """Match independent obligations as well as the internal consistency of the proof."""
    try:
        proof = Proof.model_validate(test["proof"])
        result = proof.result()
    except (KeyError, ValueError):
        return False
    if collector == "replay-3" and (
        proof.source != "assurance/replay.py · exercise"
        or test["proof"].get("origin") != "captured"
    ):
        return False
    if (
        not result["supported"]
        or result["requirement"] != key
        or any(result[k] != test.get(k) for k in ("name", "calls", "assertions"))
    ):
        return False
    item = INDEX.get(test["name"])
    if not item or (key, proof.scenario, proof.amount) != (
        item.key,
        item.scenario,
        item.cents,
    ):
        return False
    expected = {"balance": item.balance, "debits": item.debits, "state": item.state}
    return (
        proof.payment == 1
        and proof.origin == "captured"
        and tuple((c.timeout, c.status) for c in proof.calls) == item.responses
        and {a["field"]: a["actual"] for a in result["assertions"]} == expected
        and test.get("requirement") == key
        and test.get("sequence") is True
        and test.get("status") == "passed"
        and json.dumps(test.get("expectedCalls")) == json.dumps(item.responses)
        and not test.get("missing")
    )
