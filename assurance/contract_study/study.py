"""Score frozen comparisons. The checker receives only two OpenAPI documents."""

import hashlib
import json
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "evaluation/contract-study"
CHECKER = ("assurance/signals/contracts.py", "assurance/signals/finite.py")
SOURCES = CHECKER + (
    "assurance/contract_study/study.py",
    "assurance/contract_study/fixtures.py",
)


def encoded(obj):
    return (
        json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, expected):
    content = path.read_bytes()
    if digest(content) != expected:
        raise ValueError(f"Fingerprint mismatch for {path.name}")
    return json.loads(content)


def source_identity():
    return {
        "sha256": {path: digest((ROOT / path).read_bytes()) for path in SOURCES},
        "jsonschema": version("jsonschema"),
    }


def document(item, revision):
    media = {"content": {"application/json": {"schema": item[revision]}}}
    reply = {"description": "Courier update"}
    post = {"responses": {"200": reply}}
    if item["direction"] == "request":
        post["requestBody"] = {"required": True, **media}
    elif item["direction"] == "response":
        reply.update(media)
    else:
        raise ValueError("Expected request or response")
    return {
        "openapi": "3.1.0",
        "info": {"title": "Dispatch", "version": "1"},
        "paths": {item["route"]: {"post": post}},
    }


def predict(packet, compare):
    predictions = {}
    for code, item in packet.items():
        before, after = document(item, "before"), document(item, "after")
        try:
            findings = compare(before, after)
            kinds = [finding["kind"] for finding in findings]
            if not set(kinds) <= {"Breaking", "Review", "Compatible"}:
                raise ValueError("Unknown verdict")
        except (
            ValueError,
            TypeError,
            LookupError,
            ArithmeticError,
            RecursionError,
        ) as exc:
            # Retain the failing case and continue. Never convert errors into clears.
            kinds = [f"Error: {type(exc).__name__}"]
        predictions[code] = kinds
    return predictions


def score(packet, predictions, key):
    if packet.keys() != predictions.keys() or packet.keys() != key.keys():
        raise ValueError("Mismatched example IDs")
    groups = {
        direction: {
            "breaks": 0,
            "compatible": 0,
            "direct_breaks": 0,
            "direct_clears": 0,
            "strict_misses": 0,
            "strict_false_alarms": 0,
            "review_flags": 0,
        }
        for direction in ("request", "response")
    }
    mismatches = {}
    controls = {"total": 0, "exact_reviews": 0}
    errors = 0
    for code, case in packet.items():
        expected = key[code]["expected"]
        actual = predictions[code]
        exact = actual == [expected]
        errors += any(v.startswith("Error:") for v in actual)
        if not exact:
            mismatches[code] = {"expected": expected, "actual": actual}
        if expected == "Review":
            controls["total"] += 1
            controls["exact_reviews"] += exact
            continue
        flagged = bool({"Breaking", "Review"}.intersection(actual))
        row = groups[case["direction"]]
        row["review_flags"] += "Review" in actual
        if expected == "Breaking":
            row["breaks"] += 1
            row["direct_breaks"] += exact
            row["strict_misses"] += not flagged
        elif expected == "Compatible":
            row["compatible"] += 1
            row["direct_clears"] += exact
            row["strict_false_alarms"] += flagged
        else:
            raise ValueError(f"Unknown expectation for {code}")
    if controls["total"] != 8 or any(
        row["breaks"] != 12 or row["compatible"] != 12 for row in groups.values()
    ):
        raise ValueError("Incomplete or unbalanced study")
    return {
        "name": "Dispatch",
        "comparisons": groups,
        "policy_controls": controls,
        "errors": errors,
        "mismatches": mismatches,
        "passed": not mismatches and errors == 0,
    }
