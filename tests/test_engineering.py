"""Check the recorded controls, command rules, timing math and safe run boundaries."""

import json
import sys
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from assurance.engineering import __main__ as cli
from assurance.engineering.drills import _restart_private
from assurance.engineering.failures import EngineeringFailure
from assurance.engineering.timing import (
    PROTOCOL,
    comparison,
    summary,
    validate_workloads,
)
from examples.theatre.cases import CASES, catalogue, execute
from examples.theatre.reservations import Build, Command, Seat, transition
from scripts.retained_reports import engineering

REFERENCE = Path("evaluation/engineering/report.json")


@pytest.fixture
def report():
    return json.loads(REFERENCE.read_text())


@pytest.mark.parametrize("scenario", CASES, ids=lambda x: x.key)
def test_reservation_builds(scenario):
    failures = {
        Build.CANDIDATE: {"BOX-01", "BOX-02", "BOX-03"},
        Build.OWNER: {"BOX-02", "BOX-03"},
        Build.FIXED: set(),
    }
    for build, broken in failures.items():
        result = execute(scenario, build)
        assert result["passed"] == (scenario.key not in broken)
        assert len(result["trace"]) == len(scenario.commands)


def test_expires_only_on_matching_token_owner_and_deadline():
    original = Seat("Jo", "H2", 600)
    for who, hold, second in (("Jo", "H1", 604), ("Kai", "H2", 607), ("Jo", "H2", 599)):
        assert transition(
            original, Command(second, "Expire", who, hold), Build.FIXED
        ) == (original, "Ignored")
    assert transition(original, Command(600, "Expire", "Jo", "H2"), Build.FIXED) == (
        Seat(),
        "Released",
    )


def test_retrying_a_sale_cannot_return_a_ticket_to_someone_else():
    sold = Seat("Jo", "H1", sold=True)
    for who, token, status in (
        ("Jo", "H1", "Same ticket"),
        ("Kai", "H1", "Already sold"),
        ("Jo", "H2", "Already sold"),
    ):
        assert transition(sold, Command(900, "Confirm", who, token), Build.FIXED) == (
            sold,
            status,
        )


@pytest.mark.parametrize(
    "values",
    [
        (-1, "Reserve", "Jo", "H1"),
        (0, "Delete", "Jo", "H1"),
        (0, "Confirm", "", "H1"),
        (0, "Expire", "Jo", ""),
    ],
)
def test_invalid_command(values):
    with pytest.raises(ValueError):
        Command(*values)


def test_archive_matches_executable_scenarios_and_timings(report):
    assert report["theatre"] == catalogue()
    assert report["protocol"] == PROTOCOL
    validate_workloads(report["performance"])
    restart, worker, race, delay = (d["evidence"] for d in report["drills"])
    assert restart["lost_connection"] and restart["before"] == restart["recovered"]
    assert restart["after"]["ticket"] == "H1" and restart["after"]["events"] == 2
    assert worker["exit"] == 73 and worker["replay"] == "Same ticket"
    assert worker["committed"]["ticket"] == "H1"
    assert race["results"].count("Reserved") == 1
    assert race["results"].count("Unavailable") == 7
    assert race["final"]["ticket"] == f"R{race['results'].index('Reserved')}"
    assert delay["timeline"] == [
        {"delivered": version, "accepted": i == 0, "displayed": 3}
        for i, version in enumerate([3, 1, 3, 2])
    ]


def test_nearest_rank_and_throughput():
    assert summary(list(range(160, 0, -1)), 500_000) == {
        "p50": 80,
        "p95": 152,
        "p99": 159,
        "rate": 320,
    }


@pytest.mark.parametrize(
    "values,elapsed", [([], 1), ([0], 1), ([1], 0), ([False], 1), ([1.0], 1)]
)
def test_invalid_timings(values, elapsed):
    with pytest.raises(ValueError):
        summary(values, elapsed)


@pytest.mark.parametrize(
    "base,p95,rate,flag",
    [
        (6000, 7500, 700, True),
        (6000, 7500, 701, False),
        (500, 1999, 700, False),
        (7000, 8500, 700, False),
    ],
)
def test_all_thresholds_must_be_crossed(base, p95, rate, flag):
    assert (
        comparison({"p95": base, "rate": 1000}, {"p95": p95, "rate": rate})[
            "regression"
        ]
        is flag
    )


@pytest.mark.parametrize(
    "change", ["count", "samples", "p95", "control", "order", "omission"]
)
def test_reject_corrupt_timing_evidence(report, change):
    rows = report["performance"]
    item = rows[0]
    if change == "count":
        item["baseline"]["counts"]["Reserved"] -= 1
    elif change == "samples":
        item["repeat"]["samples_us"].pop()
    elif change == "p95":
        item["repeat"]["p95"] += 1
    elif change == "control":
        item["delayed"] = item["baseline"]
        item["delayed_delta"] = comparison(item["baseline"], item["delayed"])
    elif change == "order":
        rows.reverse()
    else:
        rows.pop()
    with pytest.raises(ValueError):
        validate_workloads(rows)


