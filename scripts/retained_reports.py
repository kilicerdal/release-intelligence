"""Recount browser states and replay retained outcomes without launching services."""

import hashlib
import io
import json
import math
import re
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "accessibility": "accessibility.json",
    "contrast": "gradient-checks.json",
    "portable": "portable-audit.json",
    "portable-contrast": "portable-contrast.json",
    "java-mutations": "mutations.xml",
    "python-mutations": "mutations.json",
    "engineering": "engineering.json",
    "scale": "benchmarks.json",
    "recovery": "recovery.json",
}
VIEWS = Path(__file__).with_name("verification_views.json")


def require(condition):
    if not condition:
        raise ValueError("Report contradicts its verification protocol")


def same(actual, expected):
    """Reject type substitutions such as true for 1 even inside nested records."""
    require(
        json.dumps(actual, sort_keys=True, allow_nan=False)
        == json.dumps(expected, sort_keys=True, allow_nan=False)
    )


def inventory(name):
    # Independent of the collectors. A missing collector iteration must not
    # shorten the expected matrix, even when another result takes its place.
    spec = json.loads(VIEWS.read_bytes())[name]
    return tuple(product(("light", "dark"), spec["widths"], spec["views"]))


def matrix(name, rows, field):
    require(type(rows) is list)
    required = inventory(name)
    pending = set(required)
    require(len(pending) == len(required) == len(rows) > 0)
    for row in rows:
        key = row["theme"], row["width"], row[field]
        require(type(row["width"]) is int and key in pending)
        pending.remove(key)
    require(not pending)


def views(data):
    counts = {}
    for page, scan, follow, field in (
        ("dashboard", "accessibility", "contrast", "route"),
        ("portable", "portable", "portable-contrast", "dest"),
    ):
        rows = data[scan]
        if page == "portable":
            require(rows["requests"] == [] and rows["errors"] == [])
            rows = rows["log"]
        matrix(page, rows, field)
        matrix(follow, data[follow], "url")
        sampled = set()
        for result in data[follow]:
            require(type(result["values"]) is list)
            for item in result["values"]:
                require(type(item["min"]) in (int, float) and 4.5 <= item["min"] <= 21)
                for key in ("selector", "color"):
                    require(type(item[key]) is str and item[key].strip())
                sampled.add((result["theme"], result["width"], result["url"]))
        for row in rows:
            if page == "portable":
                require(type(row["overflow"]) is int and row["overflow"] == 0)
                require(row["violations"] == [])
            else:
                require(row["issues"] == [])
            require(row["incomplete"] in ([], ["color-contrast"]))
            if row["incomplete"]:
                require((row["theme"], row["width"], row[field]) in sampled)
        counts[page] = len(rows)
    return counts


def reference(name):
    return json.loads((ROOT / "evaluation" / name).read_bytes())


def positive(value):
    require(type(value) in (float, int) and math.isfinite(value) and value > 0)


def timestamp(value):
    require(datetime.fromisoformat(value).tzinfo == UTC)


def recovery(data):
    # The committed history and expected recovery state are deterministic.
    # Wall times, the restore point and the dump itself vary across executions.
    expected = reference("v4/drill.json")
    positive(data["crash"]["recovery_ms"])
    expected["crash"]["recovery_ms"] = data["crash"]["recovery_ms"]
    migration = data["migration"]
    timestamp(migration["point"])
    require(re.fullmatch("[0-9a-f]{64}", migration["dump_sha256"]))
    positive(migration["restore_ms"])
    for key in ("point", "dump_sha256", "restore_ms"):
        expected["migration"][key] = migration[key]
    for workload, control in expected["load"].items():
        row = data["load"][workload]
        for field in ("p95_ms", "p99_ms", "seconds", "throughput", "queue_p95_ms"):
            require(type(row[field]) in (float, int) and row[field] >= 0)
            control[field] = row[field]
        positive(row["seconds"])
        positive(row["throughput"])
        require(row["p95_ms"] <= row["p99_ms"])
        # The runner records seconds to four decimals and throughput to one.
        low = max(0, row["seconds"] - 0.00005) * (row["throughput"] - 0.05)
        high = (row["seconds"] + 0.00005) * (row["throughput"] + 0.05)
        require(low <= row["requests"] <= high)
    same(data, expected)


