"""Verify published decisions offline or collect a separate local replication."""

import argparse
import json
from pathlib import Path

from .archive import ROOT, verify
from .collection import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("verify").add_argument(
        "folder", type=Path, nargs="?", default=ROOT
    )
    collect = commands.add_parser("run")
    collect.add_argument("folder", type=Path)
    collect.add_argument("--port", type=int, default=11434)
    args = parser.parse_args()
    if args.mode == "run":
        run(args.folder, args.port)
    report = verify(args.folder)
    for panel in report["panels"]:
        del panel["actions"], panel["exact"]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
