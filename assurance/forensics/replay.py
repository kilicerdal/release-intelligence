"""Run inside an extracted, trusted reproduction archive with Python 3.11+."""

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    names = [
        "README.txt",
        "LICENSE",
        "inputs.json",
        "evidence.json",
        "replay.py",
        "forensics/LICENSE",
        "forensics/replay.py",
    ]
    for module in (
        "__init__",
        "common",
        "quality",
        "payments",
        "reproduction",
        "archive",
    ):
        names.append(f"forensics/{module}.py")
    # The manifest is data. Never accept file names from it as paths to open.
    expected = "".join(
        f"{hashlib.sha256((ROOT / name).read_bytes()).hexdigest()}  {name}\n"
        for name in sorted(names)
    )
    if expected.encode() != (ROOT / "SHA256SUMS").read_bytes():
        raise SystemExit(
            "Checksum mismatch. Extract a fresh copy of the original archive."
        )

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    from forensics import Scenario, report
    from forensics.archive import encoded

    if encoded(Scenario().inputs()) != (ROOT / "inputs.json").read_bytes():
        raise SystemExit("Recorded inputs do not describe this experiment.")
    observed = report()
    if encoded(observed) != (ROOT / "evidence.json").read_bytes():
        raise SystemExit("Observed results differ from the supplied evidence.")
    checks = [row for group in observed.values() for row in group]
    if len(checks) != 18 or not all(r["detected"] and r["repaired"] for r in checks):
        raise SystemExit("One or more controls failed.")
    print(
        "18 paired controls reproduced. Both concurrent refund orders and all ten leak replays matched."
    )


if __name__ == "__main__":
    main()
