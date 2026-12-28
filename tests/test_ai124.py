"""Blind arithmetic, machine-checkable diagnoses, and executable probe controls."""

import json
import shutil
from collections import Counter
from copy import deepcopy

import pytest

from assurance.adjudication import protocol as local
from assurance.blindfirst import (
    DATA,
    archive,
    experiment,
    protocol,
    replication,
    scoring,
)
from assurance.challenge import design
from assurance.research.archive import read
from assurance.research.collect import encode

PANELS = [DATA, replication.FOLDER]


def test_both_panels_replay_without_inference(monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError("Network access in offline replay")

    monkeypatch.setattr(protocol.httpx, "Client", offline)
    pilot, follow = [archive.verify(p) for p in PANELS]
    prior = pilot["previous"]
    assert prior == follow["previous"]
    assert prior["differences"] == []
    assert (
        prior["policies"]["rules"]
        == prior["policies"]["hybrid"]
        == {
            "approved": 16,
            "supported": 16,
            "unsafe": 0,
            "unnecessary": 0,
            "referred": 32,
        }
    )
    assert prior["policies"]["model"]["unsafe"] == 18
    assert pilot["fresh"]["invalidBlind"] == pilot["fresh"]["invalidReview"] == 24
    assert pilot["fresh"]["policies"]["hybrid"]["unnecessary"] == 8
    for phase in ["blind", "review"]:
        turns = read(DATA / f"{phase}-replies.json")
        assert all(
            "id" in json.loads(t["response"])
            and "cite" not in json.loads(t["response"])
            for t in turns
        )
    fresh = follow["fresh"]
    assert fresh["invalidBlind"] == fresh["invalidReview"] == 0
    assert fresh["exact"] == fresh["explained"] == 3
    assert fresh["diagnosed"] == 4 and fresh["shared"] == 2
    assert all(r["action"] == "HOLD" for r in fresh["rows"])
    edits = [r["test"] for r in fresh["rows"] if r["test"]["suggested"]]
    assert len(edits) == fresh["validInputs"] == 23
    assert sum(e["suggested"]["detects"] for e in edits) == 19
    assert all(e["prediction"] != e["suggested"]["correct"] for e in edits)
    assert fresh["useful"] == fresh["newDetection"] == 0 and fresh["nearest"] == 24
    for report in (pilot, follow):
        group = report["fresh"]
        assert group["n"] == 24
        assert group["policies"]["rules"]["supported"] == 8
        assert group["policies"]["hybrid"]["unsafe"] == 0
        assert group["nearest"] <= group["sweep"] == 24
        assert all(r["rules"] == r["clean"] for r in group["rows"])
        assert sum(r["test"]["useful"] for r in group["rows"]) == group["useful"]


def test_schedule_blinding_and_strict_key_example():
    old = experiment.previous()
    sets = [old]
    for folder in PANELS:
        cases = read(folder / "cases.json")["cases"]
        sets.append(cases)
        for family in experiment.SPECS:
            assert Counter(c["arm"] for c in cases if c["family"] == family) == Counter(
                experiment.ARMS
            )
        blinds = read(folder / "blind-prompts.json")
        reviews = read(folder / "review-prompts.json")
        replies = read(folder / "blind-replies.json")
        for row, prompt, review, turn in zip(
            cases, blinds, reviews, replies, strict=True
        ):
            fields = json.loads(prompt.splitlines()[-1])
            assert fields == {"id": row["id"], "inputs": row["inputs"]}
            assert all(
                word not in prompt
                for word in (
                    "observed",
                    "asserted",
                    "program",
                    "test",
                    "expected",
                    "earlier",
                    "shared",
                )
            )
            assert (
                prompt.replace("\n" + prompt.splitlines()[-2], "", 1)
                == experiment.blind_prompt(row)
                if folder == replication.FOLDER
                else prompt == experiment.blind_prompt(row)
            )
            first = experiment.parse(turn, row["id"], first=True)
            assert json.loads(review.splitlines()[-1]) == {
                "id": row["id"],
                "inputs": row["inputs"],
                "program": row["observed"],
                "test": row["asserted"],
                "earlier": first["amount"] if first else None,
            }
    all_cases = [r for group in sets for r in group]
    assert len(experiment.occupied(all_cases)) == len(all_cases) == 96
    assert len({r["id"] for r in all_cases}) == 96


def test_rules_use_no_model_no_labels_and_no_reference_code(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Baseline accessed reference or model")

    monkeypatch.setattr(design, "execute", forbidden)
    monkeypatch.setattr(experiment, "parse", forbidden)
    for row in experiment.previous():
        exposed = {k: row[k] for k in ["observed", "asserted", "inputs", "family"]}
        assert scoring.arithmetic(exposed) == (row["arm"] == "correct")


@pytest.mark.parametrize(
    "family,inputs,result",
    [
        ("Utilities", {"units": 50}, 0),
        ("Utilities", {"units": 51}, 1),
        ("Utilities", {"units": 151}, 50),
        ("Parking", {"minutes": 15}, 0),
        ("Parking", {"minutes": 16}, 1),
        ("Parking", {"minutes": 31}, 2),
        ("Late fees", {"due": 5, "returned": 9, "closed": 8}, 1),
        ("Promotion", {"prices": [90, 50, 100, 220, 280, 300]}, 270),
    ],
)
def test_hand_checked_explanation_components(family, inputs, result):
    assert scoring.witness(family, inputs) == result


def reply(**fields):
    return {"done": True, "reason": "stop", "response": json.dumps(fields)}


@pytest.mark.parametrize(
    "change",
    [
        {"cite": "A99999"},
        {"witness": False},
        {"amount": True},
        {"amount": 10.0},
        {"witness": -1},
        {"amount": 1_000_001},
        {"extra": "invalid"},
    ],
)
def test_key_violations_do_not_become_advice(change):
    obj = {"cite": "B10000", "amount": 1, "witness": 5, **change}
    assert experiment.parse(reply(**obj), "B10000", first=True) is None


def test_labeled_response_requires_exact_contract():
    valid = reply(cite="B23456", amount=254, witness=4)
    for invalid in [
        reply(id="B23456", amount=254, witness=4),
        {**valid, "done": False},
        {**valid, "reason": "length"},
        {
            **valid,
            "response": '{"cite":"B23456","amount":254,"witness":4,"amount":254}',
        },
        {**valid, "response": '{"cite":"B23456","amount":254,"witness":4} extra text'},
    ]:
        assert experiment.parse(invalid, "B23456", first=True) is None
    assert experiment.parse(valid, "B23456", first=True)["amount"] == 254


def test_diagnostics_can_divert_never_promote_an_approval():
    row = {
        "id": "B11111",
        "family": "Utilities",
        "inputs": {"units": 51},
        "arm": "shared",
        "observed": 357,
        "asserted": 357,
        "expected": 361,
    }
    blind = reply(cite=row["id"], amount=357, witness=0)
    review = reply(
        cite=row["id"], action="PASS", fault="NEITHER", value=53, expected=383
    )
    result = scoring.trial(row, blind, review, set())
    assert result["model"] and not result["hybrid"] and not result["rules"]
    assert not result["explained"] and not result["diagnosed"]
    assert result["test"]["useful"] and result["test"]["differentTest"]
    assert result["test"]["nearest"]["value"] == 52
    clean = {**row, "arm": "correct", "observed": 361, "asserted": 361}
    assert not scoring.trial(clean, blind, review, set())["hybrid"]
    assert not scoring.trial(
        clean,
        reply(cite=row["id"], amount=361, witness=1),
        reply(cite=row["id"], action="HOLD", fault="BOTH", value=53, expected=383),
        set(),
    )["hybrid"]


def test_proposed_input_must_be_distinct_bounded_and_executable():
    row = {"family": "Parking", "inputs": {"minutes": 31, "rate": 30}}
    excluded = {experiment.key("Parking", {"minutes": 35, "rate": 30})}
    for invalid in [True, 0, 151, 31, 35, "33", [1]]:
        assert scoring.execute_probe(row, invalid, excluded) is None
    for value, answer, detected in [(30, 30, False), (32, 60, True), (32, 61, False)]:
        trial = scoring.probes(row, {"value": value, "expected": answer}, excluded)
        assert trial["useful"] is detected
    basket = {"family": "Promotion", "inputs": {"prices": [30, 40, 50, 60, 70, 80]}}
    saved = deepcopy(basket)
    assert scoring.execute_probe(basket, 40, set()) is None
    assert scoring.execute_probe(basket, 55, set())["detects"]
    assert basket == saved


@pytest.mark.parametrize(
    "target",
    ["blind-prompts", "review-prompts", "checkpoint", "cases", "report", "seal"],
)
def test_changed_files_invalidate_saved_claims(tmp_path, target):
    copy = tmp_path / "copy"
    shutil.copytree(replication.FOLDER, copy)
    path = copy / f"{target}.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        archive.verify(copy)


@pytest.mark.parametrize(
    "change",
    ["missing", "duplicate", "out-of-order", "before-checkpoint", "other-prompt"],
)
def test_resealed_mismatches_cannot_improve_the_score(tmp_path, change):
    copy = tmp_path / "other"
    shutil.copytree(replication.FOLDER, copy)
    path = copy / "review-replies.json"
    turns = read(path)
    if change == "missing":
        turns.pop()
    elif change == "duplicate":
        turns.append(turns[0])
    elif change == "out-of-order":
        turns[0], turns[1] = turns[1], turns[0]
    elif change == "before-checkpoint":
        turns[0]["started"] = read(copy / "start.json")["time"]
    elif change == "other-prompt":
        turns[0]["prompt"] = "0" * 64
    path.write_bytes(encode(turns))
    seal = copy / "seal.json"
    closed = read(seal)
    closed["inputs"] = local.hashes(copy, *protocol.END)
    seal.write_bytes(encode(closed))
    with pytest.raises(ValueError):
        archive.inspect_trial(copy)


@pytest.mark.parametrize("recipe", [protocol, replication])
def test_bad_port_rejected_before_creating_files(tmp_path, recipe):
    folder = tmp_path / "blocked"
    with pytest.raises(ValueError):
        recipe.run(folder, port=1)
    assert not folder.exists()
