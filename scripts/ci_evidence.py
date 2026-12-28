"""Check the retained Northstar candidate before the CI artifact upload."""

import argparse
import json
import os
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from analysis_engine import ROOT, SOURCE
from artifacts import (
    BROWSER_FILES,
    LIMIT,
    REQUIRED,
    SUITES,
    TASKS,
    pack,
    sha,
    unpack,
    validate,
)

from . import check_executions, scorecard
from . import verification_contract as contract
from .archive_privacy import LOG_NOTICE, TRACE_NOTICE, scan_archive


class EvidenceError(ValueError):
    """Fixed messages suitable for a public workflow log."""


def read_regular(path, limit):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise EvidenceError("Missing, empty, linked or oversized candidate input.")
    with path.open("rb") as stream:
        body = stream.read(limit + 1)
    if not 0 < len(body) <= limit:
        raise EvidenceError("Unexpected candidate input length.")
    return body


def run_folder(local):
    # Each hosted job runs verification once in a fresh checkout. Reject mixed
    # results instead of selecting a directory by modification time.
    results = local / "verification"
    if local.is_symlink() or results.is_symlink() or not results.is_dir():
        raise EvidenceError("Expected a local verification directory.")
    runs = list(results.iterdir())
    if len(runs) != 1 or runs[0].is_symlink() or not runs[0].is_dir():
        raise EvidenceError("Expected exactly one verification run.")
    return runs[0]


def sole_run(local, mode):
    run = run_folder(local)
    try:
        summary = contract.inspect_results(run, mode)
    except (
        OSError,
        ET.ParseError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
    ) as exc:
        raise EvidenceError(
            "Expected a complete passing CI verification and matching reports."
        ) from exc
    return run, summary


def verify_run(local, env):
    run, summary = sole_run(local, "ci")
    checks = summary["checks"]

    blob = read_regular(run / "evidence.zip", LIMIT)
    if sha(blob) != checks["seed"]["evidence_sha256"]:
        raise EvidenceError("Retained archive differs from the original collection.")
    files = unpack(blob, REQUIRED | BROWSER_FILES)
    info = contract.decode_json(files["run.json"])
    head = env["EVIDENCE_HEAD"]
    attempt = env["GITHUB_RUN_ATTEMPT"]
    workflow = env["GITHUB_RUN_ID"]
    if (
        not re.fullmatch("[a-f0-9]{40}", head)
        or not re.fullmatch("[1-9][0-9]*", workflow)
        or not re.fullmatch("[1-9][0-9]*", attempt)
        or env["EVIDENCE_TESTED"] != head
        or info["head"] != head
        or info["tested"] != head
        or info["run"] != workflow
        or info["attempt"] != attempt
        or info["revision"] != checks["production-smoke"]["revision"]
        or info["probe"] is not False
    ):
        raise EvidenceError("Candidate does not match this checkout, run or attempt.")

    earliest = datetime.fromtimestamp(int(env["EVIDENCE_AFTER"]), UTC)
    started = datetime.fromisoformat(info["started"])
    ended = datetime.fromisoformat(info["ended"])
    if not earliest <= started <= ended <= datetime.now(UTC):
        raise EvidenceError("Collection falls outside this verification window.")

    # Use the same parser as the importer. Complete evidence can still expose
    # a coverage gap, so a release-policy verdict is deliberately out of scope.
    data = validate(files)
    if not data["complete"] or any(t["status"] != "passed" for t in data["tests"]):
        raise EvidenceError("Candidate evidence has missing or unsuccessful checks.")
    return blob, summary


def verified_bytes(local, env):
    return verify_run(local, env)[0]


def approved_comparison(checkout, base, head):
    """Read only the local event commits, never moving refs or a remote response."""
    if (
        not re.fullmatch("[a-f0-9]{40}", base)
        or base == head
        or not (checkout / ".git").is_dir()
        or (checkout / ".git").is_symlink()
    ):
        return False

    def git(*args, body=b""):
        return subprocess.run(
            ["git", "--no-optional-locks", *args],
            cwd=checkout,
            input=body,
            capture_output=True,
            check=True,
            timeout=10,
            env={
                "PATH": os.environ.get("PATH", os.defpath),
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_NO_LAZY_FETCH": "1",
                "GIT_ALLOW_PROTOCOL": "",
                "GIT_TERMINAL_PROMPT": "0",
            },
        ).stdout

    if git("rev-parse", "--verify", "HEAD").strip() != head.encode():
        return False
    git("merge-base", "--is-ancestor", base, head)
    options = (
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--ignore-submodules=none",
        "--no-renames",
    )
    # A one-file count alone is insufficient. Rule out every other path first.
    git(*options, "--quiet", base, head, "--", ".", ":(exclude,top,literal)" + SOURCE)
    before, after = (
        git("hash-object", "--stdin", body=read_regular(ROOT / path, 256_000)).strip()
        for path in ("demo/settlement.before", SOURCE)
    )
    current = git(*options, "--raw", "--no-abbrev", "-z", base, head, "--", SOURCE)
    return current == (
        b":100644 100644 " + before + b" " + after + b" M\0" + SOURCE.encode() + b"\0"
    )


