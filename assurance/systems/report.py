"""Recheck exact observed outcomes separately from the services and migrations."""

import hashlib
import json
from pathlib import Path

from . import identity, migrations, schedules, services

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "evaluation/v10/systems"
REPORT = DEST / "report.json"
TRACES = DEST / "traces.json"
OBSERVATIONS = DEST / "observations.json"

# Expected states at each *interruption*, before any replay. The two services
# have independent transaction boundaries and independent durable storage.
EXPECTED_STATES = {
    "write-open": (0, 0, 0),
    "write-saved": (1, 0, 1),
    "cut-request": (1, 0, 1),
    "credit-open": (1, 0, 1),
    "credit-saved": (1, 1, 1),
    "cut-reply": (1, 1, 1),
    "checkpoint-open": (1, 1, 1),
    "checkpoint-saved": (1, 1, 0),
}


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"


def expect(label, actual, expected):
    if encoded(actual) != encoded(expected):
        raise ValueError(f"Inconsistent evidence for {label}")


def fingerprint():
    inputs = [
        *sorted(Path(__file__).parent.glob("*.py")),
        ROOT / "assurance/lab/durable.py",
    ]
    h = hashlib.sha256()
    for path in inputs:
        h.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def balances(debit, credit, pending):
    return {
        "debits": debit,
        "credits": credit,
        "pending": pending,
        "senderCents": 10000 - 2500 * debit,
        "receiverCents": 2500 * credit,
    }


def check_live(live):
    cases = live["services"]
    expect(
        "interruption coverage", [case["name"] for case in cases], list(EXPECTED_STATES)
    )
    expect(
        "injection labels",
        [(row["name"], row["interruption"]) for row in cases],
        services.BOUNDARIES,
    )
    for case in cases:
        key = case["name"]
        before = EXPECTED_STATES[key]
        expect(key + " before replay", case["before"], balances(*before))
        expect(
            key + " after debit restart",
            case["restart"],
            balances(*(before if before[0] else (1, 0, 1))),
        )
        for stage in ("after", "redelivery"):
            expect(key + " " + stage, case[stage], balances(1, 1, 0))
        expect(key + " convergence", case["converged"], True)
    plans = live["migrations"]
    expect(
        "migration outcomes",
        [
            (
                p["rows"],
                p["changedRows"],
                p["verdict"],
                p["downRestored"],
                p["restored"],
            )
            for p in plans
        ],
        [
            (4, 0, "PASS", True, True),
            (4, 3, "BLOCK", False, True),
            (4, 0, "BLOCK", True, True),
            (4, 2, "BLOCK", True, True),
            (4, 3, "BLOCK", False, True),
        ],
    )
    for plan in plans:
        expect("payment count", len(plan["changes"]), plan["changedRows"])
        expect("finding severity", bool(plan["risks"]), plan["verdict"] == "BLOCK")
    expect(
        "column differences",
        [[col["column"] for col in plan["columns"]] for plan in plans],
        [["reference"], ["amount"], ["currency"], [], ["memo"]],
    )
    expect(
        "payment default",
        [(p["beforeDefault"], p["afterDefault"]) for p in plans],
        [("USD", "USD")] * 2 + [("USD", "EUR")] + [("USD", "USD")] * 2,
    )
    for plan, expected in (
        (plans[1], {"p1": [10020, 10000], "p2": [2549, 2500], "p4": [1250, 1300]}),
        (plans[3], {"p1": [10020, 10019], "p2": [2549, 2550]}),
    ):
        expect(
            "individual payment values",
            {
                c["id"]: [c["before"]["amountCents"], c["after"]["amountCents"]]
                for c in plan["changes"]
            },
            expected,
        )


def build(observed):
    live = {
        "migrations": migrations.assess(observed["migrations"]),
        "services": observed["services"],
    }
    check_live(live)
    summary, traces = schedules.run()
    report = {
        "scope": "Synthetic refund schedules and payment data. Local PostgreSQL and loopback service runs.",
        "sourceSha256": fingerprint(),
        "observationSha256": hashlib.sha256(encoded(observed).encode()).hexdigest(),
        "schedules": summary,
        "identity": identity.exercise(),
        **live,
    }
    return report, traces


def stored(file):
    data = json.loads(file.read_bytes())
    if file.read_bytes() != encoded(data).encode():
        raise ValueError(f"Noncanonical or duplicate fields in {file.name}")
    return data


def verify(live=None):
    report = stored(REPORT)
    measured = stored(OBSERVATIONS)
    if live is not None:
        expect("live database and process observations", live, measured)
    actual, traces = build(measured)
    expect("observed trials and sources", actual, report)
    expect("minimized schedules", traces, stored(TRACES))
    return report
