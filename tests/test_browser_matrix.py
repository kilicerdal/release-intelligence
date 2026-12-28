"""The Playwright gate checks file and test identities across all engines."""

import json
import sys
from contextlib import contextmanager
from xml.etree import ElementTree as ET

import pytest

from scripts import verify
from scripts.verify import browser_matrix


def write_report(tmp_path, change=None):
    root = ET.Element("testsuites")
    for project in ("api", "chromium", "firefox", "webkit"):
        file = "contracts.spec.ts" if project == "api" else "review.spec.ts"
        suite = ET.SubElement(root, "testsuite", name=file, hostname=project, tests="1")
        ET.SubElement(suite, "testcase", name="receipt")
    if change:
        change(root)
    report = tmp_path / "playwright.xml"
    ET.ElementTree(root).write(report)
    return report


def test_browser_matrix_distinguishes_one_api_check_from_three_ui_checks(tmp_path):
    assert browser_matrix(write_report(tmp_path)) == {
        "chromium": 1,
        "firefox": 1,
        "webkit": 1,
        "api": 1,
    }


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda r: r.remove(r[2]), "same set"),
        (lambda r: r[3][0].set("name", "other test"), "same set"),
        (lambda r: r[3].set("name", "other.spec.ts"), "same set"),
        (lambda r: r[1].set("hostname", "unknown"), "Unexpected"),
        (lambda r: r[1].set("tests", "2"), "Incomplete"),
        (lambda r: r.append(r[1]), "Duplicate"),
        (lambda r: r.remove(r[0]), "API-only"),
        (lambda r: r[0].set("name", "review.spec.ts"), "API-only"),
    ],
)
def test_browser_matrix_rejects_inconsistent_reports(tmp_path, change, problem):
    with pytest.raises(RuntimeError, match=problem):
        browser_matrix(write_report(tmp_path, change))


def test_teardown_error_cannot_leave_a_passing_report(tmp_path, monkeypatch):
    @contextmanager
    def broken_cleanup(**options):
        yield tmp_path
        raise PermissionError("test home cleanup failed")

    monkeypatch.setattr(verify, "LOCAL", tmp_path)
    monkeypatch.setattr(verify.tempfile, "TemporaryDirectory", broken_cleanup)
    monkeypatch.setattr(verify, "stage", lambda work: None)
    monkeypatch.setattr(verify.Verification, "verify", lambda run: None)
    monkeypatch.setattr(sys, "argv", ["verify.py", "browsers"])
    with pytest.raises(PermissionError, match="cleanup failed"):
        verify.main()
    result = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert result["passed"] is False
    assert result["failed_stage"] == "cleanup"
