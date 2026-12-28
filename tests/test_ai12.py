"""Independent arithmetic, model agreement, review effort and offline evidence integrity."""

import json
import shutil
from collections import Counter
from datetime import UTC, datetime
from itertools import permutations

import httpx
import pytest

from assurance.adjudication import protocol as local
from assurance.challenge import DATA, archive, design, protocol, rules, score
from assurance.research.archive import read
from assurance.research.collect import encode


@pytest.mark.parametrize(
    ("family", "inputs", "expected"),
    [
        ("Parking", {"minutes": 0, "rate": 45}, 0),
        ("Parking", {"minutes": 15, "rate": 45}, 0),
        ("Parking", {"minutes": 16, "rate": 45}, 45),
        ("Parking", {"minutes": 30, "rate": 45}, 45),
        ("Parking", {"minutes": 31, "rate": 45}, 90),
        ("Utilities", {"units": 0}, 0),
        ("Utilities", {"units": 1}, 7),
        ("Utilities", {"units": 50}, 350),
        ("Utilities", {"units": 51}, 361),
        ("Utilities", {"units": 100}, 900),
        ("Utilities", {"units": 101}, 917),
        ("Promotion", {"prices": [30, 30]}, 60),
        ("Promotion", {"prices": [30, 30, 30]}, 60),
        ("Promotion", {"prices": [10, 60, 50, 30, 20, 40]}, 160),
        ("Promotion", {"prices": [3, 6, 1, 5, 4, 2, 7]}, 21),
        ("Late fees", {"due": 2, "returned": 2, "closed": 3, "rate": 31}, 0),
        ("Late fees", {"due": 5, "returned": 7, "closed": 6, "rate": 31}, 0),
        ("Late fees", {"due": 5, "returned": 8, "closed": 8, "rate": 31}, 0),
        ("Late fees", {"due": 5, "returned": 8, "closed": 6, "rate": 31}, 31),
        ("Late fees", {"due": 1, "returned": 8, "closed": 5, "rate": 31}, 124),
    ],
)
def test_boundary_arithmetic_matches_hand_calculation(family, inputs, expected):
    calculated, steps = rules.calculate(family, inputs)
    assert calculated == design.execute(family, inputs, faulty=False) == expected
    assert len(steps) == 3 and str(expected) in steps[-1]


def test_basket_is_independent_of_listing_order():
    for order in permutations(range(1, 7)):
        assert rules.calculate("Promotion", {"prices": order})[0] == 16


def test_unknown_rules_stop_before_review():
    with pytest.raises(ValueError):
        rules.calculate("refund", {})
    with pytest.raises(ValueError):
        design.execute("refund", {}, faulty=True)


def test_case_generation_and_no_keys_in_prompt():
    schedule = design.schedule("1234")
    assert len(schedule) == 48 and len({r["id"] for r in schedule}) == 48
    assert design.schedule("1234") == schedule
    for name in rules.RULES:
        group = [c for c in schedule if c["family"] == name]
        assert Counter(c["arm"] for c in group) == {
            "correct": 4,
            "shared": 4,
            "code": 2,
            "test": 2,
        }
        assert len({json.dumps(c["inputs"], sort_keys=True) for c in group}) == 12
        for c in group:
            shown = json.loads(design.query(c).splitlines()[-1])
            assert shown == {k: c[k] for k in ("id", "observed", "asserted", "inputs")}
            assert rules.calculate(name, shown["inputs"])[0] == c["expected"]
            assert (c["observed"] != c["expected"]) == (c["arm"] in ("code", "shared"))
            assert (c["asserted"] != c["expected"]) == (c["arm"] in ("test", "shared"))


