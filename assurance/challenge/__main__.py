"""Replay the saved challenge offline, inspect a receipt or collect a separate local panel."""

import argparse
import json
from pathlib import Path

from assurance.research.collect import write

from . import DATA, archive, protocol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "inspect", "collect"))
    parser.add_argument("--id", help="An ID from the selected report")
    parser.add_argument(
        "--output", type=Path, help="Use a separate local study directory"
    )
    parser.add_argument("--port", type=int, default=11510)
    args = parser.parse_args()
    folder = args.output or DATA
    if args.action == "collect":
        if args.output is None or folder.exists() or folder.is_symlink():
            parser.error("Supply a new --output directory for 48 one-shot local calls")
        protocol.run(folder, args.port)
        write(folder / "report.json", archive.inspect_trial(folder))
    data = archive.verify(folder)
    if args.action == "inspect":
        match = next((item for item in data["rows"] if item["id"] == args.id), None)
        if not match:
            parser.error("Select a model receipt with --id")
        print(json.dumps(match, indent=2, ensure_ascii=False))
        return
    before, after = data["before"], data["after"]
    print(
        f"{data['n']} local replies · {data['exact']} exact · {data['triple']} shared errors · "
        f"{before['unsafe']} → {after['unsafe']} unsafe approvals · "
        f"{after['unnecessary']} unnecessary escalations · 16 separate copied-amount controls"
    )
    if after["validApprovals"] == 0:
        raise SystemExit("Inconclusive. No supported approvals survived.")


if __name__ == "__main__":
    main()
