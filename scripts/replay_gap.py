"""Test the archived and current release gates against identical controlled changes."""

import hashlib
import importlib
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from assurance import rollout
from assurance.rollout import selection

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "evaluation/history/v8.0/assurance/rollout"
REPORT = ROOT / "evaluation/v8.4/gate-comparison.json"
SOURCES = {
    "__init__.py": "aa61edc59dad5b592498c880888dc8c9157ed547181ff56bee9c62536da2fecc",
    "selection.py": "14a9cba3e78cc99cab6ab5c6e10fe249ee67669c2e3c1c546c2febe56453be83",
}
FAULTS = {
    "unchanged": lambda a, b: (a, b),
    "missing": lambda a, b: (a,),
    "duplicated": lambda a, b: (a, b, b),
    "reordered": lambda a, b: (b, a),
    "cent shifted": lambda a, b: (a + 1, b - 1),
}


def archived():
    """Load only the two pinned first-party modules, with no external path input."""
    with tempfile.TemporaryDirectory() as location:
        package = Path(location) / "archived_gate"
        package.mkdir()
        for name, checksum in SOURCES.items():
            body = (OLD / (name + ".txt")).read_bytes()
            if hashlib.sha256(body).hexdigest() != checksum:
                raise ValueError("Unrecognized historical source")
            (package / name).write_bytes(body)
        with patch.object(sys, "path", [location, *sys.path]):
            if (
                "archived_gate" in sys.modules
                or "archived_gate.selection" in sys.modules
            ):
                raise ValueError("Unexpected archived module")
            try:
                return importlib.import_module(
                    "archived_gate"
                ), importlib.import_module("archived_gate.selection")
            finally:
                sys.modules.pop("archived_gate.selection", None)
                sys.modules.pop("archived_gate", None)


def evaluate(engine, probes, fault):
    original = engine.serve

    def altered(row, version):
        statuses, credits = original(row, version)
        return statuses, fault(*credits) if len(credits) == 2 else credits

    orders = list(engine.traffic())
    changed = set()
    shortfall = 0
    stream = hashlib.sha256()
    for row in orders:
        before = original(row, "repair")
        after = altered(row, "repair")
        stream.update(
            json.dumps(
                [row.number, row.original, row.amounts, row.concurrent, before, after]
            ).encode()
        )
        if before != after:
            changed.add(row.number)
            shortfall += max(0, sum(before[1]) - sum(after[1]))
    with patch.object(engine, "serve", altered), patch.object(probes, "serve", altered):
        replay = engine.replay("repair")
        failures = probes.execute(orders, "repair", probes.PROBES)
    flagged = {entry["id"] for entry in replay["incidents"]}
    return {
        "orders": len(orders),
        "changed": len(changed),
        "missingCents": shortfall,
        "stream": stream.hexdigest(),
        "detected": len(flagged & changed),
        "missed": len(changed - flagged),
        "falseAlarms": len(flagged - changed),
        "decision": replay["waves"][-1]["action"],
        "failingProbes": failures,
    }


def compare():
    past = archived()
    report = {}
    for name, mutate in FAULTS.items():
        old = evaluate(*past, mutate)
        new = evaluate(rollout, selection, mutate)
        if (
            old["stream"] != new["stream"]
            or new["orders"] != 10000
            or new["missed"]
            or new["falseAlarms"]
            or new["decision"] != ("Pause" if new["changed"] else "Continue")
        ):
            raise ValueError(f"Gate comparison failed for {name}")
        report[name] = {"v8.0": old, "v8.4": new}
    return report


if __name__ == "__main__":
    result = compare()
    if result != json.loads(REPORT.read_bytes()):
        raise SystemExit("Comparison differs from the recorded replay")
    for label, versions in result.items():
        print(
            label,
            *(
                f"{key} · {data['decision']} · {data['missed']} missed · {data['falseAlarms']} false alarms"
                for key, data in versions.items()
            ),
        )