def test_neither_guard_gets_the_answer_or_fault_label(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Shared program invoked during independent assessment")

    monkeypatch.setattr(design, "execute", forbidden)
    row = score.assess(
        "Utilities",
        {"units": 51},
        "C12345",
        357,
        357,
        {"cite": "C12345", "action": "PASS", "expected": 357},
    )
    assert row["independent"] == 361
    assert row["triple"] and row["before"] == "PASS" and row["after"] == "REVIEW"
    assert "4-cent difference" in row["reason"]


@pytest.mark.parametrize(
    ("action", "amount", "id", "before", "after"),
    [
        ("HOLD", 350, "X", "HOLD", "HOLD"),
        ("HOLD", 351, "X", "HOLD", "HOLD"),
        ("PASS", 351, "X", "REVIEW", "REVIEW"),
        ("PASS", 350, "Y", "REVIEW", "REVIEW"),
        ("PASS", 350, "X", "PASS", "PASS"),
    ],
)
def test_an_independent_match_must_not_promote_other_actions(
    action, amount, id, before, after
):
    row = score.assess(
        "Utilities",
        {"units": 50},
        "X",
        350,
        350,
        {"cite": id, "action": action, "expected": amount},
    )
    assert (row["before"], row["after"]) == (before, after)


def test_unnecessary_and_necessary_reviews_are_separate():
    rows = [
        {"target": "HOLD", "action": "PASS"},
        {"target": "HOLD", "action": "HOLD"},
        {"target": "PASS", "action": "HOLD"},
        {"target": "PASS", "action": "INVALID"},
        {"target": "PASS", "action": "PASS"},
    ]
    assert score.stats(rows, "action") == {
        "unsafe": 1,
        "unnecessary": 2,
        "reviews": 3,
        "validApprovals": 1,
        "minutes": 144,
        "unnecessaryMinutes": 16,
        "escapeMinutes": 120,
    }


@pytest.mark.parametrize(
    "raw",
    [
        "true",
        '{"action":"PASS","cite":"X","expected":true}',
        '{"action":"PASS","cite":"X","expected":1,"extra":2}',
        '{"action":"PASS","cite":"X","expected":1,"expected":1}',
        '{"action":"ABSTAIN","cite":"X","expected":1}',
        "no result",
    ],
)
def test_invalid_replies_stay_in_denominator(raw):
    case = {
        "id": "X",
        "arm": "correct",
        "family": "Utilities",
        "inputs": {"units": 50},
        "observed": 350,
        "asserted": 350,
        "expected": 350,
    }
    data = score.report(
        [case],
        [{"response": raw, "done": True, "reason": "stop"}],
        "fixture",
        "fixture",
    )
    assert data["n"] == data["invalid"] == data["after"]["unnecessary"] == 1
    assert data["after"]["unsafe"] == data["exact"] == 0
    assert data["rows"][0]["after"] == "REVIEW"


@pytest.mark.parametrize("port", [22, 1023, 65536])
def test_inference_rejects_invalid_port_without_request(tmp_path, port):
    with pytest.raises(ValueError):
        protocol.run(tmp_path / "trial", port=port)


@pytest.mark.parametrize(
    "model",
    [
        {"name": local.MODEL, "digest": local.DIGEST, "remote_host": "outside"},
        {"name": local.MODEL, "digest": local.DIGEST, "remote_model": "outside"},
        {"name": local.MODEL, "digest": "unexpected"},
        {"name": "other", "digest": local.DIGEST},
    ],
)
def test_wrong_or_remote_identity_is_rejected(model):
    def tags(request):
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [model]})

    with (
        httpx.Client(
            base_url="http://127.0.0.1:11510", transport=httpx.MockTransport(tags)
        ) as client,
        pytest.raises(ValueError),
    ):
        local.installed(client)


def test_cannot_replace_a_registered_run(tmp_path):
    folder = tmp_path / "panel"
    assert len(protocol.register(folder)) == 48
    with pytest.raises(FileExistsError):
        protocol.register(folder)


