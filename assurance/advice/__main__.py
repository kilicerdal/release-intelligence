"""Replay paired decisions or run the supervised local study."""

import argparse
import json
from pathlib import Path

from assurance.research.archive import read
from assurance.research.collect import write

from . import review
from .protocol import ROOT, run
from .results import consensus, manual, packet, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("verify").add_argument("folder", type=Path, nargs="?", default=ROOT)
    runner = sub.add_parser("run")
    runner.add_argument("folder", type=Path)
    runner.add_argument("--port", type=int, default=11434)
    sub.add_parser("packet").add_argument("path", type=Path)
    sub.add_parser("manual").add_argument("path", type=Path)
    sub.add_parser("review").add_argument("slot", type=int)
    handoff = sub.add_parser("handoff")
    handoff.add_argument("slot", type=int)
    handoff.add_argument("path", type=Path)
    export = sub.add_parser("export")
    export.add_argument("case", choices=review.HANDOFFS)
    export.add_argument("path", type=Path)
    sub.add_parser("analyze")
    sub.add_parser("consensus")
    args = parser.parse_args()
    if args.action == "packet":
        return write(args.path, packet())
    if args.action == "manual":
        result = manual(read(args.path))
    elif args.action == "review":
        return review.conduct(args.slot)
    elif args.action == "export":
        return write(args.path, review.export(args.case))
    elif args.action == "handoff":
        return review.conduct(args.slot, read(args.path))
    elif args.action == "consensus":
        result = consensus()
    elif args.action == "analyze":
        result = review.results()
    else:
        if args.action == "run":
            run(args.folder, args.port)
        result = verify(args.folder)
        for model in result["panels"]:
            del model["decisions"]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
