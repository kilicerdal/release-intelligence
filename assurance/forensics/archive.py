"""Produce a self-contained ZIP with only fixed lab inputs and code."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

from .reproduction import Scenario

ROOT = Path(__file__).resolve().parent
INSTRUCTIONS = """Release Intelligence | Refund and test-order reproduction

This archive contains synthetic data and Python source. Inspect the source and
run only an archive from a trusted project checkout. Extract to a fresh folder.
Use a terminal in that folder and Python 3.11 or later.

    python3 -I replay.py

The replay checks SHA256SUMS, the seeded execution order, settings, traces,
individual assertions and control results. Exit 0 means all recorded failures
and repairs reproduced. There are no external packages or service connections.
SHA256SUMS detects drift. It cannot establish who produced an archive.
The notes and evidence include deliberately defective synthetic transactions.

Start with evidence.json > payments > refund-race. The two successful responses
cannot be explained by any legal serial order. Compare the protected trace and
the successful exact split. Then inspect reproduction > minimize to see the
two tests responsible for a failure in the seeded one-hundred-test sequence.
"""


def encoded(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def pack(evidence: dict) -> bytes:
    files = {
        "README.txt": INSTRUCTIONS.encode(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        "inputs.json": encoded(Scenario().inputs()),
        "evidence.json": encoded(evidence),
        "replay.py": (ROOT / "replay.py").read_bytes(),
    }
    for module in (
        "__init__",
        "common",
        "quality",
        "payments",
        "reproduction",
        "archive",
    ):
        files[f"forensics/{module}.py"] = (ROOT / f"{module}.py").read_bytes()
    files["forensics/LICENSE"] = files["LICENSE"]
    files["forensics/replay.py"] = files["replay.py"]
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(content).hexdigest()}  {name}\n"
        for name, content in sorted(files.items())
    ).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)
    return output.getvalue()