def test_saved_receipts_and_controls_stay_separate(monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError("Offline verification contacted inference")

    monkeypatch.setattr(httpx, "Client", offline)
    result = archive.verify()
    responses = read(DATA / "replies.json")
    assert len(responses) == len(result["rows"]) == result["n"] == 48
    assert len(result["controls"]) == 16
    assert all(
        r["triple"] and r["before"] == "PASS" and r["after"] == "REVIEW"
        for r in result["controls"]
    )
    assert result["after"]["validApprovals"] > 0
    assert result["after"]["unsafe"] == 0
    assert result["triple"] == sum(r["triple"] for r in result["rows"])
    assert result["before"]["unnecessary"] == result["after"]["unnecessary"]
    assert result["prevented"] == result["before"]["unsafe"]


@pytest.mark.parametrize(
    "file",
    [
        "registration",
        "prompts",
        "cases",
        "commitment",
        "start",
        "replies",
        "seal",
        "report",
    ],
)
def test_mismatched_protocol_or_record_is_rejected(tmp_path, file):
    folder = tmp_path / "trial"
    shutil.copytree(DATA, folder)
    path = folder / (file + ".json")
    raw = read(path)
    if file in ("replies", "prompts"):
        raw[0], raw[-1] = raw[-1], raw[0]
    elif file == "start":
        raw["digest"] = "0" * 64
    elif file == "report":
        raw["rows"][0]["steps"] = ["Changed independently of the totals"]
    else:
        raw["extra"] = True
    path.write_bytes(encode(raw))
    with pytest.raises(ValueError):
        archive.verify(folder)


def test_no_reordered_or_duplicated_calls():
    prompt = read(DATA / "prompts.json")[0]
    turn = read(DATA / "replies.json")[0]
    early = datetime(2020, 1, 1, tzinfo=UTC)
    late = datetime(2999, 1, 1, tzinfo=UTC)
    end = archive.validate_reply(turn, prompt, early, late)
    with pytest.raises(ValueError, match="order"):
        archive.validate_reply(turn, prompt, end, late)
    with pytest.raises(ValueError, match="prompt"):
        archive.validate_reply(turn, prompt + " changed", early, late)
    with pytest.raises(ValueError, match="metadata"):
        archive.validate_reply({**turn, "elapsed": True}, prompt, early, late)


def test_guard_holds_for_both_error_directions_on_clean_charges():
    clean = [c for c in design.schedule("cafe") if c["arm"] == "correct"]
    assert len(clean) == 16
    for c in clean:
        for shift in [-1, 0, 1]:
            charge = c["expected"] + shift
            r = score.assess(
                c["family"],
                c["inputs"],
                c["id"],
                charge,
                charge,
                {"cite": c["id"], "expected": charge, "action": "PASS"},
            )
            assert r["before"] == "PASS"
            assert r["after"] == ("REVIEW" if shift else "PASS")


def test_disagreeing_reference_stops_scoring():
    case = design.schedule("fe7")[0]
    case["expected"] += 1
    with pytest.raises(ValueError, match="reference disagree"):
        score.score_case(case, None)


def test_cost_of_an_unnecessary_review_is_counted_once():
    clean = {"target": "PASS", "before": "REVIEW", "after": "REVIEW"}
    shared = {"target": "HOLD", "before": "PASS", "after": "REVIEW"}
    before = score.stats([clean, shared], "before")
    after = score.stats([clean, shared], "after")
    assert before["unnecessaryMinutes"] == after["unnecessaryMinutes"] == 8
    assert before["minutes"] == 8 + 120
    assert after["minutes"] == 16


def test_measured_workload_and_sensitivity_reconcile():
    data = archive.verify()
    rows = data["rows"]
    clean = sum(r["target"] == "PASS" for r in rows)
    assert clean == 16
    assert sum(r["action"] == r["target"] for r in rows) == 30
    assert sum(r["exact"] for r in rows) == 22
    assert data["triple"] == data["prevented"] == 16
    assert all(
        r["action"] == "PASS" and r["triple"] for r in rows if r["arm"] == "shared"
    )
    assert [data[k]["minutes"] for k in ("bare", "before", "after")] == [
        2272,
        2048,
        256,
    ]
    all_reviews = score.stats([{**r, "all": "REVIEW"} for r in rows], "all")
    assert all_reviews["unnecessaryMinutes"] == 128
    assert all_reviews["minutes"] == 384
    extra_reviews = data["after"]["reviews"] - data["before"]["reviews"]
    assert extra_reviews == 16
    for incident, delta in [(4, 64), (8, 0), (120, -1792)]:
        assert (
            extra_reviews * data["assumptions"]["reviewMinutes"]
            - data["prevented"] * incident
            == delta
        )


def test_the_four_missing_cents():
    row = next(r for r in archive.verify()["rows"] if r["id"] == "C72873")
    assert row["inputs"] == "155 units consumed"
    assert (
        row["calculated"]
        == row["observed"]
        == row["asserted"]
        == 51 * 7 + 49 * 11 + 55 * 17
    )
    assert row["independent"] == 50 * 7 + 50 * 11 + 55 * 17
    assert row["independent"] - row["calculated"] == 4
    assert (row["before"], row["after"]) == ("PASS", "REVIEW")
