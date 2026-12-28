import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from analysis_engine import digest, evidence
from artifacts import TASKS, pack, persist, sources


def collect(probe=False):
    data = evidence()
    port = int(os.getenv("RI_API_PORT", "8114"))
    if (
        httpx.get(f"http://127.0.0.1:{port}/revision", trust_env=False).json()
        != data["revision"]
    ):
        sys.exit("Restart the API to pick up current files.")
    files = sources(data)
    metadata = {
        "version": 2,
        "probe": probe,
        "revision": data["revision"],
        "started": datetime.now(UTC).isoformat(),
        "head": os.environ.get("EVIDENCE_HEAD", ""),
        "tested": os.environ.get("EVIDENCE_TESTED", ""),
        "attempt": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
        "run": os.environ.get("GITHUB_RUN_ID", ""),
        "exit": {},
    }
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        capture = root / "capture"
        capture.mkdir()
        api = root / "api.xml"
        out = root / "browser"
        for group, command in [
            (
                "API",
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "tests/test_bank.py",
                    *(["tests/probe_timeout.py"] if probe else []),
                    "-v",
                    f"--junitxml={api}",
                ],
            ),
            (
                "Browser",
                [
                    "node_modules/.bin/playwright",
                    "test",
                    "bank.spec.ts",
                    "--reporter=line,junit",
                    "--trace=on",
                    f"--output={out}",
                ],
            ),
        ]:
            result = subprocess.run(
                command,
                check=False,
                capture_output=True,
                timeout=180,
                env={
                    **os.environ,
                    "PLAYWRIGHT_JUNIT_OUTPUT_FILE": str(root / "browser.xml"),
                    "NO_COLOR": "1",
                    "RI_CAPTURE": str(capture),
                },
            )
            metadata["exit"][group] = result.returncode
            log = result.stdout + b"\n" + result.stderr
            files[group.lower() + ".log"] = log
            report = root / (group.lower() + ".xml")
            if not report.exists():
                sys.exit(log.decode(errors="replace"))
            files[report.name] = report.read_bytes()
        files["api-requests.json"] = json.dumps(
            {p.stem: json.loads(p.read_text()) for p in sorted(capture.glob("*.json"))},
            indent=2,
        ).encode()
        for title, slug in TASKS.items():
            for folder in out.glob("*-" + title.replace(" ", "-")):
                for path in folder.iterdir():
                    if path.name == "trace.zip" or path.suffix == ".png":
                        files[slug + path.suffix] = path.read_bytes()
    metadata["ended"] = datetime.now(UTC).isoformat()
    files["run.json"] = json.dumps(metadata, indent=2).encode()
    if digest() != data["revision"]:
        sys.exit("Inputs changed during collection")
    run, record = persist(files)
    Path(".local").mkdir(exist_ok=True)
    Path(".local/probe.zip" if probe else ".local/evidence.zip").write_bytes(
        pack(files)
    )
    print("Analysis", run)
    for test in record["tests"]:
        print(test["group"], test["name"], test["status"])
    for problem in record["issues"]:
        print(problem)
    return int(not record["complete"] or any(metadata["exit"].values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    sys.exit(collect(parser.parse_args().probe))
