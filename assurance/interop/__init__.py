"""Replayable cross-language checks with a separate, inexpensive report reader."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INTEGRATIONS = ROOT / "integrations"
RECORD = HERE / "observation.json"


def report():
    """Read the last checked-in execution. Do not start a JVM on a page request."""
    return json.loads(RECORD.read_bytes())
