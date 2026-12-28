"""Saved database receipts stay inspectable with only Python and local files."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts import check_review as check

EXAMPLES = Path(__file__).resolve().parents[1] / "evaluation"
TRIAL = EXAMPLES / "v12.6/postgres.json"
DECISION = EXAMPLES / "v12.4/review.json"
OMISSION = EXAMPLES / "v12.6/omitted.json"


def seal(report):
    report.pop("checksum", None)
    report["checksum"] = hashlib.sha256(check.canonical(report)).hexdigest()
    return check.canonical(report)


def test_frozen_postgres_report(capsys):
    assert check.main([str(TRIAL), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["verification"] == "VERIFIED"
    assert result["trialsVerified"] == result["waitsObserved"] == 12
    assert result["candidateViolations"] == 4
    assert result["guardMatches"] == 6
    assert result["focus"] == {"portalRequest": 4001, "firstWriter": "Portal"}
    assert result["checksum"] == json.loads(TRIAL.read_bytes())["checksum"]


def test_initial_report_uses_limited_mode(tmp_path, capsys):
    old = json.loads(TRIAL.read_bytes())
    del old["focus"], old["checksum"]
    old["format"] = "ri-refund-race-1"
    path = tmp_path / "earlier.json"
    path.write_bytes(check.canonical(old))
    assert check.main([str(path), "--json"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["verification"] == "LIMITED"
    assert result["focus"] is None and result["checksum"] is None
    assert result["trialsVerified"] == 12
    old["trials"][-1]["waitObserved"] = False
    path.write_bytes(check.canonical(old))
    assert check.main([str(path)]) == 1


@pytest.mark.parametrize("trial", range(12))
@pytest.mark.parametrize("change", ["wait", "posting", "balance"])
def test_even_resealed_evidence_must_match_every_trial(trial, change):
    report = json.loads(TRIAL.read_bytes())
    row = report["trials"][trial]
    if change == "wait":
        row["waitObserved"] = False
    elif change == "posting":
        row["attempts"][1]["posted"] += 1
        row["attempts"][1]["balance"] -= 1
        row["total"] += 1
        row["remaining"] -= 1
    else:
        row["attempts"][0]["balance"] += 1
    with pytest.raises(ValueError):
        check.verify(seal(report))


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(sessions=1),
        lambda d: d.update(isolation="SERIALIZABLE"),
        lambda d: d.update(limit=11000),
        lambda d: d.update(extra=1),
        lambda d: d["focus"].update(extra=True),
        lambda d: d["focus"].update(firstWriter="Client"),
        lambda d: d["focus"].update(portalRequest=4002),
        lambda d: d["trials"].pop(),
        lambda d: d["trials"].reverse(),
        lambda d: d["trials"].__setitem__(2, d["trials"][0]),
        lambda d: d["trials"][2].update(waitObserved=1),
        lambda d: d["trials"][1].update(secondUpdateMicros=-1),
        lambda d: d["trials"][1].update(secondUpdateMicros=True),
        lambda d: d["trials"][5].update(secondUpdateMicros=2**53),
        lambda d: d["trials"][0].update(policy="guarded"),
        lambda d: d["trials"][6].update(remaining=False),
        lambda d: d["trials"][6]["attempts"].reverse(),
        lambda d: d["trials"][6]["attempts"][1].update(opening=4000),
        lambda d: d["trials"][3]["attempts"][1].update(posted=False),
        lambda d: d["trials"][11].update(expected=[6000]),
    ],
)
def test_invalid_structure_types_and_matrix_changes(change):
    report = json.loads(TRIAL.read_bytes())
    change(report)
    with pytest.raises(ValueError):
        check.verify(seal(report))


def test_changed_focus_and_time_require_a_new_checksum():
    original = TRIAL.read_bytes()
    altered = [
        original.replace(b'"Portal"', b'"Wallet"', 1),
        original.replace(b'4001,\n    "firstWriter"', b'4000,\n    "firstWriter"'),
        original.replace(b'"sessions":', b'"sess\\u0069ons": 2,"sessions":', 1),
        original.replace(b"-1000", b"-1e3", 1),
        original.replace(b'"remaining": 0', b'"remaining": -0', 1),
    ]
    doc = json.loads(original)
    doc["trials"][4]["secondUpdateMicros"] += 1
    altered.append(check.canonical(doc))
    for sample in altered:
        assert sample != original
        with pytest.raises(ValueError):
            check.verify(sample)


def test_compare_decisions_and_reject_unrelated_or_invalid_files(capsys, tmp_path):
    assert check.main([str(OMISSION), "--compare", str(DECISION), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["changes"] == {
        "comparison": ["SEPARATE_ORDERS", "SAME_ORDER"],
        "exposurePercent": [100, 5],
        "totalCredits": ["OMITTED", "FAIL"],
    }
    assert check.main([str(TRIAL), "--compare", str(DECISION)]) == 1
    assert "two database reports" in capsys.readouterr().err
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert check.main([str(TRIAL), "--compare", str(bad)]) == 1


def test_times_are_distinct_from_substantive_evidence(tmp_path, capsys):
    altered = json.loads(TRIAL.read_bytes())
    altered["trials"][8]["secondUpdateMicros"] += 1
    second = tmp_path / "second.json"
    second.write_bytes(seal(altered))
    assert check.main([str(TRIAL), "--compare", str(second), "--json"]) == 0
    diff = json.loads(capsys.readouterr().out)
    assert diff["changes"] == {}
    assert diff["changedTimingTrials"] == [9]
    altered["focus"]["firstWriter"] = "Wallet"
    second.write_bytes(seal(altered))
    assert check.main([str(TRIAL), "--compare", str(second)]) == 0
    out = capsys.readouterr().out
    assert "1/12 recorded update times differ" in out and "focus" in out
    assert check.main([str(TRIAL)]) == 0
    assert "12/12 saved PostgreSQL trials" in capsys.readouterr().out
