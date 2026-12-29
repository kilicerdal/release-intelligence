"""Run the launch checks and CI setup with per-stage budgets and bounded receipts."""

import argparse
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from scripts.browser_profile import firefox_environment
from scripts.verification_contract import encoded

SCHEMA = "ri-stages-1"
PY = ".venv/bin/python"
BROWSERS = ("chromium", "firefox", "webkit")
PLAYWRIGHT = "node_modules/.bin/playwright"


@dataclass(frozen=True)
class Stage:
    name: str
    command: tuple[str, ...]
    seconds: int = 180
    download: bool = False


PYTHON = (
    Stage("environment", ("python", "-m", "venv", ".venv"), 45),
    Stage(
        "python-packages",
        (PY, "-m", "pip", "install", "-r", "requirements.txt"),
        120,
        True,
    ),
)
PLANS = {
    "recovery-install": PYTHON,
    "install": (
        Stage("maven", ("mvn", "--version"), 30),
        Stage(
            "redis",
            (
                "sh",
                "-ec",
                "if ! command -v redis-server >/dev/null; then sudo -n apt-get update && sudo -n apt-get install -y redis-server; fi",
            ),
            150,
            True,
        ),
        *PYTHON,
        Stage("bridge-environment", ("python", "-m", "venv", ".local/bridge"), 45),
        Stage(
            "bridge-packages",
            (
                ".local/bridge/bin/python",
                "-m",
                "pip",
                "install",
                "-r",
                "requirements-mcp.txt",
            ),
            120,
            True,
        ),
        Stage("node-packages", ("npm", "ci", "--no-fund"), 180, True),
        Stage("browser-libraries", (PLAYWRIGHT, "install-deps", *BROWSERS), 240, True),
        Stage(
            "browser-binaries",
            (PLAYWRIGHT, "install", *BROWSERS, "--only-shell"),
            180,
            True,
        ),
    ),
    "launch": (
        Stage("portable-source", ("node", "scripts/studio.cjs", "--check")),
        Stage("portfolio", (PY, "-m", "scripts.portfolio")),
        Stage("portfolio-pdf", (PY, "-I", "-S", "scripts/portfolio_pdf.py")),
        Stage("release-comparison", (PY, "-m", "scripts.check_release_comparison")),
        Stage("published-records", (PY, "-I", "-S", "scripts/published.py")),
        Stage("webkit-replay", (PY, "-m", "scripts.replay_webkit")),
        Stage("historical-policy", (PY, "-I", "scripts/pr_assessment.py", "replay")),
        Stage("release-controls", (PY, "-I", "scripts/verification15_checks.py")),
        Stage("infrastructure-controls", (PY, "-m", "scripts.check_release_infra")),
        Stage("study", (PY, "-m", "scripts.check_study153")),
        Stage("launch-controls", (PY, "-m", "scripts.check_launch")),
        Stage("compose-controls", (PY, "-m", "scripts.check_compose")),
        Stage("repeatability", (PY, "-m", "scripts.repeatability_checks")),
        Stage(
            "browser-controls",
            (
                "node",
                "--test",
                "scripts/pages_smoke.test.cjs",
                "scripts/components.test.cjs",
                "scripts/claims.test.cjs",
            ),
        ),
        Stage("focus-replay", ("node", "scripts/focus_replay.cjs")),
        Stage("performance", ("node", "scripts/performance.cjs")),
        Stage("study-browsers", (PY, "-m", "scripts.check_study153", "--browsers")),
        Stage("highlights", ("node", "scripts/highlights.cjs")),
        Stage("publication", ("node", "scripts/publication.cjs")),
    ),
}
BUDGET = {"recovery-install": 240, "install": 900, "launch": 900}
# Retry only transport failures in disposable setup. Never retry a test or a
# validation error. Bound both the number of attempts and total wall time.
TRANSIENT = re.compile(
    rb"ETIMEDOUT|ECONNRESET|EAI_AGAIN|timed out|connection reset|temporary failure resolving|"
    rb"temporary failure in name resolution|(?:HTTP(?:/\S+)?|status code|server returned code)\s*:?\s*(?:429|502|503|504)\b",
    re.IGNORECASE,
)


def subject(env):
    if "RI_ARCHIVE_SHA256" in env:
        archive = env["RI_ARCHIVE_SHA256"]
        if not re.fullmatch("[a-f0-9]{64}", archive):
            raise ValueError("Invalid archive identity")
        return {"archive_sha256": archive}
    if env.get("GITHUB_ACTIONS") == "true":
        commit = env["EVIDENCE_HEAD"]
        run, attempt = env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"]
        if not re.fullmatch("[a-f0-9]{40}", commit) or not all(
            re.fullmatch("[1-9][0-9]{0,19}", value) for value in (run, attempt)
        ):
            raise ValueError("Invalid workflow identity")
        return {"commit": commit, "run_id": run, "attempt": attempt}
    return {"scope": "local"}


