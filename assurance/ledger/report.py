"""Pin the drill inputs and verify observations against independent control outcomes."""

import hashlib
import json
from pathlib import Path

from .finance import DATA, SCALE, calendar, conversions, statements
from .incident import incident
from .rollout import combinations, recovery, release_gate

REPORT = DATA / "report.json"


def source_hash():
    code = Path(__file__).parent
    digest = hashlib.sha256()
    paths = [
        *code.glob("*.py"),
        code / "schema.sql",
        DATA / "book.csv",
        DATA / "statement.csv",
    ]
    for path in sorted(paths, key=lambda p: p.name):
        digest.update(path.name.encode("ascii") + b"\x00" + path.read_bytes() + b"\x00")
    return digest.hexdigest()


def expect(name, observed, expected):
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(f"Ledger {name} departed from its control")


def check_database(db):
    """Check every reported field, including the intentionally faulty outcomes."""
    one = {"tokens": ["P17"], "balance": 97500}
    participants = {"processes": 4, "connections": 4, "waiting": 4}
    expect(
        "concurrency",
        db["protected"],
        {
            **participants,
            **one,
            "results": ["posted", "replayed", "replayed", "replayed"],
        },
    )
    expect(
        "duplicate control",
        db["faulty"],
        {
            **participants,
            "tokens": ["P17@1", "P17@2", "P17@3", "P17@4"],
            "balance": 90000,
            "results": ["posted"] * 4,
        },
    )
    expect(
        "before commit",
        db["before"],
        {
            "exit": 72,
            "beforeRetry": {"tokens": [], "balance": 100000},
            "retry": "posted",
            **one,
        },
    )
    expect(
        "after commit",
        db["after"],
        {
            "exit": 73,
            "beforeRetry": one,
            "retry": "replayed",
            **one,
        },
    )
    expect(
        "input binding",
        db["controls"],
        {
            "results": [
                "invalid",
                "invalid",
                "posted",
                "conflict",
                "replayed",
                "declined",
            ],
            "tokens": ["P17"],
            "balance": 0,
        },
    )
    routes = [
        ("v1", "v1", ["P17"]),
        ("v1", "v2", ["P17", "P17@2"]),
        ("v2", "v1", ["P17", "P17@1"]),
        ("v2", "v2", ["P17@1", "P17@2"]),
    ]
    expect(
        "routing",
        db["mixed"],
        [
            {
                "first": a,
                "second": b,
                "tokens": keys,
                "balance": 100000 - len(keys) * 2500,
                "retry": "replayed" if len(keys) == 1 else "posted",
                "passed": len(keys) == 1,
            }
            for a, b, keys in routes
        ],
    )
    expect("persisted receipts", db["formats"], recovery())
    expect(
        "rollback",
        [(f["format"], f["forward"], f["rollback"]) for f in db["formats"]],
        [("dual", True, True), ("legacy", True, True), ("nested", True, False)],
    )
    expect(
        "drill list",
        sorted(db),
        ["after", "before", "controls", "faulty", "formats", "mixed", "protected"],
    )


def build(database):
    check_database(database)
    matrix = combinations()
    builds = release_gate()
    failed = [
        (r["build"], r["retry"], r["scoped"])
        for r in builds
        if not r["observation"]["passed"]
    ]
    expect("combined flags", failed, [("Combined", True, True)])
    expect(
        "clean + repair",
        [r[k]["passed"] for r in matrix for k in ("clean", "repair")],
        [True] * 8,
    )
    expect(
        "lost reply",
        [r["timeout"]["passed"] for r in matrix],
        [True, True, True, False],
    )
    timeline = incident(matrix)
    expect(
        "customer impact",
        [timeline[k] for k in ("culprit", "seconds", "declined", "closingMatch")],
        ["R732", 360, True, True],
    )
    reconciliation = statements()
    expect(
        "statement controls",
        [r["matched"] for r in reconciliation.values()],
        [False, True, True],
    )
    expect("balanced totals", reconciliation["break"]["totalsMatch"], True)
    return {
        "schema": 1,
        "sourceSha256": source_hash(),
        "database": database,
        "builds": builds,
        "flags": matrix,
        "incident": timeline,
        "statements": reconciliation,
        "calendar": calendar(),
        "conversions": conversions(),
        "precision": SCALE,
    }


def verify(report):
    expect("recorded data", report, build(report["database"]))


def stored():
    return json.loads(REPORT.read_text(encoding="utf-8"))
