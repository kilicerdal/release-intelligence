"""Check JUnit partitions, compare executed assertions or rerun fixed draft tests."""

import argparse
import json
import os
from pathlib import Path

from assurance.intake.evidence import decode

from . import native, quality, report, shards, timing


def run_probes():
    # pytest treats even FORCE_COLOR=0 as a request for markup. The archived
    # runner checks literal source locations in JUnit, so request plain text
    # explicitly and restore the caller's preference even if a probe fails.
    previous = os.environ.get("PY_COLORS")
    os.environ["PY_COLORS"] = "0"
    try:
        return native.run()
    finally:
        if previous is None:
            os.environ.pop("PY_COLORS", None)
        else:
            os.environ["PY_COLORS"] = previous


def read_file(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 4_000_000:
        raise ValueError("Expected a regular JSON document under 4 MB")
    return decode(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "verify", help="Recompute the recorded checks without external processes"
    )
    commands.add_parser("live", help="Repeat both native and timing experiments")
    commands.add_parser("native", help="Execute only the three native frameworks")
    commands.add_parser("time", help="Repeat the cold and warm PostgreSQL benchmark")
    check = commands.add_parser(
        "shards", help="Check untrusted JUnit reports against a trusted partition plan"
    )
    check.add_argument("--plan", required=True, type=Path)
    check.add_argument("--reports", required=True, type=Path)
    score = commands.add_parser("quality", help="Inspect measured assertion strength")
    score.add_argument("measurements", type=Path)
    paths = commands.add_parser(
        "plan", help="Show the presubmit and release plan for changed paths"
    )
    paths.add_argument("changed", nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "shards":
            result = shards.check(read_file(args.plan), read_file(args.reports))
            print(json.dumps(result, indent=2))
            return int(result["decision"] != "COMPLETE")
        if args.command == "quality":
            print(json.dumps(quality.assess(read_file(args.measurements)), indent=2))
            return 0
        if args.command == "time":
            record = timing.measure()
            print(
                report.encode(
                    {"measurement": record, "summary": timing.summarize(record)}
                )
            )
            return 0
        if args.command == "plan":
            print(
                json.dumps(
                    timing.choose(args.changed, report.verify()["timing"]), indent=2
                )
            )
            return 0
        summary = report.verify()
        if args.command in ("live", "native"):
            observed = run_probes()
            if observed != report.read("observations")["runners"]:
                raise ValueError("Different native results")
            if args.command == "live":
                latest = timing.measure()
                print(
                    report.encode(
                        {"timing": latest, "summary": timing.summarize(latest)}
                    )
                )
        print(
            f"{args.command} · 42 paired executions, 12 maintenance controls, 9 partition scenarios, {summary['timing']['trials']} timing trials per arm"
        )
        return 0
    except native.NativeError as exc:
        print(
            json.dumps(
                {"runner": exc.language, "failure": exc.kind, "detail": str(exc)}
            )
        )
        return 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if args.command in ("quality", "shards"):
            parser.error("Invalid input. Check the plan, test IDs and report schema.")
        raise SystemExit(f"Suite check failed: {exc}") from exc


if __name__ == "__main__":
    raise SystemExit(main())
