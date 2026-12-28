#!/bin/sh
# Extra release gates stay separate from the historical unit-test inventory.
set -eu
cd "$(dirname "$0")/.."
node scripts/studio.cjs --check
.venv/bin/python -m scripts.portfolio
.venv/bin/python -m scripts.replay_webkit
.venv/bin/python -I scripts/pr_assessment.py replay
.venv/bin/python -I scripts/verification15_checks.py
.venv/bin/python -m scripts.check_study153
.venv/bin/python -m scripts.check_launch
.venv/bin/python -m scripts.check_compose
node --test scripts/pages_smoke.test.cjs scripts/components.test.cjs scripts/claims.test.cjs
node scripts/focus_replay.cjs
node scripts/performance.cjs
.venv/bin/python -m scripts.check_study153 --browsers
.venv/bin/python - <<'PY'
from pathlib import Path
import os, subprocess, tempfile
from scripts.browser_profile import firefox_environment

with tempfile.TemporaryDirectory() as folder:
    env = os.environ | firefox_environment(Path(folder).resolve())
    subprocess.run(["node", "scripts/highlights.cjs"], check=True, env=env)
PY
