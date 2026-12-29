"""Create fresh local evidence without changing the published snapshot."""

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import psycopg

from assurance.lab.durable import cluster
from examples.theatre.cases import catalogue

from .drills import run_drills, verify
from .failures import EngineeringFailure
from .timing import PROTOCOL, comparison, measure, validate_workloads


def run():
    for key in list(os.environ):
        if key.startswith("PG") or key in ("DATABASE_URL", "RI_DATABASE_URL"):
            del os.environ[key]
    os.environ["TMPDIR"] = "/tmp"
    data = {
        "recorded": datetime.now(UTC).isoformat(timespec="seconds"),
        "protocol": PROTOCOL,
    }
    try:
        with cluster() as params:
            with psycopg.connect(**params) as db:
                data["postgres"] = db.info.server_version
            data["drills"] = run_drills(params)
            data["performance"] = measure(params)
        validate_workloads(data["performance"])
        data["theatre"] = catalogue()
        verify(
            [b["passed"] for b in data["theatre"]["builds"]] == [6, 7, 9],
            "Reservation controls drifted",
        )
    except Exception as error:
        raise EngineeringFailure(data, error) from error
    data["recorded"] = datetime.now(UTC).isoformat(timespec="seconds")
    return data


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", type=Path, required=True, metavar="OUTPUT")
    cli.add_argument("--compare", type=Path, metavar="PREVIOUS")
    cli.add_argument(
        "--strict",
        action="store_true",
        help="Fail when any non-injected comparison has a slowdown",
    )
    args = cli.parse_args()
    if args.verify.resolve() == Path("evaluation/engineering/report.json").resolve():
        cli.error("Use a fresh output location to preserve the reference run")
    reference = None
    if args.compare:
        if args.compare.resolve() == args.verify.resolve():
            cli.error("Reference and output must be different files")
        reference = json.loads(args.compare.read_text())
        if "validation" in reference:
            cli.error("A failed, pending or unverified report cannot be a reference")
        verify(reference["protocol"] == PROTOCOL, "Incompatible timing protocol")
        validate_workloads(reference["performance"])
    try:
        data = run()
    except EngineeringFailure as error:
        save(args.verify, error.report)
        print("Engineering failed · " + error.report["validation"]["category"])
        raise SystemExit(1) from None
    alerts = []
    for index, row in enumerate(data["performance"]):
        if reference:
            row["previous_delta"] = comparison(
                reference["performance"][index]["repeat"], row["repeat"]
            )
        for field in ("repeat_delta", "previous_delta"):
            if row.get(field, {}).get("regression"):
                alerts.append(f"{row['name']} ({field})")
    if reference:
        data["compared_to"] = reference["recorded"]
    if alerts and args.strict:
        data["validation"] = {"status": "failed", "category": "strict timing alert"}
    save(args.verify, data)
    if alerts:
        print("Investigate performance changes · " + ", ".join(alerts))
        if args.strict:
            raise SystemExit(1)
    print(
        f"Engineering · 4 drills, 3 delay controls, 27 reservation traces, {len(alerts)} timing alerts"
    )


if __name__ == "__main__":
    main()
