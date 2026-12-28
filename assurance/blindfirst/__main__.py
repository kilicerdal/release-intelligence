"""Run one panel locally or replay both panels offline."""

import argparse
from pathlib import Path

from assurance.research.collect import write

from . import DATA, archive, protocol, replication


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "collect", "collect-template"))
    parser.add_argument("--output", type=Path, help="Use a separate trial directory")
    parser.add_argument("--port", type=int, default=11510)
    args = parser.parse_args()
    if args.action != "verify":
        if not args.output or args.output.exists() or args.output.is_symlink():
            parser.error("Use a new --output directory for 48 local calls")
        recipe = protocol if args.action == "collect" else replication
        recipe.run(args.output, args.port)
        write(args.output / "report.json", archive.inspect_trial(args.output))
    panels = [args.output] if args.output else [DATA, replication.FOLDER]
    for index, folder in enumerate(panels):
        data = archive.verify(folder)
        old, fresh = data["previous"], data["fresh"]
        if index == 0:
            print(
                f"Earlier panel · {len(old['differences'])}/{old['n']} approvals differ between rules and hybrid"
            )
        print(
            f"{folder.name} · {fresh['invalidBlind']} invalid calculations · "
            f"{fresh['exact']}/{fresh['n']} exact amounts · "
            f"{fresh['explained']} explained · {fresh['diagnosed']} diagnoses · "
            f"{fresh['useful']} tests detect the fault · "
            f"{fresh['newDetection']} gains over the nearest edit"
        )


if __name__ == "__main__":
    main()
