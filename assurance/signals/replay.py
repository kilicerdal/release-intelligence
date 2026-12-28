"""Build a deterministic teaching history from real providers and a virtual clock."""

import hashlib
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import HTTPException

from bank.previous import settle as stable
from bank.repaired import settle as repaired
from bank.settlement import settle as original

from .analysis import clusters, risk, stability
from .contracts import compare

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "examples/signals"
REPORT = ROOT / "evaluation/signals/report.json"
PROVIDERS = {
    "original": (original, "bank/settlement.py"),
    "stable": (stable, "bank/previous.py"),
    "repaired": (repaired, "bank/repaired.py"),
}
ARRIVALS = (18, 47, 26, 62, 38)
CASES = [
    ("once", "Confirm once", "SET-101", 2500, (False,)),
    ("timeout", "Lost confirmation", "SET-104", 2500, (True, False)),
    ("repeat", "Two lost responses", "SET-104", 2500, (True, True, False)),
    ("half", "Half the balance", "SET-104", 50000, (True, False)),
    ("boundary", "Above half", "SET-104", 50001, (True, False)),
    ("full", "Full balance", "SET-104", 100000, (True, False)),
    ("over", "Exceeds funds", "SET-102", 100001, (False,)),
    ("replay", "Replay a success", "SET-103", 2500, (False, False)),
]


def read_json(path):
    def unique(items):
        obj = dict(items)
        if len(obj) != len(items):
            raise ValueError("JSON object contains duplicate keys")
        return obj

    def reject(value):
        raise ValueError(f"Invalid number {value}")

    def parse_float(token):
        # Avoid a rounded limit or enum member silently changing the verdict.
        value = float(token)
        try:
            recovered = (
                Decimal(int(value)) if value.is_integer() else Decimal(str(value))
            )
            if math.isfinite(value) and Decimal(token) == recovered:
                return value
        except InvalidOperation:
            pass
        raise ValueError("JSON number exceeds the supported precision or range")

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique,
        parse_constant=reject,
        parse_float=parse_float,
    )


def payment(provider, amount, lost):
    account = {"balance": 100000, "debits": []}
    transfer = {"id": "payment", "amount": amount, "attempts": 0, "state": "pending"}
    codes = []
    for timeout in lost:
        try:
            provider(account, transfer, timeout)
            codes.append(200)
        except HTTPException as exc:
            codes.append(exc.status_code)
            if exc.status_code != 504:
                break
    accepted = amount <= 100000
    expected = {
        "statuses": [504 if x else 200 for x in lost] if accepted else [409],
        "balance": 100000 - amount if accepted else 100000,
        "debits": int(accepted),
        "state": "settled" if accepted else "pending",
    }
    actual = {
        "statuses": codes,
        "balance": account["balance"],
        "debits": len(account["debits"]),
        "state": transfer["state"],
    }
    return {"expected": expected, "actual": actual}


def run_revision(revision):
    provider, path = PROVIDERS[revision["provider"]]
    rows = [
        {
            "id": key,
            "name": name,
            "requirement": req,
            "source": path,
            "amount": amount,
            "runs": [payment(provider, amount, lost) for _ in ARRIVALS],
        }
        for key, name, req, amount, lost in CASES
    ]
    deadline = revision["deadline"]
    rows.append(
        {
            "id": "receipt",
            "name": "Receipt visibility",
            "requirement": "UI-01",
            "source": "assurance/signals/replay.py",
            "amount": 0,
            "runs": [
                {
                    "expected": {"visible": True},
                    "actual": {"visible": delay <= deadline},
                    "arrival": delay,
                    "deadline": deadline,
                }
                for delay in ARRIVALS
            ],
        }
    )
    attempts = []
    for row in rows:
        for i, run in enumerate(row["runs"], 1):
            attempts.append(
                {
                    "revision": revision["id"],
                    "environment": "controlled",
                    "test": row["id"],
                    "attempt": i,
                    "outcome": "pass" if run["expected"] == run["actual"] else "fail",
                }
            )
    summary = {s["test"]: s for s in stability(attempts)}
    return [{**row, **summary[row["id"]]} for row in rows]


def first_seen(history, group):
    # Stop at an interruption in this signature. A previous, resolved
    # occurrence elsewhere in the series is a different investigation.
    first = len(history)
    for i in range(len(history) - 1, -1, -1):
        if not any(g["signature"] == group["signature"] for g in history[i]["groups"]):
            break
        first = i
    return first


def report():
    history = read_json(FIXTURES / "history.json")
    specs = {
        name: read_json(FIXTURES / f"{name}.json")
        for name in ("baseline", "required-channel", "extended")
    }
    diffs = [
        {"before": before, "after": after, "changes": compare(a, b)}
        for before, a in specs.items()
        for after, b in specs.items()
    ]
    revisions = []
    parent = "root"
    for revision in history:
        tests = run_revision(revision)
        source = PROVIDERS[revision["provider"]][1]
        baseline = compare(specs["baseline"], specs[revision["contract"]])
        material = {
            "parent": parent,
            "revision": revision,
            "provider_source": (ROOT / source).read_text(),
            "openapi": specs[revision["contract"]],
        }
        digest = hashlib.sha256(
            json.dumps(material, sort_keys=True).encode()
        ).hexdigest()
        groups = clusters(tests)
        for group in groups:
            i = first_seen(revisions, group)
            group["first"] = history[i]["id"]
            group["previous"] = history[i - 1]["id"] if i else ""
        revisions.append(
            {
                **revision,
                "digest": digest,
                "parent": parent,
                "tests": tests,
                "groups": groups,
                "risk": risk(tests, baseline),
                "changes": baseline,
            }
        )
        parent = digest
    return {
        "version": 1,
        "synthetic": True,
        "contractReference": "baseline",
        "revisions": revisions,
        "comparisons": diffs,
    }