def demo_enabled(env, checkout=None):
    """Only a repository opt-in naming the exact reviewed demo head can export it."""
    head = env.get("RI_DEMO_EVIDENCE_HEAD", "")
    repository = env.get("GITHUB_REPOSITORY", "")
    if (
        not re.fullmatch("[a-f0-9]{40}", head)
        or head != env.get("EVIDENCE_HEAD")
        or head != env.get("EVIDENCE_TESTED")
        or env.get("GITHUB_EVENT_NAME") != "pull_request"
        or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
    ):
        return False
    try:
        event = contract.decode_json(
            read_regular(Path(env["GITHUB_EVENT_PATH"]), 2_000_000)
        )
        pr = event["pull_request"]
        return (
            pr["state"] == "open"
            and pr["draft"] is False
            and type(pr["changed_files"]) is int
            and pr["changed_files"] == 1
            and pr["head"]["sha"] == head
            and pr["head"]["ref"] == "ri-demo/retry"
            and pr["base"]["ref"] == "ri-demo/baseline"
            and pr["base"]["repo"]["full_name"] == repository
            and pr["head"]["repo"]["full_name"] == repository
            and approved_comparison(checkout or ROOT, pr["base"]["sha"], head)
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        RecursionError,
        subprocess.SubprocessError,
    ):
        return False


def public_xml(group, tests):
    """Use the importer's closed synthetic case names. Discard suite properties and logs."""
    selected = [test for test in tests if test["group"] == group]
    suite = ET.Element("testsuites")
    row = ET.SubElement(
        suite,
        "testsuite",
        tests=str(len(selected)),
        errors="0",
        failures="0",
        skipped="0",
    )
    for test in selected:
        if test["status"] != "passed":
            raise EvidenceError("Synthetic demo requires passing cases.")
        ET.SubElement(
            row,
            "testcase",
            name=test["name"],
            classname=SUITES[group][0],
            time=str(test["duration"]),
        )
    return ET.tostring(suite, encoding="utf-8")


def public_calls(calls):
    """Serialize only the normalized observations consumed by the original reader."""
    rows = []
    for call in calls:
        method, path = call["route"].split(" ", 1)
        route = path.format(id=call["target"], payment=call["target"])
        snapshot = {
            "request": {
                "method": method,
                "url": "/api/bank"
                + route
                + ("?timeout=true" if call["timeout"] else ""),
            },
            "response": {
                "status": call["status"],
                "headers": [
                    {"name": "x-ri-lines", "value": ",".join(map(str, call["lines"]))}
                ],
            },
        }
        rows.append(json.dumps({"snapshot": snapshot}, sort_keys=True).encode())
    return pack(
        {"test.trace": TRACE_NOTICE, "routes.network": b"\n".join(rows) + b"\n"}
    )


def demo_archive(blob):
    """Rebuild a small, importer-compatible exercise without distributing raw traces."""
    files = unpack(blob, REQUIRED | BROWSER_FILES)
    original = validate(files)
    info = contract.decode_json(files["run.json"])
    run = {
        k: info[k]
        for k in ("version", "probe", "revision", "head", "tested", "attempt", "run")
    }
    run["exit"] = {group: info["exit"][group] for group in SUITES}
    for key in ("started", "ended"):
        run[key] = datetime.fromisoformat(info[key]).isoformat()
    run["projection"] = "normalized-synthetic-calls-1"
    tests = original["tests"]
    result = {
        name: files[name]
        for name in (
            "settlement.diff",
            "requirements.json",
            "test-sources.json",
            "settlement.png",
        )
    }
    result["run.json"] = contract.encoded(run)
    result["api-requests.json"] = contract.encoded(
        {t["name"]: t["calls"] for t in tests if t["group"] == "API"}
    )
    for group in SUITES:
        result[group.lower() + ".log"] = LOG_NOTICE
        result[group.lower() + ".xml"] = public_xml(group, tests)
    for test in tests:
        if test["group"] == "Browser":
            result[TASKS[test["name"]] + ".zip"] = public_calls(test["calls"])
    projected = validate(result)

    def observed(data):
        return [
            (t["group"], t["name"], t["status"], t["duration"], t["calls"])
            for t in data["tests"]
        ]

    if not projected["complete"] or observed(original) != observed(projected):
        raise EvidenceError(
            "Synthetic calls no longer match the collected test outcomes."
        )
    return pack(result)


