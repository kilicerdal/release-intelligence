"""A passing runner cannot set the scope of the decision that judges it."""

import json
from copy import deepcopy

import pytest

from assurance import registry, replay, showcase
from assurance.proofs import Proof
from intelligence import evaluate


@pytest.fixture
def clean():
    return deepcopy(showcase.fixture("repaired"))


def review(data):
    return evaluate(data, data["revision"], archived=True)


def test_independent_obligations_precede_collection(monkeypatch):
    monkeypatch.setattr(replay, "CASES", [c for c in replay.CASES if c[0] != "high"])
    data, files = replay.prepare("stable")
    result = review(data)
    assert len(data["tests"]) == 7 and result["green"]
    assert result["status"] == "Needs review"
    assert result["rows"][0]["missing"] == list(showcase.HIGH)
    assert json.loads(files["registry.json"]) == registry.manifest()
    assert replay.rules([]) == replay.rules(data["tests"])


def test_relabelled_timeout_cannot_replace_high_payments(monkeypatch):
    exercise = replay.exercise

    def replace(client, scenario, cents):
        if scenario != "high":
            return exercise(client, scenario, cents)
        proof = exercise(client, "timeout", 2500)["proof"]
        return Proof.model_validate({**proof, "name": f"high_{cents}"}).result()

    monkeypatch.setattr(replay, "exercise", replace)
    data, _ = replay.prepare("stable")
    result = review(data)
    assert len(data["tests"]) == 10 and result["green"]
    assert result["status"] == "Needs review"
    assert result["rows"][0]["missing"] == list(showcase.HIGH)


@pytest.mark.parametrize("name", registry.INDEX)
def test_every_required_case_matters(clean, name):
    clean["tests"] = [t for t in clean["tests"] if t["name"] != name]
    verdict = review(clean)
    assert verdict["green"] and verdict["status"] == "Needs review"
    assert any(name in row["missing"] for row in verdict["rows"])


@pytest.mark.parametrize(
    "fault",
    [
        "links",
        "requirement",
        "scope",
        "registry",
        "collector",
        "duplicate",
        "extra",
        "rename",
        "scenario",
        "amount",
        "proof",
        "assertion",
        "behavior",
        "sequence",
        "target",
        "origin",
        "requirements",
        "blank",
        "policy",
        "calls",
    ],
)
def test_no_incorrect_ready(clean, fault):
    first = clean["tests"][0]
    if fault == "links":
        clean["requirements"][0][-1].clear()
    if fault == "requirement":
        first["requirement"] = "SET-101"
    if fault == "scope":
        clean["impact"]["affected"].remove("SET-104")
    if fault == "registry":
        clean["registry"]["cases"][0]["balance"] = 123
    if fault == "collector":
        clean["collector"] = "replay-2"
    if fault == "duplicate":
        clean["tests"].append(first)
    if fault == "extra":
        clean["tests"].append({**first, "name": "bonus"})
    if fault == "rename":
        first["name"] = "small"
    if fault == "scenario":
        first["proof"]["scenario"] = "high"
    if fault == "amount":
        showcase.change(clean, "boundary")
    if fault == "proof":
        first["proof"]["amount"] = True
    if fault == "assertion":
        first["assertions"][0]["expected"] = 0
    if fault == "behavior":
        first["expectedCalls"] = []
    if fault == "sequence":
        first["sequence"] = False
    if fault == "target":
        first["calls"][0]["target"] = 3
    if fault == "origin":
        first["proof"]["origin"] = "declared"
    if fault == "requirements":
        clean["requirements"].pop(0)
    if fault == "blank":
        del clean["registry"]
    if fault == "policy":
        clean["assurance"] = False
    if fault == "calls":
        first["proof"]["calls"][0]["timeout"] = False
    assert review(clean)["status"] != "Ready"


def test_non_circular_expected_behavior(clean, monkeypatch):
    # Even if the proof calculator adopts the defect's business rule.
    monkeypatch.setattr("assurance.proofs.OPENING", 100001)
    test = clean["tests"][0]
    clean["tests"][0] = Proof.model_validate(
        {**test["proof"], "balance": 97501}
    ).result()
    assert clean["tests"][0]["supported"]
    assert review(clean)["status"] == "Needs review"


def test_real_repair_survives_reordering_and_round_trip(clean):
    clean["tests"].reverse()
    assert review(json.loads(json.dumps(clean)))["status"] == "Ready"
    assert [len(review(showcase.fixture(k))["failures"]) for k in replay.PROVIDERS] == [
        6,
        3,
        0,
    ]
    assert json.loads(showcase.REPORT.read_bytes()) == showcase.verify()


@pytest.mark.parametrize("time", [None, "", "not-a-time", "2026-01-01", False])
def test_live_assertion_collection_needs_a_valid_clock(clean, time):
    if time is None:
        clean.pop("ended")
    else:
        clean["ended"] = time
    assert evaluate(clean, clean["revision"])["status"] == "Insufficient evidence"


def test_missing_metadata_cannot_switch_to_a_weaker_policy(clean):
    showcase.change(clean, "weak")
    for name in ["assurance", "variant", "registry"]:
        del clean[name]
    assert review(clean)["status"] == "Insufficient evidence"
    del clean["collector"]
    assert review(clean)["status"] == "Insufficient evidence"


def test_every_affected_key_must_exist(clean):
    clean["impact"]["affected"].append("PAY-999")
    assert review(clean)["status"] == "Insufficient evidence"


@pytest.mark.parametrize("field", ["source", "origin"])
def test_replay_provenance_must_be_explicit(clean, field):
    clean["tests"][0]["proof"].pop(field)
    assert review(clean)["status"] == "Needs review"


@pytest.mark.parametrize("project", ["northstar", "recovery", "java-payments"])
def test_other_suites_cannot_replace_protected_review_heads(tmp_path, project):
    from analysis_engine import ROOT
    from artifacts import store_run
    from onboarding import prepare

    config = json.loads((ROOT / "examples/parcel/project.json").read_bytes())
    config.update(project=project, repo="northstar/transactions", number=185)
    path = tmp_path / "project.json"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="Reserved project"):
        prepare(path, tmp_path / "ignored.xml")
    with pytest.raises(ValueError, match="Reserved project"):
        store_run({"custom": config, "collector": "pytest"}, {}, project, "foreign")
