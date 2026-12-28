import json
from copy import deepcopy
from itertools import count

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from access import Identity
from assurance import reviewer_study as study
from assurance import showcase_api as api
from server import app


def test_every_task_crosses_both_conditions_early_and_late():
    study.verify()
    for i in range(len(study.TASKS)):
        assert {
            (pos < 5, arm)
            for slot in range(4)
            for pos, (key, arm) in enumerate(study.schedule(slot))
            if key == i
        } == {(False, False), (True, False), (True, True), (False, True)}
        raw = study.evidence(i, False)
        assisted = study.evidence(i, True)
        assert raw.pop("summary") is None
        assert assisted.pop("summary")["verdict"] == study.TASKS[i].verdict
        assert raw == assisted


def test_consent_withdrawal_and_private_results(tmp_path):
    assert study.analyze([])["assisted"]["accuracy"] is None

    def play(slot, answers):
        it = iter(answers)
        study.conduct(
            slot,
            tmp_path,
            ask=lambda _: next(it),
            clock=lambda: next(ticks),
            display=lambda *args: None,
        )

    ticks = count()
    play(0, ["NO"])
    play(0, ["I AGREE", "1", "Q"])
    assert not list(tmp_path.iterdir())
    for slot in range(4):
        play(slot, ["I AGREE", "invalid"] + ["1"] * 10)
    with pytest.raises(ValueError, match="sealed"):
        play(0, ["I AGREE"])
    records = [json.loads(f.read_text()) for f in sorted(tmp_path.iterdir())]
    assert len(records) == 4
    summary = study.analyze(records)
    assert summary["raw"] == summary["assisted"]
    assert summary["raw"]["correct"] == 4 and summary["raw"]["false_approvals"] == 16
    assert (
        summary["raw"]["missed_defects"] == 8
        and summary["mean_paired_accuracy_change"] == 0
    )
    assert "participant" not in summary
    for invalid in (
        "consent",
        "missing",
        "repeat",
        "choice",
        "timing",
        "order",
        "protocol",
    ):
        bad = deepcopy(records)
        r = bad[0]
        if invalid == "consent":
            r["consent"] = False
        if invalid == "missing":
            r["responses"].pop()
        if invalid == "repeat":
            bad.append(r)
        if invalid == "choice":
            r["responses"][0]["answer"] = "Pass"
        if invalid == "timing":
            r["responses"][0]["seconds"] = float("nan")
        if invalid == "order":
            r["responses"].reverse()
        if invalid == "protocol":
            r["protocol"] = "other"
        with pytest.raises(ValueError):
            study.analyze(bad)


def test_three_first_answers_never_expose_the_key(monkeypatch):
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    with TestClient(app) as client:
        current = client.post("/showcase/practice").json()
        for index in range(3):
            assert current["round"] == index + 1
            assert current["packet"]["summary"] is None
            assert set(current) == {"packet", "ticket", "round", "correct"}
            assert not {"expected", "verdict", "reason"} & current["packet"].keys()
            vote = {"choice": "Ready", "ticket": current["ticket"]}
            assert (
                client.post(
                    "/showcase/vote", json={**vote, "expected": "Ready"}
                ).status_code
                == 422
            )
            reply = client.post("/showcase/vote", json=vote).json()
            assert reply["correct"] == current["correct"] + int(
                reply["expected"] == "Ready"
            )
            assert client.post("/showcase/vote", json=vote).status_code == 409
            current = reply["following"]
        assert current is None


def test_private_round_and_timeout(monkeypatch):
    ticket = api.deal("reviewer", [1])["ticket"]
    vote = api.Vote(ticket=ticket, choice="Ready")
    with pytest.raises(HTTPException):
        api.vote(vote, Identity(user="different"))
    monkeypatch.setattr(api, "monotonic", lambda: 1e30)
    with pytest.raises(HTTPException):
        api.vote(vote, Identity(user="reviewer"))


def test_trace_is_bounded_and_accepts_only_known_inputs(monkeypatch):
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    with TestClient(app) as client:
        data = {"interaction": "a" * 32, "variant": "stable"}
        assert (
            client.post(
                "/showcase/trace", json={**data, "variant": "other"}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/showcase/trace", json={**data, "interaction": " "}
            ).status_code
            == 422
        )
        assert (
            client.post("/showcase/trace", json={**data, "source": "text"}).status_code
            == 422
        )
        with api.capacity, api.capacity:
            assert client.post("/showcase/trace", json=data).status_code == 429
