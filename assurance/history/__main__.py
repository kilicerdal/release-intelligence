"""Investigate a release in local Git history. No checkout or network fetch."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from . import historical, investigation, report, verify
from .gitstore import MAX_FILE
from .probe import decode


def read_input(path):
    if (
        path.is_symlink()
        or not path.is_file()
        or not 0 < path.stat().st_size <= MAX_FILE
    ):
        raise ValueError("Expected a regular input under 256 KB")
    return path.read_bytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser(
        "verify", help="Check archived cases and repeat the Git experiments offline"
    )
    modes.add_parser("show", help="Print a fresh report")
    modes.add_parser(
        "browser", help="Repeat all nine TypeScript controls in local Chromium"
    )
    source = modes.add_parser(
        "source", help="Match excerpts to an existing local eai-engineering clone"
    )
    source.add_argument("--repo", type=Path, required=True)
    demo = modes.add_parser(
        "bundle", help="Write a self-contained passing and failing fixture"
    )
    demo.add_argument("--out", type=Path, required=True, help="New ZIP path")
    trace = modes.add_parser(
        "investigate", help="Find a first-parent failure and validate the changed lines"
    )
    trace.add_argument("--repo", type=Path, required=True)
    trace.add_argument("--good", required=True)
    trace.add_argument("--bad", required=True)
    trace.add_argument(
        "--probe", type=Path, required=True, help="JSON probe definition"
    )
    trace.add_argument(
        "--runner",
        type=Path,
        help="Explicitly execute this trusted Python runner. Runs locally without a security sandbox.",
    )
    trace.add_argument(
        "--out",
        type=Path,
        help="New private ZIP containing both exact source files and any custom runner",
    )
    args = parser.parse_args(argv)
    try:
        if args.mode == "show":
            result = report()
        elif args.mode == "verify":
            data = verify()
            result = {
                "cases": len(data["historical"]["cases"]),
                "commits": data["bisect"]["count"],
                "firstBad": data["bisect"]["firstBad"],
                "orders": len(data["merge"]["deployments"]),
            }
        elif args.mode in {"browser", "source"}:
            result = historical.run(
                live=args.mode == "browser", repository=getattr(args, "repo", None)
            )
        elif args.mode == "bundle":
            with TemporaryDirectory() as directory:
                outcome = investigation.demo(Path(directory) / "chain")
                result = {
                    "sha256": investigation.pack(outcome, investigation.DEMO, args.out)
                }
        else:
            spec = decode(read_input(args.probe))
            runner = read_input(args.runner) if args.runner else None
            outcome = investigation.investigate(
                args.repo, args.good, args.bad, spec, runner
            )
            result = dict(outcome[0])
            if result["status"] != "FOUND":
                print(json.dumps(result, indent=2))
                raise SystemExit(3)
            if args.out:
                result["sha256"] = investigation.pack(outcome, spec, args.out, runner)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