def test_refuse_non_drill_socket():
    with pytest.raises(ValueError, match="non-drill"):
        _restart_private({"host": "/tmp/other"})


def test_reference_cannot_be_overwritten(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "run", lambda: pytest.fail("Unexpected cluster creation"))
    for args in (
        [str(REFERENCE)],
        [str(tmp_path / "copy.json"), "--compare", str(tmp_path / "copy.json")],
    ):
        monkeypatch.setattr(sys, "argv", ["engineering", "--verify", *args])
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == 2


def test_external_comparison_and_strict_mode(report, tmp_path, monkeypatch):
    # Use the successful positive control as the repeat to simulate a regression.
    row = report["performance"][0]
    row.update(repeat=row["delayed"], repeat_delta=row["delayed_delta"])
    monkeypatch.setattr(cli, "run", lambda: report)
    target = tmp_path / "run.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "engineering",
            "--verify",
            str(target),
            "--compare",
            str(REFERENCE),
            "--strict",
        ],
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    observed = json.loads(target.read_text())
    assert observed["validation"] == {
        "status": "failed",
        "category": "strict timing alert",
    }
    with pytest.raises(ValueError):
        engineering(observed)
    assert observed["compared_to"] == report["recorded"]
    assert observed["performance"][0]["previous_delta"]["regression"]


def isolated_observations(monkeypatch, report):
    monkeypatch.setattr(cli, "cluster", lambda: nullcontext({}))
    db = SimpleNamespace(info=SimpleNamespace(server_version=report["postgres"]))
    monkeypatch.setattr(cli.psycopg, "connect", lambda **_: nullcontext(db))
    monkeypatch.setattr(cli, "run_drills", lambda _: deepcopy(report["drills"]))
    monkeypatch.setattr(cli, "measure", lambda _: deepcopy(report["performance"]))


def test_failed_fresh_measurements_are_saved_and_cannot_pass(
    report, tmp_path, monkeypatch, capsys
):
    original = REFERENCE.read_bytes()
    row = report["performance"][0]
    row["delayed"] = deepcopy(row["baseline"])
    row["delayed_delta"] = comparison(row["baseline"], row["delayed"])
    isolated_observations(monkeypatch, report)
    target = tmp_path / "fresh" / "failed.json"
    monkeypatch.setattr(sys, "argv", ["engineering", "--verify", str(target)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    saved = json.loads(target.read_text())
    assert saved["validation"] == {
        "status": "failed",
        "category": "injected slowdown not detected",
    }
    assert saved["performance"] == report["performance"]
    assert saved["drills"] == report["drills"]
    assert saved["protocol"] == PROTOCOL
    assert REFERENCE.read_bytes() == original
    assert capsys.readouterr().out == (
        "Engineering failed · injected slowdown not detected\n"
    )
    for status in ("failed", "pending"):
        saved["validation"]["status"] = status
        with pytest.raises(ValueError):
            engineering(saved)


def test_successful_run_contract_and_failed_run_exception_keep_observations(
    report, monkeypatch
):
    isolated_observations(monkeypatch, report)
    result = cli.run()
    assert set(result) == set(report)
    assert result["performance"] == report["performance"]

    def invalid(_):
        raise ValueError("private input")

    monkeypatch.setattr(cli, "validate_workloads", invalid)
    with pytest.raises(EngineeringFailure) as failed:
        cli.run()
    assert failed.value.report["performance"] == report["performance"]
    assert failed.value.report["validation"] == {
        "status": "failed",
        "category": "engineering validation failure",
    }
    assert str(failed.value) == "engineering validation failure"


@pytest.mark.parametrize("status", ["failed", "pending"])
@pytest.mark.parametrize("existing_output", [False, True])
def test_marked_comparison_reference_is_refused_before_any_run_or_write(
    report, tmp_path, monkeypatch, status, existing_output
):
    validate_workloads(report["performance"])
    report["validation"] = {"status": status, "category": "strict timing alert"}
    reference = tmp_path / "reference.json"
    original = json.dumps(report).encode()
    reference.write_bytes(original)
    output = tmp_path / "output.json"
    if existing_output:
        output.write_bytes(b"existing output")
    monkeypatch.setattr(cli, "run", lambda: pytest.fail("Unexpected fresh run"))
    monkeypatch.setattr(
        sys,
        "argv",
        ["engineering", "--verify", str(output), "--compare", str(reference)],
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert reference.read_bytes() == original
    if existing_output:
        assert output.read_bytes() == b"existing output"
    else:
        assert not output.exists()
