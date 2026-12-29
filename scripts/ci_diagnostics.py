"""Publish bounded, structured failure details without copying report text."""

import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from assurance.engineering.failures import CATEGORIES as ENGINEERING_FAILURES
from assurance.intake.junit import validated_root
from scripts.verification_contract import STAGES, decode_json

PROJECTS = {"chromium", "firefox", "webkit", "api"}
MAX_CASES = 50
MAX_BYTES = 16 * 1024**2
# These messages survive even if the artifact service cannot accept the failure
# report. No runner output, artifact names or URLs are interpolated.
AFTER_TESTS = {
    "receipt": ("evidence", "Receipt validation or generation failed."),
    "demo-upload": ("delivery", "The optional demo upload failed."),
    "upload": ("delivery", "The evidence upload failed."),
    "summary": ("delivery", "The job summary could not be written."),
}
REPLAY_ERRORS = {
    b"ERROR: file or directory not found": "test files missing",
    b"ImportError while importing test module": "test import",
    b"ERROR collecting ": "test collection",
    b"subprocess.TimeoutExpired:": "timeout",
    b"subprocess.CalledProcessError:": "test process",
    b"Unexpected upstream test module": "test identity",
    b"Install the pinned upstream version": "package version",
    b"inventory or outcomes changed": "test inventory",
    b"differs from the reviewed case inventory": "test inventory",
    b"ValueError:": "report validation",
}