def publish(local, outputs):
    # Rehearse the exact file list passed to the artifact step, including nested ZIPs.
    scan_archive(pack(outputs))
    if any((local / name).exists() or (local / name).is_symlink() for name in outputs):
        raise FileExistsError("An output path is already occupied.")
    for name, body in outputs.items():
        with (local / name).open("xb") as stream:
            stream.write(body)


def stage(local, env):
    blob, summary = verify_run(local, env)
    # Fail before writing even the first public file.
    try:
        tracked = read_regular(local.parent / scorecard.RELATIVE, 128_000)
        scorecard.verify(
            read_regular(local.parent / "README.md", 256_000).decode("utf-8"),
            tracked,
            contract.public_run(summary, "ci"),
        )
        run = run_folder(local)
        # The full and CI jobs execute identical suites. Recovery is separate.
        if read_regular(
            local.parent / scorecard.CASES, check_executions.LIMIT
        ) != contract.execution_document({"full": run}, tracked):
            raise EvidenceError("Tracked executions differ from this CI run.")
        docs = contract.public_documents(
            env["EVIDENCE_HEAD"],
            {"ci": summary},
            run_id=env["GITHUB_RUN_ID"],
            attempt=env["GITHUB_RUN_ATTEMPT"],
        )
        cases = contract.execution_document({"ci": run}, docs[".json"])
        checker = read_regular(Path(__file__).with_name("check_executions.py"), 128_000)
    except (ValueError, OSError) as exc:
        raise EvidenceError(
            "README, execution records or suite fingerprints do not match this CI run."
        ) from exc
    outputs = {
        "public-summary.json": docs[".json"],
        "public-summary.md": docs[".md"],
        "public-cases.json": cases,
        "check_executions.py": checker,
    }
    if demo_enabled(env, local.parent):
        outputs["evidence.zip"] = demo_archive(blob)
    elif (local / "evidence.zip").exists() or (local / "evidence.zip").is_symlink():
        raise FileExistsError("Unexpected prior demo artifact.")
    publish(local, outputs)
    return sha(blob)


def recovery_receipt(summary, env):
    commit = env.get("EVIDENCE_HEAD")
    if commit != env.get("EVIDENCE_TESTED"):
        raise EvidenceError("Recovery checkout differs from the expected commit.")
    identity = check_executions.workflow_identity(
        commit, env.get("GITHUB_RUN_ID"), env.get("GITHUB_RUN_ATTEMPT")
    )
    body = contract.encoded(
        {
            "schema": "ri-recovery-1",
            **identity,
            "mode": "recovery",
            "passed": summary["passed"],
            "report_sha256": summary["checks"]["recovery"]["report_sha256"],
        }
    )
    check_executions.match_recovery(body, identity)
    return body


def main(recovery=False):
    try:
        if recovery:
            local = ROOT / ".local"
            _, summary = sole_run(local, "recovery")
            publish(
                local, {"public-recovery.json": recovery_receipt(summary, os.environ)}
            )
            print("Verified recovery report")
            return
        checksum = stage(ROOT / ".local", os.environ)
        if os.environ.get("GITHUB_OUTPUT"):
            with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
                ready = (ROOT / ".local/evidence.zip").is_file() and demo_enabled(
                    os.environ
                )
                print("demo=" + str(ready).lower(), file=stream)
    except EvidenceError as exc:
        raise SystemExit(str(exc)) from None
    except Exception:  # noqa: BLE001 - redact parser errors at the CI log boundary
        raise SystemExit("Invalid candidate evidence or CI workspace.") from None
    print(f"Verified candidate evidence · SHA-256 {checksum}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--recovery",
        action="store_true",
        help="Check the recovery job before artifact upload",
    )
    main(cli.parse_args().recovery)
