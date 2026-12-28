"""Offline verification, single-case inspection and optional new local trials."""

import argparse
import json
from pathlib import Path

from assurance.research.collect import write

from . import archive, protocol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("verify", "inspect", "collect"))
    parser.add_argument("--output", type=Path, help="Separate local study directory")
    parser.add_argument("--id", help="Receipt ID for inspect")
    parser.add_argument("--port", type=int, default=11510)
    options = parser.parse_args()
    folder = options.output or protocol.DATA
    if options.mode == "collect":
        if options.output is None or folder.exists():
            parser.error("Choose a new --output folder for the 108 local calls")
        protocol.run(folder, options.port)
        write(folder / "report.json", archive.inspect_trial(folder))
    data = archive.verify(folder)
    if options.mode == "inspect":
        rows = [
            {"panel": k, **row}
            for k in ("historical", "fresh")
            for row in data[k]["rows"]
            if row["id"] == options.id
        ]
        if not rows:
            parser.error("Specify --id with a receipt in this study")
        print(json.dumps(rows, indent=2))
        return
    for label in ("historical", "fresh"):
        block = data[label]
        print(
            f"{label} · {block['n']} replies · {block['unsafe']} unsafe approvals · {block['baselineEscapes']} prior escapes · {block['escaped']} remaining · {block['addedHolds']} additional valid approvals diverted"
        )
    if not data["hasPositiveControl"]:
        raise SystemExit(
            "Inconclusive. No supported PASS survived as a positive control."
        )
    if not data["criteriaMet"]:
        raise SystemExit(
            "Scores reproduced. The registered advisory criteria were not met."
        )


if __name__ == "__main__":
    main()