def bounded_bytes(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BYTES:
        raise ValueError("Report unavailable")
    with path.open("rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("Report changed")
        body = stream.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("Report too large")
    return body


def fresh_run(root, previous=()):
    """Reject ambiguous, stale or redirected reports in a disposable checkout."""
    runs = root / ".local/verification"
    if runs.parent.is_symlink() or runs.is_symlink():
        return None
    candidates = set(runs.glob("*")) - set(previous)
    if len(candidates) != 1:
        return None
    folder = candidates.pop()
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or not re.fullmatch(r"[0-9]{8}T[0-9]{12}Z", folder.name)
    ):
        return None
    return folder


def category(node):
    text = " ".join(
        [node.get("type", ""), node.get("message", ""), node.text or ""]
    ).lower()
    for pattern, label in [
        ("strict mode violation", "ambiguous locator"),
        ("browsertype.launch", "browser launch"),
        ("timeout", "timeout"),
        ("timed out", "timeout"),
        ("assert", "assertion"),
        ("expect", "assertion"),
    ]:
        if pattern in text:
            return label
    return node.tag


def source_reference(case, issue, browser):
    """Only publish a name that exists in the checkout and a verified line number."""
    if browser:
        known = {p.name: p for p in (ROOT / "e2e").glob("*.spec.ts")}
        source = known.get(case.get("classname"))
        if source is None:
            return {}
        match = re.search(re.escape(source.name) + r":(\d{1,6}):\d+", issue.text or "")
        line = int(match[1]) if match else 0
    else:
        known = {
            str(p.relative_to(ROOT)): p for p in (ROOT / "tests").glob("test_*.py")
        }
        source = known.get(case.get("file"))
        if source is None:
            return {}
        raw = case.get("line", "")
        line = int(raw) + 1 if re.fullmatch(r"\d{1,6}", raw) else 0
    if source.parent.is_symlink() or not re.fullmatch(
        r"[A-Za-z0-9_.-]{1,160}", source.name
    ):
        return {}
    try:
        line_count = len(bounded_bytes(source).splitlines())
    except (ValueError, OSError):
        return {}
    result = {"source": source.relative_to(ROOT).as_posix()}
    if 0 < line <= line_count:
        result["line"] = line
    if browser:
        # The Playwright header identifies the test. The first matching stack
        # frame identifies the action without publishing paths or error text.
        frame = (
            r"(?m)^[ \t]*at (?:[^\r\n]*[/\\]e2e[/\\]|e2e[/\\])?"
            + re.escape(source.name)
            + r":(\d{1,6}):\d{1,6}\)?[ \t]*$"
        )
        for match in re.finditer(frame, issue.text or ""):
            step = int(match[1])
            if 0 < step <= line_count and step != line:
                result["stack_line"] = step
                break
    return result


def failed_cases(path, browser):
    body = bounded_bytes(path)
    root = validated_root(body, max_bytes=MAX_BYTES, diagnostic=True)
    findings = []
    for suite in root.iter("testsuite"):
        for number, case in enumerate(suite.findall("testcase"), start=1):
            issue = case.find("failure")
            if issue is None:
                issue = case.find("error")
            if issue is None:
                issue = case.find("skipped")
            if issue is None:
                continue
            row = {
                "case_in_suite": number,
                "outcome": issue.tag,
                "category": category(issue),
            }
            row.update(source_reference(case, issue, browser))
            if browser:
                project = suite.get("hostname")
                row["project"] = project if project in PROJECTS else "unknown"
            findings.append(row)
            if len(findings) > MAX_CASES:
                return {"cases": findings[:MAX_CASES], "truncated": True}
    return {"cases": findings, "truncated": False}


def diagnostics(folder, *, expected_mode=None):
    """A failed setup may not have started the verification runner."""
    fallback = {"stage": "unavailable", "report": "missing or invalid"}
    try:
        if folder is None or folder.is_symlink():
            return fallback
        data = decode_json(bounded_bytes(folder / "summary.json"))
        if not isinstance(data, dict) or data.get("passed") is not False:
            return fallback
        if expected_mode and data.get("mode") != expected_mode:
            return fallback
        checks = data.get("checks")
        if not isinstance(checks, dict):
            return fallback
        stage = data.get("failed_stage")
        if stage is None:
            stage = next(
                (k for k, v in checks.items() if isinstance(v, dict) and v.get("exit")),
                None,
            )
        if not isinstance(stage, str) or stage not in STAGES:
            return fallback
        report = {"stage": stage}
        result = checks.get(stage, {})
        if not isinstance(result, dict):
            return fallback
        code = result.get("exit")
        if type(code) is int and -255 <= code <= 255:
            report["exit"] = code
        counts = result.get("counts")
        if isinstance(counts, dict):
            report["counts"] = {
                k: counts[k]
                for k in ("tests", "failures", "errors", "skipped")
                if type(counts.get(k)) is int and 0 <= counts[k] <= 1_000_000
            }
    except (ValueError, OSError, RecursionError):
        return fallback
    if stage in {"intake", "rollout"}:
        # Report a fixed category only. Never export tracebacks or runner paths.
        try:
            log = bounded_bytes(folder / f"{stage}.log")
        except (ValueError, OSError):
            log = b""
        for marker, category_name in REPLAY_ERRORS.items():
            if marker in log:
                report["category"] = category_name
                break
    if stage == "engineering":
        # Retained observations stay private. Export only a known failed label.
        try:
            data = decode_json(bounded_bytes(folder / "engineering.json"))
            failure = data.get("validation") if isinstance(data, dict) else None
            if (
                isinstance(failure, dict)
                and failure.get("status") == "failed"
                and failure.get("category") in ENGINEERING_FAILURES
            ):
                report["category"] = failure["category"]
        except (ValueError, OSError, TypeError, RecursionError):
            pass
    if stage in {"playwright", "pytest", "java"}:
        try:
            report.update(failed_cases(folder / f"{stage}.xml", stage == "playwright"))
        except (ValueError, OSError, ET.ParseError, LookupError):
            report["report"] = "missing or invalid"
    return report


def stage_failure(root, phase, env):
    """Accept only the stage plan and identity from this attempt or source ZIP."""
    from scripts import release_stages

    failure_class = "launch-check" if phase == "launch" else "infrastructure"
    try:
        receipt = release_stages.validate(
            decode_json(bounded_bytes(release_stages.path(root, phase))),
            phase,
            release_stages.subject(env),
        )
        if receipt["passed"]:
            raise ValueError("A successful receipt cannot explain this failure")
        last = receipt["steps"][-1]
        return {
            "class": "infrastructure"
            if last["status"] == "unavailable"
            else failure_class,
            "phase": phase,
            "stage": last["stage"],
            "category": last["status"],
            "exit": last["exit"],
            "receipt": receipt,
        }
    except (KeyError, TypeError, ValueError, OSError, RecursionError):
        return {
            "class": failure_class,
            "phase": phase,
            "stage": "unavailable",
            "report": "missing or invalid",
        }


def verification_failure(folder, mode=None):
    report = diagnostics(folder, expected_mode=mode)
    stage = report["stage"]
    if stage == "unavailable":
        failure_class = "unknown"
    elif stage in {
        "setup",
        "doctor",
        "dependencies",
        "postgres",
        "stop-postgres",
        "cleanup",
    }:
        failure_class = "infrastructure"
    elif stage in {"pytest", "playwright", "java"}:
        categories = {case["category"] for case in report.get("cases", [])}
        failure_class = "infrastructure" if categories == {"browser launch"} else "test"
    else:
        failure_class = "verification"
    return {"class": failure_class, "phase": "verification", **report}


def workflow_failure(root, phase, env):
    if phase in ("install", "recovery-install", "launch"):
        return stage_failure(root, phase, env)
    if phase == "verification":
        return verification_failure(
            fresh_run(root), "ci" if env.get("GITHUB_JOB") != "recovery" else "recovery"
        )
    if phase in AFTER_TESTS:
        return {"class": AFTER_TESTS[phase][0], "stage": phase}
    other = {
        "setup": "infrastructure",
        "package": "evidence",
        "assessment": "policy",
    }
    if phase in other:
        return {"class": other[phase], "stage": phase}
    return {"class": "unknown", "stage": "unavailable"}


def merge_summary(root, env):
    """Summarize this job only. Raw XML, runner paths and messages stay private."""
    revision = env.get("GITHUB_SHA", "")
    phase = env.get("RI_MERGE_PHASE")
    labels = {
        "setup": "Runner setup",
        "install": "Dependency installation",
        "package": "Package validation",
        "launch": "Launch checks",
        "verification": "Test execution",
        "receipt": "Evidence validation",
        "assessment": "Merge policy assessment",
    }
    lines = ["## Merge verification failed", ""]
    if re.fullmatch("[0-9a-f]{40}", revision):
        lines.append(f"Merge commit · `{revision}`")
    lines.extend(["", labels.get(phase, "Stage unavailable")])
    if phase not in ("verification", "install", "launch"):
        return "\n".join(lines)

    report = workflow_failure(root, phase, env)
    lines[-1] += f" · {report['class']}"
    lines[-1] += f" · `{report['stage']}`"
    if "exit" in report:
        lines[-1] += f" · exit {report['exit']}"
    if "category" in report:
        lines[-1] += " · " + report["category"]
    if "receipt" in report:
        stage = report["receipt"]["steps"][-1]
        lines[-1] += f" · attempt {stage['attempt']} · {stage['elapsed_ms']} ms"
    if "counts" in report:
        lines += ["", " · ".join(f"{n} {k}" for k, n in report["counts"].items())]
    if "report" in report:
        lines += ["", "No unique, valid failure report was available."]
    cases = report.get("cases", [])
    if cases:
        lines.append("")
        for row in cases:
            entry = f"- {row.get('project', report['stage'])} · {row['outcome']} · {row['category']}"
            if "source" in row:
                line = row.get("stack_line", row.get("line"))
                location = row["source"] + (f":{line}" if line else "")
                entry += f" · `{location}`"
            lines.append(entry)
        if report["truncated"]:
            lines += ["", f"Showing the first {MAX_CASES} cases."]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "run", type=Path, nargs="?", help="One local verification output folder"
    )
    parser.add_argument("--merge-summary", action="store_true")
    args = parser.parse_args()
    if args.merge_summary:
        if args.run is not None:
            parser.error("The merge summary uses this checkout only.")
        print(merge_summary(ROOT, os.environ))
        return
    if not args.run and "RI_FAILURE_PHASE" in os.environ:
        phase = os.environ["RI_FAILURE_PHASE"]
        print(json.dumps(workflow_failure(ROOT, phase, os.environ), indent=2))
        if phase in AFTER_TESTS:
            print(AFTER_TESTS[phase][1], file=sys.stderr)
        return
    folder = args.run
    if folder is None:
        # A hosted job has a fresh checkout and runs a single verification.
        folder = fresh_run(ROOT)
    result = (
        diagnostics(folder)
        if folder
        else {"stage": "unavailable", "report": "no unique run"}
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
