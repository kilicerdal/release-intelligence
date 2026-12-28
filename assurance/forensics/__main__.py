"""Run the paired controls, or export a standalone reproduction package."""

import argparse
import json
from pathlib import Path

from . import bundle, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle", type=Path, metavar="ZIP", help="Create a new replay ZIP"
    )
    args = parser.parse_args()
    if args.bundle is not None:
        if args.bundle.suffix.lower() != ".zip":
            parser.error("Use a .zip filename")
        payload = bundle()
        try:
            with args.bundle.open("xb") as handle:
                handle.write(payload)
        except OSError as error:
            parser.error(f"Cannot create archive. {error}")
        print(f"Wrote {len(payload)} bytes to {args.bundle}")
    else:
        result = report()
        print(json.dumps(result, indent=2, allow_nan=False))
        if any(
            not (item["detected"] and item["repaired"])
            for group in result.values()
            for item in group
        ):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
