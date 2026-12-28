"""Replay the mutation grid and measure the actual PostgreSQL review queue."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from math import ceil
from pathlib import Path
from threading import Barrier
from time import perf_counter_ns
from xml.etree import ElementTree

import psycopg

from access import Identity
from analysis_engine import ROOT
from assurance.lab.durable import cluster
from assurance.lab.scenarios import (
    Scenario,
    corrected,
    execute,
    original,
    stable,
    variant,
)
from assurance.replay import encoded, strict
from assurance.review_index import queue

REPORT = ROOT / "evaluation/benchmarks/report.json"
PIT = ROOT / "evaluation/v4/pit.xml"
SOURCES = [
    "schema.sql",
    "assurance/benchmarks.py",
    "assurance/review_index.py",
    "assurance/junit.py",
    "assurance/lab/scenarios.py",
    "assurance/replay.py",
    "assurance/study.py",
    "bank/api.py",
    "bank/settlement.py",
    "bank/previous.py",
    "bank/repaired.py",
    "examples/java/src/main/java/ri/LegacyReceipt.java",
    "examples/java/src/test/java/ri/LegacyReceiptTest.java",
    "evaluation/v4/pit.xml",
]
PROBES = [
    ("Pay once", 2500, [False]),
    ("Retry once", 2500, [True, False]),
    ("Retry above half", 50001, [True, False]),
    ("Spend all", 100000, [False]),
    ("Retry twice", 2500, [True, True, False]),
    ("Replay success", 2500, [False, False]),
    ("Pay one cent", 1, [False]),
]
MUTANTS = [
    (
        "Attempt-specific key",
        original,
        "bank/settlement.py",
        "A new debit key on each attempt can charge the customer twice.",
    ),
    (
        "Late reconciliation",
        stable,
        "bank/previous.py",
        "The funds check runs before recognition of the existing debit. A retry can be rejected even after the money moved.",
    ),
    (
        "Exclusive limit",
        strict,
        "assurance/replay.py",
        "The first request rejects a payment equal to the opening balance.",
    ),
    (
        "Phantom debit",
        variant(8),
        "assurance/study.py",
        "The third attempt subtracts another payment without adding a ledger entry. Only the balance check catches it.",
    ),
    (
        "Repeated callback",
        variant(23),
        "assurance/study.py",
        "A completed transfer can lose money when its success is replayed. The ledger still has a single debit.",
    ),
    (
        "Minimum payment",
        variant(21),
        "assurance/lab/scenarios.py",
        "The provider rejects a valid one-cent payment.",
    ),
]
HISTORIES = (240, 1200, 4800)
READERS = (1, 4, 8)
READS = 96
PAGE_SIZE = 12
# Equal work per point. The last scenario tests an access restriction as well as
# a queue filter. Each tuple describes a status, page number and project scope.
REQUESTS = (
    ("All", 1, None),
    ("All", 2, None),
    ("Critical", 1, None),
    ("Pending", 1, ("northstar",)),
)
PROTOCOL = {
    "schema": 1,
    "cards": list(HISTORIES),
    "readers": list(READERS),
    "reads_per_pass": READS,
    "warmup_per_reader": 1,
    "passes": 2,
    "size": PAGE_SIZE,
    "queries": [
        {"status": status, "page": page, "projects": list(scope) if scope else None}
        for status, page, scope in REQUESTS
    ],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprints():
    return {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}


def mutation_grid():
    """Check the healthy provider first, then run every cell with a fresh account."""
    probes = []
    for name, amount, losses in PROBES:
        scenario = Scenario(amount=amount, timeouts=losses)
        control = execute(corrected, scenario)
        require(control["outcome"] == "Pass", f"Invalid control for {name}")
        probes.append(
            {
                "name": name,
                "amount": amount,
                "lost": losses,
                "expected": control["actual"],
            }
        )

    rows = []
    for name, fn, path, effect in MUTANTS:
        results = []
        for _, amount, losses in PROBES:
            cell = execute(fn, Scenario(amount=amount, timeouts=losses))
            require(cell["outcome"] in {"Pass", "Failure"}, "Incomplete mutation probe")
            results.append({"failed": cell["failed"], "actual": cell["actual"]})
        require(any(x["failed"] for x in results), f"No witness for {name}")
        rows.append(
            {"name": name, "source": path, "effect": effect, "results": results}
        )
    return {"probes": probes, "mutants": rows}


def pit_grid(path=PIT):
    """Map PIT bytecode locations to the Java source. Keep distinct mutators per index."""
    source = (
        (ROOT / "examples/java/src/main/java/ri/LegacyReceipt.java")
        .read_text()
        .splitlines()
    )
    rows = []
    for row in ElementTree.parse(path).getroot().findall("mutation"):
        line = int(row.findtext("lineNumber"))
        killer = row.findtext("killingTest", "")
        require(
            row.get("status") == "KILLED"
            and row.get("detected") == "true"
            and row.findtext("mutatedClass") == "ri.LegacyReceipt"
            and row.findtext("mutatedMethod") == "accepts"
            and 0 < line <= len(source)
            and "[method:" in killer,
            "Unrecognized PIT result",
        )
        rows.append(
            {
                "line": line,
                "code": source[line - 1].strip(),
                "index": int(row.findtext("indexes/index")),
                "operator": row.findtext("mutator").rsplit(".", 1)[-1],
                "change": row.findtext("description"),
                "test": killer.split("[method:")[-1].split("(")[0],
                "status": row.get("status"),
            }
        )
    require(
        len(rows) == len({(r["line"], r["index"], r["operator"]) for r in rows}) == 9,
        "PIT inventory must contain nine distinct mutations",
    )
    return sorted(rows, key=lambda row: (row["line"], row["index"], row["operator"]))


def populate(db, cards):
    """Two attempts per review. Every third newest card carries an open requirement."""
    require(
        db.info.user == "drill" and Path(db.info.host).name.startswith("ri-drill-"),
        "Only isolated drill clusters are allowed",
    )
    previous = db.execute("select count(*) from analyses").fetchone()[0]
    require(previous < cards and previous in (0, *HISTORIES), "Unexpected history size")
    db.execute(
        """INSERT INTO analyses(project, snapshot)
        SELECT CASE WHEN mod(n,4) IN (1,2) THEN 'northstar' ELSE 'parcel' END, '{}'::jsonb
        FROM generate_series(%s::int,%s::int) n ORDER BY n""",
        (previous + 1, cards),
    )
    db.execute(
        """INSERT INTO review_cards(analysis, scope, sequence_no, attempt, created, ended, runtime, details)
        SELECT id, jsonb_build_array(project,'custom','demo/queue',(id+1)/2),
               (id+1)/2, (2-mod(id,2))::int, created, created, 'bench',
               jsonb_build_object('title','Synthetic review '||((id+1)/2),'valid',true,
                 'critical',CASE WHEN mod(id,6)=0 THEN '["SET-104"]'::jsonb ELSE '[]'::jsonb END)
        FROM analyses WHERE id>%s""",
        (previous,),
    )
    db.execute(
        """INSERT INTO decisions(analysis,reviewer,outcome,rationale,assessment)
        SELECT id,'demo','Hold','Awaiting evidence','Needs review' FROM analyses WHERE mod(id,10)=0 and id>%s""",
        (previous,),
    )
    for table in ("review_cards", "decisions", "review_targets"):
        db.execute("ANALYZE " + table)


def expected(cards, kind):
    """Independent fixture oracle. Rank the latest attempt in each scope."""
    status, page, projects = REQUESTS[kind]
    eligible = []
    for key in range(2, cards + 1, 2):
        project = "northstar" if key % 4 == 2 else "parcel"
        critical = key % 6 == 0
        if projects and project not in projects:
            continue
        if status == "Critical" and not critical:
            continue
        if status == "Pending" and key % 10 == 0:
            continue
        eligible.append((critical, key, project))
    ranked = sorted(eligible, reverse=True)
    return len(ranked), ranked[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]


def check_page(result, oracle):
    total, entries = oracle
    require(
        result["total"] == total and len(result["items"]) == len(entries),
        "Wrong page size or result count",
    )
    for row, (critical, key, project) in zip(result["items"], entries, strict=True):
        require(
            row["id"] == key
            and row["attempt"] == 2
            and row["scope"] == [project, "custom", "demo/queue", key // 2]
            and row["valid"] is True
            and bool(row["critical"]) == critical
            and bool(row["history"]) == (key % 10 == 0),
            "Unreconciled queue row",
        )


def request(db, kind):
    status, page, projects = REQUESTS[kind]
    return queue(
        db,
        Identity(projects=projects),
        "bench",
        page=page,
        size=PAGE_SIZE,
        term="",
        status=status,
        practice=False,
    )


def distribution(samples, elapsed):
    require(
        len(samples) > 0 and all(type(v) is int and v > 0 for v in samples),
        "Invalid latency sample",
    )
    require(type(elapsed) is int and elapsed >= max(samples), "Invalid wall clock")
    ordered = sorted(samples)
    return {
        **{f"p{p}": ordered[ceil(len(samples) * p / 100) - 1] for p in (50, 95, 99)},
        "rate": round(len(samples) * 1_000_000 / elapsed, 2),
    }


def summarize(passes, readers):
    require(len(passes) == 2, "Missing sweep")
    samples = []
    elapsed = 0
    for group in passes:
        observed = group["workers_us"]
        wall = group["wall_us"]
        require(
            len(observed) == readers
            and all(len(row) == READS // readers for row in observed),
            "Missing worker samples",
        )
        for worker in observed:
            distribution(worker, wall)
            require(sum(worker) <= wall, "Worker ran longer than wall clock")
            samples.extend(worker)
        elapsed += wall
    return distribution(samples, elapsed)


def timed_pass(params, readers, oracles):
    ticks = []
    start = Barrier(readers, action=lambda: ticks.append(perf_counter_ns()), timeout=30)

    def reader(i):
        with psycopg.connect(**params, autocommit=True) as db:
            warmup = i % len(REQUESTS)
            check_page(request(db, warmup), oracles[warmup])
            start.wait()
            samples = []
            captures = []
            for j in range(READS // readers):
                kind = (i + j) % len(REQUESTS)
                before = perf_counter_ns()
                result = request(db, kind)
                duration = perf_counter_ns() - before
                samples.append(duration // 1000)
                captures.append((result, kind))
            end = perf_counter_ns()
            for result, kind in captures:
                check_page(result, oracles[kind])
            return samples, end

    with ThreadPoolExecutor(max_workers=readers) as pool:
        captures = list(pool.map(reader, range(readers)))
    return {
        "workers_us": [row for row, _ in captures],
        "wall_us": (max(end for _, end in captures) - ticks[0]) // 1000,
    }


def measure():
    cases = []
    with cluster() as params, psycopg.connect(**params, autocommit=True) as db:
        db.execute((ROOT / "schema.sql").read_text())
        version = db.info.server_version
        for cards in HISTORIES:
            populate(db, cards)
            oracles = [expected(cards, k) for k in range(len(REQUESTS))]
            groups = {n: [] for n in READERS}
            for readers in (*READERS, *reversed(READERS)):
                groups[readers].append(timed_pass(params, readers, oracles))
            for readers, passes in groups.items():
                cases.append(
                    {
                        "cards": cards,
                        "readers": readers,
                        "passes": passes,
                        **summarize(passes, readers),
                    }
                )
    return {"postgres": version, "cases": cases}


def validate(report):
    require(encoded(report["protocol"]) == encoded(PROTOCOL), "Unexpected protocol")
    expected = fingerprints()
    if report.get("recorded") == json.loads(REPORT.read_bytes())["recorded"]:
        archive = ROOT / "evaluation/history/v5.1"
        for name in (
            "schema.sql",
            "assurance/replay.py",
            "assurance/junit.py",
            "assurance/benchmarks.py",
        ):
            expected[name] = sha256(
                (archive / (name + ".txt")).read_bytes()
            ).hexdigest()
    require(report["sources"] == expected, "Benchmark inputs have changed")
    require(
        encoded(report["python"]) == encoded(mutation_grid()),
        "Python mutation replay disagrees",
    )
    require(
        encoded(report["java"]) == encoded(pit_grid()), "Java PIT evidence disagrees"
    )
    stamp = datetime.fromisoformat(report["recorded"])
    require(
        stamp.tzinfo == UTC and type(report["scale"]["postgres"]) is int,
        "Missing execution context",
    )
    cases = report["scale"]["cases"]
    require(
        [(c["cards"], c["readers"]) for c in cases]
        == [(size, n) for size in HISTORIES for n in READERS],
        "Unexpected reader or history sizes",
    )
    for row in cases:
        summary = summarize(row["passes"], row["readers"])
        require(
            all(row[k] == v for k, v in summary.items()),
            "Published latency disagrees with samples",
        )
        require(
            row["samples_sha256"] == sha256(encoded(row["passes"])).hexdigest(),
            "Timing sample hash changed",
        )


def run():
    scale = measure()
    for row in scale["cases"]:
        row["samples_sha256"] = sha256(encoded(row["passes"])).hexdigest()
    return {
        "recorded": datetime.now(UTC).isoformat(timespec="seconds"),
        "protocol": PROTOCOL,
        "sources": fingerprints(),
        "python": mutation_grid(),
        "java": pit_grid(),
        "scale": scale,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="mode", required=True)
    modes.add_parser("run").add_argument("--out", required=True, type=Path)
    modes.add_parser("verify").add_argument("--report", type=Path, default=REPORT)
    args = cli.parse_args()
    if args.mode == "run":
        if args.out.exists():
            cli.error("Choose a new output path. Saved reports are never overwritten.")
        result = run()
        validate(result)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x") as handle:
            json.dump(result, handle, indent=2, allow_nan=False)
            handle.write("\n")
    else:
        result = json.loads(args.report.read_bytes())
        validate(result)
    rows = result["python"]["mutants"]
    survivors = sum(not any(v["failed"] for v in row["results"][:2]) for row in rows)
    print(
        f"{survivors}/6 baseline survivors, 0/6 expanded survivors, 9 PIT kills, {len(result['scale']['cases']) * READS * 2} queue reads ({args.mode})"
    )


if __name__ == "__main__":
    main()