def mutations(data):
    from assurance.benchmarks import MUTANTS
    from assurance.lab.properties import SEED, direct
    from assurance.lab.scenarios import Scenario, corrected

    results = []
    for (name, fn, *_), row in zip(MUTANTS, data["results"], strict=True):
        witness = Scenario.model_validate(row["input"])
        control = direct(corrected, witness)
        failed = direct(fn, witness)
        require(control["outcome"] == "Pass" and failed["outcome"] == "Failure")
        results.append(
            {
                "mutant": name,
                "seed": SEED,
                "input": witness.model_dump(),
                "killed_by": failed["failed"],
                "status": "Killed",
                "actual": failed["actual"],
                "expected": control["actual"],
            }
        )
    same(
        data,
        {
            "results": results,
            "budget": 350,
            "seed": SEED,
            "invalid": [],
            "survivors": [],
            "equivalent": [],
        },
    )


def pit(body):
    from assurance.benchmarks import pit_grid

    if b"<!DOCTYPE" in body.upper() or b"\0" in body:
        raise ValueError("Unexpected XML declaration")
    root = ET.fromstring(body.decode("utf-8"))
    require(root.tag == "mutations" and len(root) == 9)
    require(all(int(row.attrib["numberOfTestsRun"]) > 0 for row in root))
    # Validate all nine distinct bytecode sites, operators and killing tests.
    same(pit_grid(io.BytesIO(body)), pit_grid())


def benchmark(data):
    from assurance import benchmarks

    timestamp(data["recorded"])
    require(set(data) == {"recorded", "protocol", "sources", "python", "java", "scale"})
    require(set(data["scale"]) == {"postgres", "cases"})
    require(type(data["scale"]["postgres"]) is int and data["scale"]["postgres"] > 0)
    same(data["protocol"], benchmarks.PROTOCOL)
    same(data["sources"], benchmarks.fingerprints())
    recorded = reference("benchmarks/report.json")
    # The benchmarks step independently reruns these two fixed control grids.
    same(data["python"], recorded["python"])
    same(data["java"], recorded["java"])
    settings = product(benchmarks.HISTORIES, benchmarks.READERS)
    for (size, readers), row in zip(settings, data["scale"]["cases"], strict=True):
        samples = row["passes"]
        same(
            row,
            {
                "cards": size,
                "readers": readers,
                "passes": samples,
                "samples_sha256": hashlib.sha256(
                    benchmarks.encoded(samples)
                ).hexdigest(),
                **benchmarks.summarize(samples, readers),
            },
        )


def engineering(data):
    from assurance.engineering.timing import PROTOCOL, WORKLOADS, validate_workloads
    from examples.theatre.cases import catalogue

    timestamp(data["recorded"])
    require(
        set(data)
        == {"recorded", "postgres", "theatre", "drills", "protocol", "performance"}
    )
    require(type(data["postgres"]) is int and data["postgres"] > 0)
    same(data["protocol"], PROTOCOL)
    same(data["theatre"], catalogue())
    drills = reference("engineering/report.json")["drills"]
    # Any one of the eight buyers can win. Check the receipt against the
    # successful request and require all seven others to have been refused.
    winner = data["drills"][2]["evidence"]["results"].index("Reserved")
    expected = drills[2]["evidence"]
    expected["results"] = ["Unavailable"] * 8
    expected["results"][winner] = "Reserved"
    expected["final"]["ticket"] = f"R{winner}"
    expected["final"]["seat"].update(hold=f"R{winner}", customer=f"Guest {winner}")
    same(data["drills"], drills)
    validate_workloads(data["performance"])
    for row, (_, description, _) in zip(data["performance"], WORKLOADS, strict=True):
        require(row["description"] == description)


VALIDATORS = {
    "java-mutations": pit,
    "python-mutations": mutations,
    "engineering": engineering,
    "scale": benchmark,
    "recovery": recovery,
}


def validate(stage, body, decode):
    try:
        data = body if stage == "java-mutations" else decode(body)
        if stage in VALIDATORS:
            VALIDATORS[stage](data)
        return data
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        ArithmeticError,
        AssertionError,
        RuntimeError,
        ET.ParseError,
    ) as exc:
        raise ValueError(f"Invalid {stage} result") from exc
