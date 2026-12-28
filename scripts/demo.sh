#!/bin/sh
# Run after the web and API servers are ready. Keep the diagnostic separate from candidate CI.
set -eu
mkdir -p .local
.venv/bin/python -m assurance.runner parcel
.venv/bin/python collect.py
.venv/bin/python - <<'PY'
import json
import subprocess
import sys
from pathlib import Path

from artifacts import BROWSER_FILES,REQUIRED,unpack,validate
from intelligence import evaluate

probe=Path(".local/probe.zip")
previous=probe.stat().st_mtime_ns if probe.exists() else 0
result=subprocess.run([sys.executable,"collect.py","--probe"],check=False)
if result.returncode!=1 or not probe.is_file() or probe.stat().st_mtime_ns<=previous:
    sys.exit("Expected a newly collected failing diagnostic")
data=validate(unpack(probe.read_bytes(),REQUIRED|BROWSER_FILES))
report=evaluate(data,data["revision"])
if (not data.get("probe") or not report["valid"] or [f["test"] for f in report["failures"]]!=["test_timeout_retry"]
        or "expected 97500 cents, observed 95000 cents" not in report["failures"][0]["signal"]):
    sys.exit("Unexpected diagnostic outcome. Inspect the stored evidence.")
print("Seeded defect reproduced separately. No candidate tests failed.")
PY

.venv/bin/python -m assurance.replay
