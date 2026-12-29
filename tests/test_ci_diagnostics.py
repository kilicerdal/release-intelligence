"""A hosted failure report may describe a test without reproducing its inputs."""

import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
import yaml

from scripts.ci_diagnostics import MAX_CASES, diagnostics
from scripts.verify import Verification


def summary(folder, stage="playwright"):
    check = {
        "exit": 1,
        "debug": "private",
        "counts": {"tests": 5, "failures": 1, "ignored": 9999, "skipped": "private"},
    }
    (folder / "summary.json").write_text(
        json.dumps({"passed": False, "failed_stage": stage, "checks": {stage: check}})
    )


@pytest.mark.parametrize(
    "project", ["chromium", "firefox", "webkit", "api", "private-host"]
)
def test_browser_diagnostics_exclude_free_text_and_attachments(tmp_path, project):
    summary(tmp_path)
    suite = ET.Element("testsuite", name="private user", hostname=project)
    ET.SubElement(suite, "testcase", name="passing case")
    case = ET.SubElement(
        suite, "testcase", name="private credentials", classname="lab.spec.ts"
    )
    ET.SubElement(case, "system-out").text = "[[ATTACHMENT|private/trace.zip]]"
    failure = ET.SubElement(case, "failure", message="private")
    failure.text = (
        f"  [{project}] › lab.spec.ts:42:2 › private@example.org\nstrict mode violation\n"
        "        at /private/e2e/intake.spec.ts:10:4\n"
        "        at /private/e2e/lab.spec.ts:999999:5\n"
        "        at /private/e2e/lab.spec.ts:0:4\n"
        "        at /private/e2e/otherlab.spec.ts:15:2\n"
        "expected private\nactual private\n[[ATTACHMENT|private/screenshot.png]]"
    )
    (tmp_path / "playwright.xml").write_bytes(ET.tostring(suite))
    report = diagnostics(tmp_path)
    assert report == {
        "stage": "playwright",
        "exit": 1,
        "counts": {"tests": 5, "failures": 1},
        "truncated": False,
        "cases": [
            {
                "source": "e2e/lab.spec.ts",
                "line": 42,
                "outcome": "failure",
                "category": "ambiguous locator",
                "case_in_suite": 2,
                "project": project if project != "private-host" else "unknown",
            }
        ],
    }
    failure.text += (
        "\n        at action (/private/work tree/e2e/lab.spec.ts:49:12)\n"
        "        at /private/work tree/e2e/lab.spec.ts:52:5\n"
    )
    (tmp_path / "playwright.xml").write_bytes(ET.tostring(suite))
    report["cases"][0]["stack_line"] = 49
    assert diagnostics(tmp_path) == report


def test_python_failure_report_uses_only_verified_checkout_locations(tmp_path):
    summary(tmp_path, "pytest")
    suite = ET.Element("testsuite", name="private", hostname="private-host")
    for source in ["tests/test_package.py", "../private/test_package.py"]:
        case = ET.SubElement(suite, "testcase", name="private", file=source, line="0")
        ET.SubElement(case, "error", type="AssertionError").text = "private"
    (tmp_path / "pytest.xml").write_bytes(ET.tostring(suite))
    report = diagnostics(tmp_path)
    assert report["cases"][0]["line"] == 1
    assert report["cases"][0]["source"] == "tests/test_package.py"
    assert report["cases"][1] == {
        "category": "assertion",
        "outcome": "error",
        "case_in_suite": 2,
    }
    assert "private" not in json.dumps(report)


def test_long_report_is_bounded_and_malformed_data_has_no_fallback_text(tmp_path):
    summary(tmp_path)
    bad = '<testcase classname="../private"><skipped>private</skipped></testcase>'
    (tmp_path / "playwright.xml").write_text(
        "<testsuite>" + bad * (MAX_CASES + 1) + "</testsuite>"
    )
    result = diagnostics(tmp_path)
    assert result["truncated"] and len(result["cases"]) == MAX_CASES
    assert "private" not in json.dumps(result)
    (tmp_path / "playwright.xml").write_text("private unparseable")
    assert diagnostics(tmp_path)["report"] == "missing or invalid"
    summary(tmp_path, "intake")
    (tmp_path / "intake.log").write_text("ERROR collecting private/path\n")
    replay = diagnostics(tmp_path)
    assert replay["category"] == "test collection"
    assert "private" not in json.dumps(replay)
    summary(tmp_path, "private")
    assert diagnostics(tmp_path)["stage"] == "unavailable"
    (tmp_path / "summary.json").write_text(
        json.dumps({"passed": False, "failed_stage": "cleanup", "checks": {}})
    )
    assert diagnostics(tmp_path) == {"stage": "cleanup"}


def test_cleanup_after_failure_does_not_hide_stage_or_publish_log(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    run = Verification(tmp_path, tmp_path, "ci")
    with pytest.raises(RuntimeError, match="diagnostics"):
        run.step(
            "restore",
            sys.executable,
            "-c",
            'print("private output"); raise SystemExit(1)',
        )
    run.step("stop-postgres", sys.executable, "-c", 'print("private output")')
    assert "private output" not in capsys.readouterr().out
    assert "private output" in (tmp_path / "restore.log").read_text()
    assert run.active == "restore"


@pytest.mark.parametrize(
    "status,category,want",
    [
        ("failed", "injected slowdown not detected", "injected slowdown not detected"),
        ("failed", "strict timing alert", "strict timing alert"),
        ("failed", "private input", None),
        ("pending", "injected slowdown not detected", None),
        ("passed", "injected slowdown not detected", None),
        ("failed", ["private input"], None),
    ],
)
def test_engineering_diagnostics_export_only_known_failed_labels(
    tmp_path, status, category, want
):
    summary(tmp_path, "engineering")
    (tmp_path / "engineering.json").write_text(
        json.dumps(
            {
                "validation": {"status": status, "category": category},
                "performance": [{"samples_us": [12345], "private": "private input"}],
                "drills": [{"trace": "private input"}],
                "error": "private input",
            }
        )
    )
    (tmp_path / "engineering.log").write_text("private input\nTraceback private input")
    result = diagnostics(tmp_path)
    assert result.get("category") == want
    assert set(result) == {"stage", "exit", "counts"} | (
        {"category"} if want else set()
    )
    assert "private" not in json.dumps(result)
    assert "12345" not in json.dumps(result)


def test_failure_uploads_only_the_structured_diagnostic():
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/evidence.yml"
    jobs = yaml.safe_load(workflow.read_text())["jobs"]
    for job in ("verify", "recovery"):
        uploads = [
            s
            for s in jobs[job]["steps"]
            if s.get("uses", "").startswith("actions/upload-artifact@")
        ]
        failed = [s for s in uploads if not s.get("if", "").startswith("success()")]
        assert len(failed) == 1 and failed[0]["if"] == "failure()"
        assert (
            failed[0]["with"]["path"] == "${{ runner.temp }}/failure-diagnostics.json"
        )
        assert failed[0]["with"]["retention-days"] == 3
