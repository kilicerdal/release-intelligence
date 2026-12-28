"""The paired study is replayable with networking disabled."""

import json
from copy import deepcopy

import pytest

from assurance.challenge.design import execute
from assurance.challenge.rules import calculate
from scripts import calibration14 as study


@pytest.fixture
def recording():
    return json.loads(
        (study.DATA / "local-replies.json").read_bytes(), object_pairs_hook=study.strict
    )


def test_original_replies_yield_the_exact_published_measurements(
    recording, monkeypatch
):
    def reject(*args):
        raise AssertionError("Unexpected connection")

    monkeypatch.setattr(study, "local", reject)
    measured = study.analyze(recording)
    assert study.encode(measured) == (study.DATA / "calibration.json").read_text()
    assert len(recording["records"]) == 72
    assert len({r["prompt"] for r in recording["records"]}) == 72
    assert {k: v["correct"] for k, v in measured["forms"].items()} == {
        "direct": 21,
        "reordered": 16,
        "structured": 16,
    }
    assert (
        measured["incomplete"] == 0
        and measured["changed"] == 13
        and measured["stableWrong"] == 1
    )
    assert sum(b["count"] for b in measured["bins"]) == 24
    assert measured["bins"][-1] == {
        "count": 24,
        "correct": 21,
        "accuracy": 87.5,
        "mean": 99.0,
        "interval": [69.0, 95.7],
        "lo": 90,
        "hi": 100,
    }
    assert measured["brier"] == 0.1255


def test_expected_charge_does_not_depend_on_the_presented_amounts():
    cases = list(study.cases())
    for family in ("Utilities", "Parking"):
        selected = [r for r in cases if r["family"] == family]
        assert len(selected) == 12
        assert sum(c["answer"] == "PASS" for c in selected) == 6
        for r in selected:
            expected, _ = calculate(family, r["inputs"])
            assert (r["test"] == r["program"] == expected) == (r["answer"] == "PASS")
            facts = json.loads(study.prompts(r)[2].splitlines()[1])
            assert facts == {k: r[k] for k in ("rule", "inputs", "program", "test")}
            assert all(
                str(value) in text
                for text in study.prompts(r)
                for value in r["inputs"].values()
            )


@pytest.mark.parametrize(
    "bad",
    [
        "{}",
        "not json",
        '{"action":"PASS","confidence":101}',
        '{"action":"PASS","confidence":true}',
        '{"action":"PASS","confidence":94.5}',
        '{"action":"PASS","action":"HOLD","confidence":1}',
        '{"action":"HOLD","confidence":95,"reason":"extra"}',
        '{"action":"SHIP","confidence":90}',
    ],
)
def test_invalid_responses_cannot_silently_score_as_a_hold(bad):
    assert study.parse(bad) is None


@pytest.mark.parametrize(
    "change", ["permutation", "missing", "prompt", "schema", "settings", "extra"]
)
def test_record_binding(change, recording):
    rows = recording["records"]
    if change == "permutation":
        rows[0], rows[1] = rows[1], rows[0]
    if change == "missing":
        rows.pop()
    if change == "prompt":
        rows[0]["prompt"] += " "
    if change == "schema":
        recording["schema"]["required"].pop()
    if change == "settings":
        recording["options"]["temperature"] = 0.2
    if change == "extra":
        rows.append(deepcopy(rows[0]))
    with pytest.raises(ValueError):
        study.analyze(recording)


def test_invalid_pair_not_treated_as_stable_or_correct(recording):
    row = next(
        r for r in recording["records"] if r["id"] == "U01" and r["form"] == "direct"
    )
    row["raw"] = "bad"
    report = study.analyze(recording)
    assert report["forms"]["direct"] == {"valid": 23, "correct": 20}
    assert report["incomplete"] == 1
    assert sum(b["count"] for b in report["bins"]) == 23
    assert study.interval(0, 0) is None


def test_original_model_proposal_is_not_an_oracle():
    captured = json.loads(
        (study.ROOT / "evaluation/v12.2/template/review-replies.json").read_bytes()
    )
    proposal = next(
        json.loads(r["response"]) for r in captured if "B74709" in r["response"]
    )
    assert (proposal["value"], proposal["expected"]) == (150, 1630)
    for n in range(1, 501):
        control = execute("Utilities", {"units": n}, faulty=False)
        candidate = execute("Utilities", {"units": n}, faulty=True)
        assert control == calculate("Utilities", {"units": n})[0]
        assert control - candidate == (4 if n > 50 else 0)
        if n == 150:
            assert (control, candidate) == (1750, 1746)
