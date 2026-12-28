"""Publish bounded, structured failure details without copying report text."""

import argparse
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from assurance.intake.junit import validated_root
from scripts.verification_contract import STAGES

PROJECTS = {"chromium", "firefox", "webkit", "api"}
MAX_CASES = 50
MAX_BYTES = 16 * 1024**2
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
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Report unavailable")
    return path.read_bytes()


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
    if source.is_symlink() or not source.is_file():
        return {}
    result = {"source": source.relative_to(ROOT).as_posix()}
    line_count = len(source.read_bytes().splitlines())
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


def diagnostics(folder):
    """A failed setup may not have started the verification runner."""
    fallback = {"stage": "unavailable", "report": "missing or invalid"}
    try:
        data = json.loads(bounded_bytes(folder / "summary.json"))
        if not isinstance(data, dict) or data.get("passed") is not False:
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
    if stage in {"playwright", "pytest", "java"}:
        try:
            report.update(failed_cases(folder / f"{stage}.xml", stage == "playwright"))
        except (ValueError, OSError, ET.ParseError, LookupError):
            report["report"] = "missing or invalid"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "run", type=Path, nargs="?", help="One local verification output folder"
    )
    folder = parser.parse_args().run
    if folder is None:
        # A hosted job has a fresh checkout and runs a single verification.
        runs = list((ROOT / ".local/verification").glob("*/summary.json"))
        if len(runs) == 1:
            folder = runs[0].parent
    result = (
        diagnostics(folder)
        if folder
        else {"stage": "unavailable", "report": "no unique run"}
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
