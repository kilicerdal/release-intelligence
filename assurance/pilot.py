"""Produce two private offline review exercises and score completed response files."""

import argparse
import json
from pathlib import Path
from statistics import median
from typing import Literal

from pydantic import Field

from assurance.proofs import Strict
from intelligence import evaluate

# Keep author expectations separate. Rehearsal cases are unsuitable for a blind trial once seen.
CASES = [
    (
        "P41",
        "Waive postage for a package at exactly 250 g",
        "A 249 g parcel ships free",
        "A 250 g parcel ships free",
        "missing",
    ),
    (
        "P42",
        "Reject a parcel above 30 kg",
        "A 30 kg parcel is accepted",
        "A 31 kg parcel is rejected",
        "passed",
    ),
    (
        "P43",
        "Retain tracking history after rerouting",
        "History remains on the initial route",
        "History remains after the new route",
        "retired",
    ),
    (
        "P44",
        "Deliver one notification for repeated scans",
        "One scan sends one message",
        "Two identical scans send one message",
        "failure",
    ),
    (
        "P45",
        "Return a label fee after a first cancellation",
        "An existing label is cancelled",
        "The credited amount matches the fee",
        "passed",
    ),
    (
        "P46",
        "Prevent weekend pickup in an excluded region",
        "Excluded region blocks Saturday",
        "Excluded region blocks Sunday",
        "missing",
    ),
    (
        "P47",
        "Cap a fuel surcharge at 800 cents",
        "A small surcharge stays unchanged",
        "An 801 cent surcharge becomes 800",
        "retired",
    ),
    (
        "P48",
        "Keep a package on hold after a failed identity check",
        "A valid identity releases the package",
        "An invalid identity preserves the hold",
        "failure",
    ),
]
LABELS = [
    "Needs review",
    "Ready",
    "Insufficient evidence",
    "Needs review",
    "Ready",
    "Needs review",
    "Insufficient evidence",
    "Needs review",
]


class Answer(Strict):
    id: str
    assisted: bool
    initial: Literal["Needs review", "Ready", "Insufficient evidence"]
    final: Literal["Needs review", "Ready", "Insufficient evidence"]
    seconds: float = Field(gt=0, allow_inf_nan=False)
    reason: str = Field(min_length=5, max_length=500)


class Sheet(Strict):
    reviewer: Literal["A", "B"]
    answers: list[Answer]


def packet(reviewer):
    order = list(range(len(CASES)))
    if reviewer == "B":
        order = order[2:] + order[:2]
    output = []
    for i in order:
        key, requirement, base, check, status = CASES[i]
        tests = [{"name": base, "status": "passed"}]
        if status != "missing":
            tests.append(
                {"name": check, "status": "passed" if status == "retired" else status}
            )
        data = {
            "revision": key,
            "file": "parcel",
            "complete": status != "retired",
            "tests": tests,
            "requirements": [
                [
                    key,
                    requirement,
                    "Critical",
                    requirement,
                    "parcel",
                    "Dispatch",
                    "POST /quote",
                    [check],
                ]
            ],
        }
        result = evaluate(data, key)
        assisted = (i % 2 == 0) == (reviewer == "A")
        output.append(
            {
                "id": key,
                "requirement": requirement,
                "expected": check,
                "tests": tests,
                "availability": "Original artifacts expired"
                if status == "retired"
                else "Artifacts intact",
                "hint": result["status"] + " · " + result["rows"][0]["level"]
                if assisted
                else "",
            }
        )
    return output


def score(sheets):
    rows = [Sheet.model_validate(s) for s in sheets]
    if len(rows) != 2 or {r.reviewer for r in rows} != {"A", "B"}:
        raise ValueError("Expected both distinct reviewer packets")
    results = {True: [], False: []}
    expected = dict(zip((r[0] for r in CASES), LABELS, strict=True))
    initial = {}
    for row in rows:
        for answer, item in zip(row.answers, packet(row.reviewer), strict=True):
            if answer.id != item["id"] or answer.assisted != bool(item["hint"]):
                raise ValueError("Unexpected case order or intervention")
            results[answer.assisted].append(answer)
            initial.setdefault(answer.id, set()).add(answer.initial)
    report = {"initial_disagreements": [k for k, v in initial.items() if len(v) > 1]}
    for assisted, values in results.items():
        report["with_summary" if assisted else "control"] = {
            "n": len(values),
            "matches": sum(a.final == expected[a.id] for a in values),
            "unsafe_ready": sum(
                a.final == "Ready" and expected[a.id] != "Ready" for a in values
            ),
            "median_seconds": median(a.seconds for a in values),
        }
    return report


def build(out):
    out.mkdir(exist_ok=True, parents=True)
    for reviewer in ("A", "B"):
        template = Path(__file__).with_name("pilot.html").read_text()
        (out / f"review-{reviewer}.html").write_text(
            template.replace("PACKET_DATA", json.dumps(packet(reviewer))).replace(
                "REVIEWER_ID", reviewer
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".local/pilot"))
    parser.add_argument("--score", nargs=2, type=Path)
    args = parser.parse_args()
    if args.score:
        print(
            json.dumps(score([json.loads(p.read_text()) for p in args.score]), indent=2)
        )
    else:
        build(args.out)
