"""Audit a matched local study. Only the run command requests inference."""

import argparse
from pathlib import Path
from subprocess import SubprocessError

import httpx

from .archive import ROOT, audit, read, register, registration, verify
from .collect import collect, encode, write
from .manual import packet, score
from .plans import replay, sweep


def main():
    parser = argparse.ArgumentParser(
        prog="python -m assurance.research", description=__doc__
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser(
        "verify", help="Replay the frozen study and execute the fault matrix"
    )
    check.add_argument("folder", type=Path, nargs="?", default=ROOT)
    fresh = commands.add_parser(
        "run", help="Register and run a separate local replication"
    )
    fresh.add_argument("folder", type=Path)
    fresh.add_argument("--port", type=int, default=11434)
    for name, description in {
        "packet": "Create a manual baseline template without the answer key",
        "manual": "Score a completed manual template separately",
        "plan": "Recompute and execute an exported browser regression plan",
    }.items():
        commands.add_parser(name, help=description).add_argument("file", type=Path)
    commands.add_parser(
        "sweep", help="Validate every quarantine subset in both assertion modes"
    )
    args = parser.parse_args()
    try:
        execute(args)
    except (
        OSError,
        ValueError,
        RecursionError,
        SubprocessError,
        httpx.HTTPError,
    ) as error:
        parser.error(str(error))


def execute(args):
    if args.command == "sweep":
        print(
            f"{sweep(verify()):,} plans matched the browser and reproduced their detections"
        )
        return
    if args.command == "packet":
        args.file.parent.mkdir(parents=True, exist_ok=True)
        write(args.file, packet(registration(ROOT)))
        return
    if args.command in {"manual", "plan"}:
        if not args.file.is_file() or args.file.stat().st_size > 256 * 1024:
            raise ValueError("Expected a JSON file up to 256 KiB")
        source = read(args.file)
        result = (
            replay(source, verify())
            if args.command == "plan"
            else score(registration(ROOT), source)
        )
        print(encode(result).decode())
        return
    if args.command == "run":
        if not 1024 <= args.port <= 65535:
            raise ValueError("Use a local unprivileged port")
        register(args.folder)
        collect(args.folder, registration(args.folder), args.port)
        write(args.folder / "report.json", audit(args.folder))
    report = verify(args.folder)
    for run in report["local"]:
        baseline = run["metrics"]["arms"]["baseline"]
        search = run["metrics"]["search"]
        print(
            f"{run['model']} · {run['calls']} generations · {baseline['exact']} exact baseline · {search['optimal']} optimal investigations"
        )
    suite = report["suite"]
    print(
        f"{len(suite['tests'])} executable probes × {len(suite['faults'])} faults · {len(suite['baseline']['selected'])} selected · offline replay verified"
    )


if __name__ == "__main__":
    main()
