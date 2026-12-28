import argparse
import json
from pathlib import Path

from . import RECORD, report
from .build import begin, collect, run_build


def main():
    parser = argparse.ArgumentParser(description="Run the local interoperability study")
    actions = parser.add_subparsers(required=True, dest="command")
    for action in ("verify", "record"):
        actions.add_parser(action).add_argument("--gradle", action="store_true")
    actions.add_parser("begin", help="Start a local Java evidence run").add_argument(
        "dest", type=Path
    )
    stage = actions.add_parser("collect", help="Build hook for the bundled Java suite")
    stage.add_argument("source", type=Path)
    stage.add_argument("dest", type=Path)
    args = parser.parse_args()
    if args.command == "begin":
        begin(args.dest)
        return
    if args.command == "collect":
        collect(args.source, args.dest, fresh=True)
        return
    from .study import exercise

    packet = run_build("maven")
    if args.gradle and run_build("gradle") != packet:
        raise SystemExit("The Maven and Gradle packets disagree")
    result = exercise(packet)
    if args.command == "record":
        RECORD.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if report() != result:
        raise SystemExit("Replay disagrees with the recorded evidence")
    print("Interop · six challenges reproduced · both controls checked")


if __name__ == "__main__":
    main()
