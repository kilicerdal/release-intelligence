"""Controlled perturbations of genuine, isolated Northstar provider executions."""

import argparse
import json
from copy import deepcopy
from functools import lru_cache

from analysis_engine import ROOT
from assurance import registry, replay
from assurance.proofs import Proof
from intelligence import evaluate

REPORT = ROOT / "evaluation/v7.0/verdicts.json"
HIGH = ("high_50001", "high_99999", "high_100000")
# Variants are fixed before collecting any test output. All substitutions happen
# on copies. The real provider runs and the saved review queue remain intact.
SCENARIOS = {
    "complete": (
        "repaired",
        "All cases present",
        "Each registered retry finished with one debit and the expected balance.",
    ),
    "omitted": (
        "stable",
        "Skip three cases",
        "The runner skipped every high-value retry. All seven remaining checks passed.",
    ),
    "substituted": (
        "stable",
        "Reuse a passing test",
        "Three labels claim high-value payments. Each proof actually shows a $25 retry.",
    ),
    "boundary": (
        "repaired",
        "Move the boundary",
        "The $500.01 case was replaced by $999.99. Both belong to the same requirement.",
    ),
    "weak": (
        "repaired",
        "Remove one assertion",
        "The test observed the balance but never checked it against the expected amount.",
    ),
    "failed": (
        "stable",
        "Run the missing tests",
        "The retry returned 409 after a committed debit. The payment stayed unconfirmed.",
    ),
    "stale": (
        "repaired",
        "Change the revision",
        "The evidence belongs to a different build. A fresh collection is required.",
    ),
}


@lru_cache(maxsize=3)
def fixture(version):
    return replay.prepare(version)[0]


def change(data, mode, target=HIGH[0]):
    tests = data["tests"]
    by_name = {t["name"]: t for t in tests}
    if mode == "omitted":
        tests[:] = [t for t in tests if t["name"] not in HIGH]
    elif mode == "single":
        tests.remove(by_name[target])
    elif mode in {"substituted", "boundary", "weak"}:
        for name in HIGH if mode == "substituted" else [target]:
            source = {
                "substituted": "timeout_2500",
                "boundary": "high_99999",
                "weak": name,
            }[mode]
            proof = Proof.model_validate({**by_name[source]["proof"], "name": name})
            if mode == "weak":
                proof.checked.remove("balance")
            tests[tests.index(by_name[name])] = proof.result()
    elif mode == "duplicate":
        tests.append(deepcopy(tests[0]))
    elif mode not in {"complete", "failed", "stale"}:
        raise ValueError("Unknown experiment")
    return data


def assess(data, mode):
    return evaluate(
        data, "changed" if mode == "stale" else data["revision"], archived=True
    )


def describe(mode):
    version, label, note = SCENARIOS[mode]
    data = change(deepcopy(fixture(version)), mode)
    result = assess(data, mode)
    row = next(r for r in result["rows"] if r["key"] == "SET-104")
    tests = {t["name"]: t for t in data["tests"]}

    def describe_case(case):
        test = tests.get(case.name, {})
        proof = test.get("proof", {})
        return {
            "name": case.name,
            "expected": case.cents,
            "actual": proof.get("amount"),
            "scenario": proof.get("scenario"),
            "states": [c["status"] for c in proof.get("calls", [])],
            "checked": proof.get("checked", []),
            "state": proof.get("state"),
            "balance": proof.get("balance"),
            "debits": proof.get("debits"),
            "outcome": "Absent"
            if not test
            else "Unverified"
            if not result["valid"]
            else "Failed"
            if case.name in row["failed"]
            else "Direct"
            if case.name in row["direct"]
            else "Incomplete",
        }

    return {
        "id": mode,
        "label": label,
        "note": note,
        "version": version,
        "policy": result["policy"],
        "status": result["status"],
        "checks": len(tests),
        "passed": sum(t["status"] == "passed" for t in tests.values()),
        "coverage": row["level"],
        "action": result["findings"][0]["action"]
        if result["findings"]
        else "Keep the full retry matrix in the next build.",
        "evidence": [describe_case(c) for c in registry.CASES if c.key == "SET-104"],
    }


def verify():
    rows = [describe(name) for name in SCENARIOS]
    expected = ["Ready", *["Needs review"] * 5, "Insufficient evidence"]
    if [row["status"] for row in rows] != expected:
        raise ValueError("Unexpected release decision")
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("verify", "record"))
    rows = verify()
    if cli.parse_args().action == "record":
        with REPORT.open("x") as handle:
            json.dump(rows, handle, indent=2)
            handle.write("\n")
    elif json.loads(REPORT.read_text()) != rows:
        raise ValueError("Showcase disagrees with a fresh replay")
    print("Seven release decisions reproduced from three providers")
