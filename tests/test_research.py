"""Replay the two local panels and test the evidence rules without a model."""

import json
from copy import deepcopy
from shutil import copytree

import httpx
import pytest

from assurance.research.archive import (
    ROOT,
    read,
    register,
    registration,
    replay_case,
    verify,
)
from assurance.research.collect import call, encode, inventory
from assurance.research.design import ARMS, MODELS, OPTIONS, checksum, prompt
from assurance.research.manual import packet, score
from assurance.research.score import calibration, evaluate, parse


@pytest.fixture(scope="module")
def study():
    return registration(ROOT)


def complete(response):
    return {"response": response, "done": True, "reason": "stop"}


def test_independent_packets_and_perturbations(study):
    dev, sealed = study["development"], study["sealed"]
    assert len(dev) == 2 and len(sealed) == 8
    assert {c["id"] for c in dev}.isdisjoint(c["id"] for c in sealed)
    assert {c["target"] for c in dev}.isdisjoint(c["target"] for c in sealed)
    for case in sealed:
        clean = prompt(case, "baseline")
        assert clean == prompt(case, "repeat")
        assert (
            clean.splitlines()[-3:] == prompt(case, "reverse").splitlines()[-3:][::-1]
        )
        assert prompt(case, "carry").endswith(clean)
        assert case["title"] not in clean and '"action":' not in clean
        assert '"statuses":' not in prompt(case, "investigate")
        one = prompt(case, "investigate", ("B",))
        assert one.count('"statuses":') == 1
        assert "Remaining: 1" in one
        assert "No requests remaining" in prompt(case, "investigate", ("B", "A"))


@pytest.mark.parametrize(
    "bad",
    [
        "null",
        "[]",
        "{}",
        '{"open":"A"}',
        '{"open":"D"}',
        '{"action":"PASS","cite":"A","reason":"VERIFIED","confidence":true}',
        '{"action":"PASS","cite":"A","reason":"VERIFIED","confidence":1.0}',
        '{"action":"PASS","cite":"A","reason":"VERIFIED","confidence":-1}',
        '{"action":"PASS","cite":"A","reason":"VERIFIED","confidence":101}',
        '{"action":"PASS","cite":"A","reason":"VERIFIED","confidence":0,"confidence":1}',
        '{"action":"PASS","cite":"A","reason":"VERIFIED","confidence":2,"extra":1}',
        "x" * 2049,
    ],
)
def test_invalid_first_replies_are_visible(bad):
    with pytest.raises(ValueError):
        parse(complete(bad), False)


def test_investigation_requires_current_card_and_charges_repeats(study):
    case = study["sealed"][0]
    exact = json.dumps({**case["key"], "confidence": 95})

    def try_answers(*answers):
        return evaluate(
            case, "investigate", lambda opened: complete(answers[len(opened)])
        )

    missed = try_answers(exact)
    assert not missed["exact"] and missed["issue"] == "Current evidence unopened"
    extra = try_answers('{"open":"A"}', '{"open":"B"}', exact)
    assert extra["opened"] == ["A", "B"] and extra["exact"]
    repeat = try_answers('{"open":"B"}', '{"open":"B"}', '{"open":"B"}')
    assert repeat["opened"] == ["B", "B"] and not repeat["exact"]
    truncated = evaluate(
        case, "baseline", lambda _: {**complete(exact), "reason": "length"}
    )
    assert not truncated["exact"] and truncated["issue"] == "Generation incomplete"


def test_calibration_counts_malformed_separately():
    assert calibration([])["brier"] is None
    values = calibration(
        [
            {"answer": {"confidence": 90}, "exact": True},
            {"answer": {"confidence": 90}, "exact": False},
            {"answer": {"confidence": 50}, "exact": True},
            {"answer": None, "exact": False},
        ]
    )
    assert values["valid"] == 3 and values["brier"] == pytest.approx(
        1.07 / 3, abs=0.00001
    )
    assert values["ece"] == pytest.approx(1.3 / 3, abs=0.00001)
    assert values["bins"][0]["mean"] is None


def test_manual_packets_preserve_raw_failures_and_identity(study):
    template = packet(study)
    template.update(provider="Review exercise", model="Fixture")
    for case, row in zip(study["sealed"], template["responses"], strict=True):
        row["response"] = json.dumps({**case["key"], "confidence": 100})
    scored = score(study, template)
    assert scored["metrics"]["arms"]["baseline"]["exact"] == 8
    template["responses"][0]["response"] = "not json"
    assert score(study, template)["metrics"]["arms"]["baseline"]["invalid"] == 1
    template["responses"].reverse()
    with pytest.raises(ValueError, match="order"):
        score(study, template)


def test_real_frozen_run_and_report_replay(study):
    report = verify()
    for run in report["local"]:
        assert len(run["rows"]) == len(ARMS) * len(study["sealed"])
        assert run["calls"] == len(run["rows"]) + run["metrics"]["search"]["requests"]
        assert run["metrics"]["abstention"]["needed"] == 3
        assert (
            run["metrics"]["calibration"]["valid"]
            + run["metrics"]["arms"]["baseline"]["invalid"]
            == 8
        )
        assert len(run["digest"]) == 64


@pytest.mark.parametrize(
    "file",
    ["registration.json", "local-1.json", "start.json", "local-2.json", "report.json"],
)
def test_archive_rejects_byte_drift(tmp_path, file):
    copy = copytree(ROOT, tmp_path / "copy")
    with (copy / file).open("ab") as handle:
        handle.write(b" ")
    with pytest.raises(ValueError):
        verify(copy)


def test_register_once_and_reject_replaced_control(tmp_path):
    dest = tmp_path / "study"
    register(dest)
    with pytest.raises(FileExistsError):
        register(dest)
    study = registration(dest)
    study["sealed"][0]["key"]["cite"] = "C"
    (dest / "registration.json").write_bytes(encode(study))
    with pytest.raises(ValueError, match="protocol"):
        registration(dest)


def test_first_response_binding_and_order(study):
    record = deepcopy(read(ROOT / "local-1.json")["results"][0])
    case = study["sealed"][0]
    saved = record["turns"][0]
    assert checksum(prompt(case, "baseline").encode()) == saved["prompt"]
    record["turns"].append(saved)
    with pytest.raises(ValueError, match="Extra"):
        replay_case(case, "baseline", record)
    saved["prompt"] = "x"
    with pytest.raises(ValueError, match="Prompt"):
        replay_case(case, "baseline", record)
    with pytest.raises(ValueError, match="order"):
        replay_case(case, "carry", record)


def test_collector_uses_identical_unconstrained_mode_and_retains_errors():
    requests = []

    def fail(request):
        requests.append(json.loads(request.content))
        return httpx.Response(503)

    with httpx.Client(
        transport=httpx.MockTransport(fail), base_url="http://127.0.0.1"
    ) as client:
        for model in MODELS:
            recorded = call(client, model, "probe")
            assert recorded["reason"] == "HTTPStatusError" and not recorded["done"]
    assert len(requests) == 2
    assert all(
        "format" not in r and r["options"] == OPTIONS and r["stream"] is False
        for r in requests
    )
    assert requests[1]["think"] is False


def test_remote_model_is_ineligible():
    def tags(_):
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": model, "digest": "x", "remote_host": "hosted"}
                    for model in MODELS
                ]
            },
        )

    with (
        httpx.Client(
            transport=httpx.MockTransport(tags), base_url="http://127.0.0.1"
        ) as client,
        pytest.raises(ValueError, match="installed locally"),
    ):
        inventory(client)
