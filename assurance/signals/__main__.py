"""Run from the project root with python -m assurance.signals."""

import argparse
import json
from pathlib import Path

from .analysis import stability
from .contracts import compare
from .replay import REPORT, read_json, report


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check JSON contracts or replay the synthetic release history."
    )
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser(
        "verify", help="Rebuild in memory and compare with the recorded report"
    )
    commands.add_parser("report", help="Print a new report to stdout")
    reruns = commands.add_parser("stability", help="Aggregate a local rerun JSON file")
    reruns.add_argument("input", type=Path)
    api = commands.add_parser("contract", help="Compare two local OpenAPI 3 JSON files")
    api.add_argument("before", type=Path)
    api.add_argument("after", type=Path)
    api.add_argument(
        "--strict", action="store_true", help="Return 1 on breaking or review findings"
    )
    args = parser.parse_args(argv)
    try:
        if args.action == "verify":
            output = report()
            if json.dumps(output, sort_keys=True) != json.dumps(
                read_json(REPORT), sort_keys=True
            ):
                parser.error("Release history differs from the recorded report")
            n = sum(len(row["runs"]) for r in output["revisions"] for row in r["tests"])
            print(
                f"Verified {len(output['revisions'])} synthetic commits, {n} attempts, {len(output['comparisons'])} directional contract comparisons"
            )
            return 0
        if args.action == "contract":
            output = compare(read_json(args.before), read_json(args.after))
        elif args.action == "stability":
            output = stability(read_json(args.input))
        else:
            output = report()
        print(json.dumps(output, indent=2, allow_nan=False))
        return int(
            args.action == "contract"
            and args.strict
            and any(c["kind"] != "Compatible" for c in output)
        )
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
