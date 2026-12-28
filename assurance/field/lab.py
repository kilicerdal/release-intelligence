"""Reproduce five synthetic release experiments. Requires only Python 3.11+."""

import argparse
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path


@dataclass(frozen=True)
class Trial:
    title: str
    requirement: str
    rule: str
    setup: str
    assertion: str
    fix: str


TRIALS = {
    "payments": Trial(
        "Refunds",
        "PAYMENT-482",
        "All refunds share one payment limit.",
        "Both workers see the opening balance before either one writes.",
        "Compare the ordered credit list after both requests.",
        "Recheck remaining principal inside the write boundary.",
    ),
    "reservations": Trial(
        "Reservations",
        "SEAT-27",
        "A delayed expiry may release only the original seat hold.",
        "A customer may have acquired a newer hold on the same seat.",
        "Assert the surviving hold ID, including reacquisition by the same owner.",
        "Match both the customer and the original hold ID.",
    ),
    "claims": Trial(
        "Claims intake",
        "CLAIM-12",
        "A resubmitted claim may contain two lines with the same price.",
        "A fictional claim is delivered twice. All identifiers are synthetic.",
        "Compare each credited line ID exactly once across both deliveries.",
        "Deduplicate by claim and line ID, never by price.",
    ),
    "library": Trial(
        "Library loans",
        "LOAN-14",
        "A book is overdue only after the end of its due date.",
        "A member returns a book near its due date, including leap day.",
        "Compare the overdue flag against the first late day.",
        "Use a strict comparison against the local due date.",
    ),
    "fulfillment": Trial(
        "Parcel fees",
        "SHIP-39",
        "Each started half kilogram costs one delivery unit.",
        "A parcel can exceed a weight tier by a single gram.",
        "Check the billed units against explicit weight bands.",
        "Round the weight upward before assigning units.",
    ),
}


def candidate(domain, d):
    if domain == "payments":
        return [c for c in d["requests"] if c <= d["cap"]]
    if domain == "reservations":
        return None if d["owner"] == d["eventOwner"] else d["hold"]
    if domain == "claims":
        seen = {}
        for claim, line, price in d["delivery"] * 2:
            seen.setdefault((claim, price), line)
        return list(seen.values())
    if domain == "library":
        return d["returned"] >= d["due"]
    if domain == "fulfillment":
        return max(
            1,
            int(
                (Decimal(d["grams"]) / 500).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            ),
        )
    raise ValueError("Unknown domain")


def repair(domain, d):
    if domain == "payments":
        remaining = d["cap"]
        credits = []
        for amount in d["requests"]:
            if 0 < amount <= remaining:
                remaining -= amount
                credits.append(amount)
        return credits
    if domain == "reservations":
        return (
            None
            if (d["owner"], d["hold"]) == (d["eventOwner"], d["eventHold"])
            else d["hold"]
        )
    if domain == "claims":
        seen = {}
        for claim, line, _ in d["delivery"] * 2:
            seen.setdefault((claim, line), line)
        return list(seen.values())
    if domain == "library":
        return date.fromisoformat(d["returned"]) > date.fromisoformat(d["due"])
    if domain == "fulfillment":
        return (d["grams"] + 499) // 500
    raise ValueError("Unknown domain")


def fixture(domain, index):
    """Construct outcomes from the planned variant independently of the service."""
    if type(index) is not int or not 0 <= index < 80:
        raise ValueError("Choose an example from 0 through 79")
    i, k = divmod(index, 4)
    if domain == "payments":
        a, b = 6000 + 17 * i, 4000 + 13 * i
        over = [1000, 0, 1, -1][k]
        return {"cap": a + b, "requests": [a, b + over]}, (
            [a] if k in (0, 2) else [a, b + over]
        )
    if domain == "reservations":
        hold = f"H{i + 21}"
        old = f"H{i}"
        owner = f"C{i}"
        return {
            "owner": owner,
            "hold": hold,
            "eventOwner": owner if k < 2 else "prior",
            "eventHold": old if k % 2 == 0 else hold,
        }, (None if k == 1 else hold)
    if domain == "claims":
        amount = 3500 + i
        claim = f"F{i}"
        return {"delivery": [[claim, "L1", amount], [claim, "L2", amount + k]]}, [
            "L1",
            "L2",
        ]
    if domain == "library":
        due = date(2028, 2, 29) + timedelta(days=i * 30)
        returned = due + timedelta(days=[0, 1, -1, 7][k])
        return {"due": due.isoformat(), "returned": returned.isoformat()}, k in (1, 3)
    if domain == "fulfillment":
        units = i + 2
        return {"grams": 500 * (units - 1) + [1, 249, 250, 500][k]}, units
    raise ValueError("Unknown domain")


def run(domain, index):
    data, expected = fixture(domain, index)
    observed = candidate(domain, data)
    fixed = repair(domain, data)
    expected_text = json.dumps(expected)
    return {
        "case": index,
        "input": data,
        "expected": expected,
        "candidate": observed,
        "repair": fixed,
        "blocked": json.dumps(observed) != expected_text,
        "repaired": json.dumps(fixed) == expected_text,
    }


# Exact outcome file retained from the separately verified v10 investigation.
CASE_DIGEST = "93a51b752162f3949e76b60f19a602b98fa59d3d57e14cb59fe4bf9fb13eee4e"


def observations():
    return {name: [run(name, n) for n in range(80)] for name in TRIALS}


def benchmark(records=None):
    if records is None:
        records = observations()
    rows = []
    for domain, meta in TRIALS.items():
        cases = records[domain]
        rows.append(
            {
                "domain": domain,
                **vars(meta),
                "cases": len(cases),
                "detected": sum(x["blocked"] for x in cases),
                "controlPass": sum(not x["blocked"] for x in cases),
                "repaired": sum(x["repaired"] for x in cases),
                "samples": cases[:4],
            }
        )
    return {
        "scope": "Bounded synthetic scenarios, 20 input groups and 4 variants per domain",
        "runs": sum(2 * r["cases"] for r in rows),
        "domains": rows,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--domain", choices=TRIALS)
    cli.add_argument("--case", type=int, default=0)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    if args.verify:
        saved = Path(__file__).with_name("results.json")
        records = observations()

        def matches(path, expected):
            return (
                path.read_bytes()
                == (json.dumps(expected, indent=2, allow_nan=False) + "\n").encode()
            )

        cases = saved.with_name("observations.json")
        if (
            not matches(saved, benchmark(records))
            or not matches(cases, records)
            or hashlib.sha256(cases.read_bytes()).hexdigest() != CASE_DIGEST
        ):
            raise SystemExit("Evidence differs from the executable examples")
    print(
        json.dumps(
            run(args.domain, args.case) if args.domain else benchmark(), indent=2
        )
    )
