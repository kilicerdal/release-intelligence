"""Run one bundled suite and publish its own outcome, including collection errors."""

import argparse
import json
import os
import signal
import subprocess
import sys
from datetime import UTC, datetime
from uuid import uuid4
from xml.etree.ElementTree import ParseError

from analysis_engine import ROOT, digest
from artifacts import store_run
from assurance import junit
from assurance.replay import encoded, rules
from onboarding import Project, requirements
from onboarding import prepare as parcel


class StaleReport(ValueError):
    """The attempt did not produce the supplied evidence within its run window."""


def collect(suite, path, started, status):
    """Never consult a shared report directory when interpreting a fresh attempt."""
    config = ROOT / "examples" / suite / "project.json"
    if suite == "java":
        report = path / "surefire-reports/TEST-ri.SettlementTest.xml"
        data, files, project = junit.prepare(config, report, path / "assertions.json")
    else:
        report = path / "parcel.xml"
        data, files, project = parcel(config, report)
        if {t["name"] for t in data["tests"]} != {
            name for rule in data["requirements"] for name in rule[7]
        }:
            raise ValueError("Incomplete test inventory")
    if not started <= datetime.fromisoformat(data["ended"]) <= datetime.now(UTC):
        raise StaleReport
    failures = any(t["status"] == "failure" for t in data["tests"])
    if status and (status != 1 or not failures):
        data.setdefault("issues", []).append(
            "Suite exited unsuccessfully outside the mapped assertions."
        )
        data["complete"] = False
    return data, files, project


def incomplete(suite, issue):
    config = ROOT / "examples" / suite / "project.json"
    settings = json.loads(config.read_bytes())
    if suite == "java":
        scope = [rule for rule in rules([]) if rule[0] in settings["requirements"]]
    else:
        scope = requirements(Project.model_validate(settings))
    return (
        {
            "custom": settings,
            "collector": "surefire-1" if suite == "java" else "pytest",
            "assurance": suite == "java",
            "ended": datetime.now(UTC).isoformat(),
            "revision": digest(),
            "file": settings.get("component", "bank/settlement.py"),
            "diff": [],
            "tests": [],
            "requirements": scope,
            "complete": False,
            "issues": [issue],
        },
        {"requirements.json": config.read_bytes()},
        settings["project"],
    )


def execute(suite, path):
    if suite == "java":
        return subprocess.run(
            [
                "mvn",
                "-B",
                "-ntp",
                "-f",
                "examples/java/pom.xml",
                f"-Dmaven.repo.local={ROOT / '.local/tools/m2'}",
                f"-Dri.build={path}",
                "test",
            ],
            env={
                **os.environ,
                "RI_SUITE_REVISION": junit.current_suite(),
                "RI_ASSERTIONS": str(path / "assertions.json"),
            },
            check=False,
        ).returncode
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "examples/parcel",
            "-q",
            "-o",
            "junit_family=xunit1",
            f"--junitxml={path / 'parcel.xml'}",
        ],
        check=False,
    ).returncode


def run(suite):
    key = uuid4().hex
    path = ROOT / ".local/runs" / key
    path.mkdir(parents=True, mode=0o700)
    print(f"{suite} · reports in {path.relative_to(ROOT)}", flush=True)
    started = datetime.now(UTC)
    try:
        status = execute(suite, path)
    except KeyboardInterrupt:
        status = 130
    except OSError:
        status = 127
    if status < 0:
        status = 128 - status
    try:
        if status >= 128:
            raise InterruptedError
        data, files, project = collect(suite, path, started, status)
    except InterruptedError:
        data, files, project = incomplete(suite, "Suite interrupted before completion.")
    except FileNotFoundError:
        data, files, project = incomplete(suite, "A fresh report was not produced.")
    except StaleReport:
        data, files, project = incomplete(
            suite, "Report timestamp predates this run or lies in the future."
        )
    except (ValueError, OSError, KeyError, ParseError):
        data, files, project = incomplete(suite, "Incomplete or inconsistent evidence.")
    files["run.json"] = encoded(
        {
            "attempt": key,
            "suite": suite,
            "started": started.isoformat(),
            "exit": status,
        }
    )
    number, _ = store_run(data, files, project, key)
    if suite == "parcel" and "api.xml" in files:
        # The integration fixtures reuse only this sanitized copy.
        (ROOT / ".local/parcel.xml").write_bytes(files["api.xml"])
    print(f"Stored {project} run {number} · {len(data['tests'])} mapped results")
    for issue in data.get("issues", []):
        print(issue, file=sys.stderr)
    return status or int(
        not data["complete"]
        or any(test["status"] != "passed" for test in data["tests"])
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", choices=("java", "parcel"))
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(run(cli.parse_args().suite))