def run_stage(stage, limit, env):
    """Stop the process group on timeout. Keep command output off hosted summaries."""
    with tempfile.TemporaryFile() as log:
        try:
            proc = subprocess.Popen(
                stage.command,
                cwd=ROOT,
                env=env,
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=log
                if stage.download or env.get("GITHUB_ACTIONS") == "true"
                else None,
                stderr=subprocess.STDOUT,
            )
        except OSError:
            return 127, "unavailable"
        try:
            code = proc.wait(timeout=limit)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            stop_group(proc)
            if isinstance(exc, KeyboardInterrupt):
                return 130, "interrupted"
            return 124, "timeout"
        if not code:
            return 0, "passed"
        if stage.download:
            log.seek(max(0, log.tell() - 32768))
            if TRANSIENT.search(log.read(32768)):
                return code, "network"
        return code, "failed"


def stop_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    # A child can outlive its immediate parent. Signal only this private group.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait(timeout=5)


def execute(kind, env):
    identity = subject(env)
    if "commit" in identity:
        actual = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, timeout=10
        )
        if actual.decode().strip() != identity["commit"]:
            raise ValueError("Unexpected Git checkout")
    steps = []
    deadline = time.monotonic() + BUDGET[kind]
    for stage in PLANS[kind]:
        for attempt in (1, 2):
            print(f"→ {kind} · {stage.name} · attempt {attempt}", flush=True)
            start = time.monotonic()
            budget = min(stage.seconds, deadline - start)
            code, status = (
                run_stage(stage, budget, env) if budget > 0 else (124, "timeout")
            )
            elapsed = round(1000 * (time.monotonic() - start))
            steps.append(
                {
                    "stage": stage.name,
                    "attempt": attempt,
                    "exit": code,
                    "status": status,
                    "elapsed_ms": elapsed,
                }
            )
            if not code:
                break
            if (
                attempt == 1
                and stage.download
                and status in ("network", "timeout")
                and deadline - time.monotonic() > 5
            ):
                print(f"Retrying {stage.name} after {status}.", flush=True)
                time.sleep(5)
                continue
            break
        if code:
            break
    return {
        "schema": SCHEMA,
        "kind": kind,
        "subject": identity,
        "steps": steps,
        "passed": code == 0,
    }


def validate(record, kind, identity):
    """Do not project untrusted file contents onto a retained or public report."""

    def require(ok):
        if not ok:
            raise ValueError("Invalid release stage receipt")

    require(
        isinstance(record, dict)
        and set(record) == {"schema", "kind", "subject", "passed", "steps"}
    )
    require(
        record["schema"] == SCHEMA
        and record["kind"] == kind
        and record["subject"] == identity
    )
    stages = PLANS[kind]
    rows = record["steps"]
    require(isinstance(rows, list) and 0 < len(rows) <= 2 * len(stages))
    index, attempt = 0, 1
    for i, row in enumerate(rows):
        require(
            isinstance(row, dict)
            and set(row) == {"stage", "attempt", "exit", "elapsed_ms", "status"}
        )
        require(index < len(stages) and row["stage"] == stages[index].name)
        require(type(row["attempt"]) is int and row["attempt"] == attempt)
        require(type(row["elapsed_ms"]) is int and 0 <= row["elapsed_ms"] <= 3600000)
        code, status = row["exit"], row["status"]
        require(type(code) is int and -255 <= code <= 255)
        require(
            status
            in ("passed", "failed", "network", "timeout", "interrupted", "unavailable")
        )
        require((status == "passed") == (code == 0))
        require(status != "network" or stages[index].download)
        if not code:
            index += 1
            attempt = 1
        elif i + 1 < len(rows):
            require(
                stages[index].download
                and attempt == 1
                and status in ("timeout", "network")
            )
            attempt = 2
    require(record["passed"] is (index == len(stages)))
    require(record["passed"] or rows[-1]["exit"] != 0)
    return record


def path(root, kind):
    local = root / ".local"
    if local.is_symlink():
        raise ValueError("Unexpected local folder")
    return local / (kind + "-stages.json")


def save(root, record):
    dest = path(root, record["kind"])
    dest.parent.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
        out.write(encoded(record))
    Path(out.name).replace(dest)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=PLANS)
    kind = cli.parse_args().kind
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        if kind == "launch":
            env.update(firefox_environment(Path(tmp).resolve()))
        record = execute(kind, env)
    validate(record, kind, subject(env))
    save(ROOT, record)
    if "commit" in record["subject"]:
        with Path(env["GITHUB_STEP_SUMMARY"]).open("a") as out:
            identity = record["subject"]
            print(
                f"## {kind.capitalize()} · {identity['commit']}\n\nRun {identity['run_id']} · attempt {identity['attempt']}\n",
                file=out,
            )
            for row in record["steps"]:
                print(
                    f"- {row['stage']} · attempt {row['attempt']} · {row['status']} · {row['elapsed_ms']} ms",
                    file=out,
                )
    if not record["passed"]:
        row = record["steps"][-1]
        raise SystemExit(
            f"{kind} failed at {row['stage']} ({row['status']}, exit {row['exit']})."
        )


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
