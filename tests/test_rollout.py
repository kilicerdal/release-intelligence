"""Adversarial cases for staged rollouts, host integrations and handoffs."""

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from assurance import forensics
from assurance.rollout import GRAPH, paths, reconcile, recover, replay, report
from assurance.rollout.cli import main
from assurance.rollout.packages import ROOT
from assurance.rollout.selection import measure
from server import app


def test_evidence_matches_executable_checks():
    expected = json.loads((ROOT / "evaluation/v8.0/forensics.json").read_text())
    assert {
        k: [
            {name: val for name, val in check.items() if name != "evidence"}
            for check in cases
        ]
        for k, cases in forensics.report().items()
    } == expected
    assert json.loads((ROOT / "evaluation/v8.0/rollout.json").read_text()) == report()


def test_early_warning_is_segment_specific():
    run = replay()
    assert [w["differences"] for w in run["waves"]] == [0, 1, 1, 3, 5, 10]
    assert run["waves"][0]["action"] == "Observe"
    assert run["firstDivergence"] == 240
    assert run["firstAggregateAlarm"] is None
    assert run["waves"][-1]["cohorts"][1]["divergent"] == 10
    assert run["waves"][-1]["cohorts"][0]["exposed"] == 9990
    assert run["rollbackRemaining"] == 10000
    assert run["afterRecovery"] == run["repeatedPosts"] == 0


@pytest.mark.parametrize("version", ["stable", "repair"])
def test_clean_replay_never_creates_repairs(version):
    run = replay(version)
    assert not run["incidents"] and not run["corrections"]
    assert run["waves"][-1]["action"] == "Continue"


def test_recovery_checks_each_customer_even_when_book_balances():
    accounts = {1: 100, 2: 200}
    journal = [("a", 1, 200), ("b", 2, 100)]
    assert reconcile(accounts, journal) == {1: -100, 2: 100}
    with pytest.raises(ValueError):
        recover(accounts, journal)


def test_dependencies_follow_both_paths_and_keep_cycle_witness():
    assert len(paths(GRAPH, "checkout", {"ledger"})) == 2
    assert paths({}, "absent", set()) == [{"issue": "unknown", "path": ["absent"]}]
    assert report()["cycle"][0]["path"] == [
        "checkout",
        "payments",
        "refunds",
        "ledger",
        "payments",
    ]
    with pytest.raises(ValueError):
        paths({"a": ["b"] * 101}, "a", set())


def test_selection_uses_real_timings_and_reports_escaped_failures():
    result = measure(["receipt", "individual", "serial"], rounds=1)
    assert result["escaped"]
    assert result["missed"] == ["concurrent", "conservation"]
    assert (
        result["median_difference_ns"]
        == result["times_ns"]["full"][0] - result["times_ns"]["selected"][0]
    )
    assert not measure(["conservation"], rounds=1)["escaped"]


@pytest.mark.parametrize("selection", [[], ["receipt", "receipt"], ["unknown"]])
def test_shadow_rejects_invalid_probes(selection):
    with pytest.raises(ValueError):
        measure(selection)


def test_http_pack_and_shadow():
    with TestClient(app) as client:
        response = client.get("/incident/replay.zip")
        assert response.status_code == 200
        assert "replay.py" in ZipFile(io.BytesIO(response.content)).namelist()
        assert client.post("/incident/shadow").json()["escaped"]


@pytest.mark.parametrize(
    "command",
    [
        ["verify", "--repair", "PAYMENT-482"],
        ["explain", "--decision", "BLOCK"],
        ["reproduce", "FAILURE-104"],
        ["investigate", "PAYMENT-482"],
        ["analyze", "--packet", str(ROOT / "evaluation/v8.0/referencing.json")],
        ["shadow", "--version", "repair"],
    ],
)
def test_terminal_commands(tmp_path, monkeypatch, capsys, command):
    monkeypatch.chdir(tmp_path)
    main(command)
    data = json.loads(capsys.readouterr().out)
    assert data
    if command[0] == "reproduce":
        assert Path(data["output"]).read_bytes().startswith(b"PK")
    if command[0] == "analyze":
        assert data["decision"] == "MAPPED CHECKS PASSED"


def test_real_git_annotation_uses_changed_lines_in_temp_repository(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Lab",
                "-c",
                "user.email=review@example.test",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            text=True,
        ).strip()

    git("init", "-q")
    path = tmp_path / "new.py"
    path.write_text("a=1\nb=2\n")
    git("add", "new.py")
    git("commit", "-qm", "base")
    path.write_text("a=1\nb=4\n")
    git("commit", "-qam", "head")
    packet = json.loads((ROOT / "evaluation/v8.0/certifi.json").read_text())
    args = ["annotate", "--base", "HEAD^", "--head", "HEAD", "--packet", "packet.json"]
    Path("packet.json").write_text(json.dumps(packet))
    with pytest.raises(SystemExit):
        main(args)
    assert not Path(".local/ri-review.json").exists()
    packet["revision"] = git("rev-parse", "HEAD")
    Path("packet.json").write_text(json.dumps(packet))
    main(args)
    output = json.loads(capsys.readouterr().out)
    finding = json.loads(Path(output["output"]).read_text())["findings"][0]
    assert (finding["path"], finding["line"], finding["requirement"]) == (
        "new.py",
        2,
        "UNMAPPED",
    )


def test_promoted_regression_is_actually_red_then_green(tmp_path):
    generated = subprocess.run(
        [str(ROOT / "ri"), "promote"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    )
    target = tmp_path / json.loads(generated.stdout)["output"]
    for release, code in [("candidate", 1), ("repair", 0)]:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", str(target)],
            check=False,
            cwd=ROOT,
            env={
                **os.environ,
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                "RI_RELEASE": release,
            },
            text=True,
            capture_output=True,
        )
        assert result.returncode == code, result.stdout
        assert ("1 failed" if code else "1 passed") in result.stdout


def test_promoted_regression_remains_in_the_permanent_suite():
    from assurance.rollout.selection import regression

    assert (ROOT / "tests/test_refund_1.py").read_text() == regression({"id": 1})


def test_every_browser_probe_selection_matches_a_real_run():
    from assurance.rollout.selection import execute, traffic

    data = json.loads((ROOT / "evaluation/v8.0/probes.json").read_text())
    rows = list(traffic())
    assert all(p["repaired"] for p in data)
    for mask in range(32):
        chosen = [p for index, p in enumerate(data) if mask & (1 << index)]
        assert execute(rows, "candidate", [p["probe"] for p in chosen]) == sorted(
            p["probe"] for p in chosen if p["failed"]
        )
