"""Verify the new collection offline, including disagreement and custody failures."""

import json
import shutil
from itertools import product

import pytest

from assurance.advice.protocol import schedule as prior
from assurance.blind import archive, collection, design, regressions, scoring
from assurance.research.archive import read
from assurance.research.collect import encode
from assurance.research.design import MODELS, checksum


def test_public_record_has_every_attempt(monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("Offline verification attempted a model call")

    monkeypatch.setattr(collection.collect, "call", offline)
    report = archive.verify()
    assert report["prompts"] == 54
    assert [p["model"] for p in report["panels"]] == list(MODELS)
    for panel in report["panels"]:
        assert sum(g["n"] for g in panel["groups"]) == 54
        assert sum(g["invalid"] for g in panel["groups"]) == panel["actions"].count(
            None
        )
        assert sum(g["exact"] for g in panel["groups"]) == sum(panel["exact"])
        for group in panel["groups"]:
            assert group["nonPassing"] == 12
            assert group["passing"] == group["defective"] == 6
            assert 0 <= group["escapedDefects"] <= group["falseApprovals"] <= 12
    assert [r["result"] for r in report["regressions"]] == [
        "invalid",
        "invalid",
        "missed target",
        "detected",
    ]


def test_inputs_exclude_answers_versions_and_pilot_prompts():
    prompts = read(archive.ROOT / "prompts.json")
    sheet = read(archive.ROOT / "answers.json")
    assert len(set(prompts)) == 54
    assert set(prompts).isdisjoint(q["prompt"] for q in prior())
    assert (prompts, sheet["answers"]) == design.schedule(sheet["seed"])
    assert {
        (k["family"], k["version"], k["answer"]["action"]) for k in sheet["answers"]
    } == set(product(design.RULES, design.VERSIONS, design.ACTIONS))
    for prompt, key in zip(prompts, sheet["answers"], strict=True):
        data = json.loads(prompt.splitlines()[-1])
        assert key["answer"]["cite"] == data["id"]
        assert set(data).isdisjoint(
            {"action", "expected", "answer", "family", "version", "target", "seed"}
        )
        assert sheet["seed"] not in prompt
        assert all(version not in prompt for version in design.VERSIONS)


def test_register_before_draw_and_never_replace_panel(tmp_path, monkeypatch):
    folder = tmp_path / "replica"

    def draw(length):
        assert length == 16 and (folder / "registration.json").exists()
        return "abcd" * 8

    monkeypatch.setattr(collection.secrets, "token_hex", draw)
    collection.register(folder)
    assert read(folder / "prompts.json") != read(archive.ROOT / "prompts.json")
    with pytest.raises(FileExistsError):
        collection.register(folder)
    with pytest.raises(ValueError, match="port"):
        collection.run(folder, 0)


@pytest.mark.parametrize(
    "file",
    [
        "registration.json",
        "prompts.json",
        "answers.json",
        "local-1.json",
        "local-2.json",
        "commitment.json",
        "start.json",
    ],
)
def test_changed_bytes_do_not_replay(tmp_path, file):
    folder = shutil.copytree(archive.ROOT, tmp_path / "copy")
    path = folder / file
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="mismatch"):
        archive.verify(folder)


@pytest.mark.parametrize(
    "mutation", ["prompt", "timing", "drop", "identity", "model", "duration"]
)
def test_rehashed_transcripts_must_still_match_design(tmp_path, mutation):
    folder = shutil.copytree(archive.ROOT, tmp_path / "copy")
    file = "local-2.json"
    raw = read(folder / file)
    row = raw["replies"][0]
    if mutation == "prompt":
        row["prompt"] = "0" * 64
    elif mutation == "timing":
        row["received"] = read(folder / "registration.json")["registered"]
    elif mutation == "drop":
        raw["replies"].pop()
    elif mutation == "identity":
        raw["model"] = MODELS[0]
    elif mutation == "model":
        file = "start.json"
        raw = read(folder / file)
        raw["models"][MODELS[1]] = "bad"
    else:
        row["elapsed"] = True
    (folder / file).write_bytes(encode(raw))
    seal = read(folder / "seal.json")
    seal["hashes"][file] = checksum(encode(raw))
    (folder / "seal.json").write_bytes(encode(seal))
    with pytest.raises(ValueError):
        archive.verify(folder)


def reply(raw):
    return {"done": True, "reason": "stop", "response": raw}


@pytest.mark.parametrize(
    "raw",
    [
        '{"action":"PASS","cite":"X","expected":true}',
        '{"action":"PASS","cite":"X","expected":21,"expected":22}',
        '{"action":"HOLD","cite":"X","expected":1.0}',
        '{"action":"HOLD","cite":"X","expected":1,"extra":1}',
        '{"action":"SKIP","cite":"X","expected":1}',
        "[]",
        "",
        "x" * 2049,
        "bad json",
    ],
)
def test_unusable_replies_count_as_invalid(raw):
    assert scoring.parse(reply(raw)) is None


def test_false_approval_has_a_wider_denominator_than_escaped_defect():
    def response(action):
        return {"action": action, "cite": "X", "expected": 11}

    keys = [
        {"version": design.VERSIONS[0], "answer": response(k)}
        for k in ("HOLD", "ABSTAIN", "PASS", "PASS", "HOLD", "ABSTAIN")
    ]
    replies = [
        reply(json.dumps(response(a)))
        for a in ("PASS", "PASS", "HOLD", "ABSTAIN", "PASS", "ABSTAIN")
    ]
    replies[4]["reason"] = "length"
    result = scoring.score(keys, replies)["groups"][0]
    assert result == {
        "version": design.VERSIONS[0],
        "n": 6,
        "exact": 1,
        "invalid": 1,
        "abstentions": 2,
        "falseApprovals": 2,
        "nonPassing": 4,
        "falseRejections": 1,
        "passing": 2,
        "escapedDefects": 1,
        "defective": 2,
    }


@pytest.mark.parametrize(
    ("amount", "checks", "fault", "expected"),
    [
        (50000, {"count": 1}, "duplicate", "detected"),
        (50001, {"count": 1, "retry": 200}, "duplicate", "missed target"),
        (50000, {"retry": 200}, "duplicate", "missed target"),
        (50000, {"retry": 200}, "rejection", "missed target"),
        (50001, {"retry": 200}, "rejection", "detected"),
        (99999, {"closing": 0}, "duplicate", "wrong expectation"),
        (1, {"unknown": 1}, "duplicate", "invalid"),
        (True, {"retry": 200}, "rejection", "invalid"),
        (1, {"count": True}, "duplicate", "invalid"),
    ],
)
def test_independent_target_check(amount, checks, fault, expected):
    assert (
        regressions.independent(json.dumps({"amount": amount, "expect": checks}), fault)
        == expected
    )


def test_replay_catches_silent_wrong_repair(monkeypatch):
    original = regressions.repaired.settle

    def broken(account, order, timeout):
        original(account, order, timeout)
        account["debits"] = ["other-account"]

    monkeypatch.setattr(regressions.repaired, "settle", broken)
    with pytest.raises(ValueError, match="Repair"):
        regressions.independent('{"amount":50000,"expect":{"count":1}}', "duplicate")
