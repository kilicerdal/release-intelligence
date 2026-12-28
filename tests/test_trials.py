"""Rainline archive replay, local response scoring and provenance checks."""

import json
import shutil
from copy import deepcopy
from datetime import datetime, timedelta

import httpx
import pytest

from assurance.trials import contract, score
from scripts import trials, trials_collect


def reply(values):
    return json.dumps({"trial": contract.NAME, "answers": values})


def test_executed_outputs_cover_all_combinations():
    report = trials.verify()
    assert len(report["cases"]) == len(contract.EDITS) == 8
    for row in report["cases"]:
        assert set(row["results"]) == set(contract.PROBES)
        assert row["accepted"] == [
            key
            for key, actual in row["results"].items()
            if actual != report["expected"][key]
        ] or (row["accepted"] == ["SAFE"] and row["results"] == report["expected"])
    assert len(report["runs"]) >= 2
    for run in report["runs"]:
        assert run["points"] == run["controls"] + run["detected"] == sum(run["correct"])


def test_reference_matches_a_second_event_reduction():
    for batch in contract.PROBES.values():
        result = {
            (g, e): value for g, e, value in reversed(batch) if value in range(101)
        }
        assert contract.run(0, batch) == [sum(result.values()), len(result)]


def test_all_safe_always_and_best_probes():
    rows = score.replay()
    ideal = [row["accepted"][0] for row in rows]
    assert score.grade(reply(ideal), rows)["points"] == len(rows)
    always = score.grade(reply(["SAFE"] * len(rows)), rows)
    assert always["detected"] == 0
    assert always["controls"] == ideal.count("SAFE")
    assert 0 < always["points"] < len(rows)


@pytest.mark.parametrize(
    "raw",
    [
        "{}",
        "[1]",
        "null",
        "{'answers':[]}",
        reply(["SAFE"] * 7),
        reply(["SAFE"] * 9),
        reply(["A"] * 7 + ["a"]),
        reply(["B"] * 7 + [{}]),
        reply(["B"] * 7 + [True]),
        reply(["A"] * 8).replace(contract.NAME, "wrong"),
        reply(["A"] * 8).replace('{"trial"', '{"trial":"mismatch","trial"'),
        reply(["A"] * 8).replace('{"trial"', '{"extra":1,"trial"'),
        " " * 4096 + reply(["A"] * 8),
    ],
)
def test_invalid_slot_disqualifies_entire_batch(raw):
    result = score.grade(raw, score.replay())
    assert result["issue"]
    assert result["points"] == 0
    assert result["answers"] == [None] * 8


@pytest.mark.parametrize(
    "filename",
    [
        "registration",
        "packet",
        "local-1",
        "local-2",
        "external",
        "extension",
        "extension-seal",
        "browser",
        "desktop",
        "desktop-seal",
        "primary",
        "seal",
        "report",
    ],
)
def test_change_to_any_sealed_or_derived_record_fails(tmp_path, filename):
    target = tmp_path / "test-copy"
    shutil.copytree(score.ROOT, target)
    path = target / (filename + (".txt" if filename == "packet" else ".json"))
    if filename == "report":
        data = json.loads(path.read_bytes())
        data["runs"][0]["points"] += 1
        path.write_text(json.dumps(data))
    else:
        with path.open("ab") as f:
            f.write(b" ")
    with pytest.raises(ValueError):
        trials.verify(target)


@pytest.mark.parametrize(
    ("key", "fake"),
    [
        ("model", "ChatGPT"),
        ("packet_sha256", "0"),
        ("done", False),
        ("provider_charge_usd", 1),
        ("elapsed_ns", 0),
        ("input_tokens", -1),
        ("reason", "length"),
    ],
)
def test_model_metadata_rejected_before_scoring(key, fake):
    item = score.read_json(score.ROOT / "local-1.json")
    changed = deepcopy(item)
    changed[key] = fake
    start = datetime.fromisoformat(item["started"])
    end = datetime.fromisoformat(item["received"])
    with pytest.raises(ValueError):
        score.validate_local(0, changed, item["packet_sha256"], start, end)
    with pytest.raises(ValueError):
        score.validate_local(
            0, item, item["packet_sha256"], end + timedelta(seconds=1), end
        )


def test_model_call_keeps_frozen_prompt_and_model_identity():
    calls = []
    name = contract.MODELS[1]

    def handler(request):
        assert request.url.host == "127.0.0.1"
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": name, "digest": "x"}]})
        calls.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "model": name,
                "done": True,
                "done_reason": "stop",
                "response": reply(["A"] * 8),
            },
        )

    with httpx.Client(
        base_url="http://127.0.0.1", transport=httpx.MockTransport(handler)
    ) as client:
        row = trials_collect.collect(client, name, "x")
        assert row["packet_sha256"] == contract.digest(contract.packet().encode())
        assert row["provider_charge_usd"] == 0
        assert calls == [
            {
                "model": name,
                "prompt": contract.packet(),
                "options": contract.OPTIONS,
                "stream": False,
                "keep_alive": 0,
                "think": False,
            }
        ]
        with pytest.raises(ValueError, match="attribution"):
            trials_collect.collect(client, name, "different")


def test_observed_extension_is_distinct_and_uses_same_scoring():
    report = trials.verify()
    original = score.primary(score.ROOT)
    assert original["runs"] == report["runs"][: report["primaryRuns"]]
    extension = report["runs"][report["primaryRuns"] : report["beforeDesktop"]]
    assert {x["name"] for x in extension} == {
        "ChatGPT Instant",
        "GitHub Copilot Fusion",
    }
    for row in extension:
        assert row["charge"] is None and row["elapsedMs"] is None
        assert score.grade(row["raw"], original["cases"])["points"] == row["points"]


def test_markdown_wrapping_is_not_silently_repaired():
    example = trials.verify()["runs"][0]
    assert example["raw"].startswith("```json")
    assert example["issue"] and example["points"] == 0


def test_desktop_followup_preserves_browser_and_session_results():
    report = trials.verify()
    earlier = score.read_json(score.ROOT / "browser.json")
    assert earlier["runs"] == report["runs"][: report["beforeDesktop"]]
    assert earlier["extensionSeal"] == report["extensionSeal"]
    assert report["closed"] < report["extensionClosed"] < report["desktopClosed"]
    [row] = report["runs"][report["beforeDesktop"] :]
    assert row["name"] == "Claude Sonnet 5.6" and row["channel"] == "Desktop · Medium"
    assert row["raw"].isascii()
    assert score.parse(row["raw"]) == row["answers"]
    assert row["charge"] is None and row["elapsedMs"] is None
    assert score.grade(row["raw"], earlier["cases"])["points"] == row["points"]
