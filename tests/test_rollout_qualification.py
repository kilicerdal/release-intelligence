"""Verify enforced decisions, independent regression checks and policy witnesses."""

import json
import os
import subprocess
import sys

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from assurance.intake.evidence import Packet
from assurance.rollout import cli, policy, qualification, selection
from assurance.rollout.packages import ROOT


def test_metrics_match_recorded_evidence_and_independent_labels():
    data = qualification.metrics()
    assert data == json.loads(
        (ROOT / "evaluation/v8.4/rollout-metrics.json").read_text()
    )
    assert data["trace"]["oracle"] == data["trace"]["repair"] == data["trace"]["stable"]
    assert data["trace"]["candidate"]["postings"] == [6000, 5000]
    assert data["trace"]["oracle"]["postings"] == [6000]
    stable, candidate, repair = data["releases"]
    assert [x["version"] for x in data["releases"]] == ["stable", "candidate", "repair"]
    for row in (stable, repair):
        for suite in ("selected", "full", "replay"):
            assert row[suite]["trueApprovals"] == 10000
            assert row[suite]["falseRejections"] == 0
    assert candidate["selected"]["falseApproval"]
    assert candidate["selected"]["firstEscape"] == 240
    assert candidate["selected"]["falseApprovals"] == 10
    assert candidate["selected"]["escapedDefects"] == ["PAYMENT-482"]
    for suite in ("full", "replay"):
        assert candidate[suite]["trueRejections"] == 10
        assert candidate[suite]["trueApprovals"] == 9990
        assert not candidate[suite]["escapedDefects"]
    witnesses = data["mutations"]
    assert len({(r["rule"], r["guard"], r["forced"]) for r in witnesses}) == 18
    for witness in witnesses:
        assert witness["status"] == "Killed"
        rule = getattr(policy, witness["rule"])
        assert rule(*witness["inputs"]) == witness["expected"] != witness["observed"]
    assert len(data["regressions"]) == 8
    assert sum(len(test["rejectedFaults"]) for test in data["regressions"]) == 46


def test_all_eight_generated_files_run_against_every_release(tmp_path):
    for case in range(1, 9):
        filename = tmp_path / f"test_refund_{case}.py"
        source, validation = qualification.validate_regression(case)
        assert validation["passed"]["candidate"] == (case in {2, 5, 7})
        filename.write_text(source)
    for release in ("stable", "candidate", "repair"):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                str(tmp_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            env={
                **os.environ,
                "RI_RELEASE": release,
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            },
        )
        if release == "candidate":
            assert result.returncode == 1 and "5 failed, 3 passed" in result.stdout, (
                result.stdout
            )
            assert all(
                f"test_refund_{number}.py::" in result.stdout
                for number in (1, 3, 4, 6, 8)
            )
        else:
            assert result.returncode == 0 and "8 passed" in result.stdout, result.stdout


def test_promotion_rejects_a_weakened_test_before_writing(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    source = selection.regression({"id": 2}).replace(
        "assert list(posted) == [6000, 4000]", "assert sum(posted) <= 10000"
    )
    monkeypatch.setattr(selection, "regression", lambda _: source)
    with pytest.raises(SystemExit) as error:
        cli.main(["promote", "--case", "2"])
    assert error.value.code == 2
    assert not (tmp_path / ".local/test_refund_2.py").exists()


@pytest.mark.parametrize(
    ("args", "code"),
    [
        (["analyze"], 0),
        (["analyze", "--enforce"], 1),
        (["annotate", "--enforce"], 1),
        (["analyze", "--enforce", "--base", "main", "--head", "repair"], 0),
        (
            [
                "analyze",
                "--enforce",
                "--packet",
                str(ROOT / "evaluation/v8.0/certifi.json"),
            ],
            3,
        ),
        (["analyze", "--enforce", "--packet", "absent.json"], 2),
    ],
)
def test_enforcement_process_exit_and_annotation(tmp_path, args, code):
    result = subprocess.run(
        [str(ROOT / "ri"), *args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == code, result.stderr
    if code == 2:
        assert result.stderr and not result.stdout
        return
    data = json.loads(result.stdout)
    if "--enforce" in args:
        assert data["exitCode"] == code
    else:
        assert data["decision"] == "BLOCK" and "exitCode" not in data
    if args[0] == "annotate":
        assert json.loads((tmp_path / data["output"]).read_text())["exitCode"] == 1


@settings(max_examples=175, derandomize=True, deadline=None)
@given(
    st.lists(
        st.sampled_from(["passed", "failure", "error", "skipped"]),
        min_size=1,
        max_size=8,
    ),
    st.sampled_from(["Advisory", "High", "Critical"]),
)
def test_imported_evidence_never_self_authenticates_and_blockers_dominate(
    statuses, severity
):
    cases = [
        f'<testcase classname="Test" name="check{i}">'
        + ("" if status == "passed" else f"<{status}/>")
        + "</testcase>"
        for i, status in enumerate(statuses)
    ]

    def assess(ordered):
        packet = Packet.model_validate(
            {
                "revision": "test",
                "changed": ["a.py"],
                "report": f'<testsuite tests="{len(ordered)}">{"".join(ordered)}</testsuite>',
                "policy": {
                    "repo": "local/payments",
                    "workflow": ".github/workflows/ci.yml",
                    "dependencies": [],
                    "requirements": [
                        {
                            "key": "PAY-1",
                            "title": "Refund",
                            "severity": severity,
                            "paths": ["a.py"],
                            "tests": [f"Test::check{i}" for i in range(len(statuses))],
                        }
                    ],
                },
            }
        )
        return cli.impact(packet, {})["decision"]

    verdict = assess(cases)
    assert verdict == assess(cases[::-1])
    assert policy.enforcement_code(verdict) != 0
    if set(statuses) == {"passed"}:
        assert verdict == "MAPPED CHECKS PASSED"
    elif severity == "Advisory" and not set(statuses) & {"failure", "error"}:
        assert verdict == "REVIEW"
    else:
        assert verdict == "BLOCK"
    assert (
        assess(
            [*cases, '<testcase classname="Outside" name="extra"><error/></testcase>']
        )
        == "BLOCK"
    )
