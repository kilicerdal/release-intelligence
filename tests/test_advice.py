"""Paired claims, exact target regressions and bounded offline verification."""

import json
from shutil import copytree

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from assurance.advice import api, report
from assurance.advice.audit import ancestry, claims, decisive, regression
from assurance.advice.protocol import CASES, ROOT, diagnosis, schedule
from assurance.advice.results import manual, packet, verify
from assurance.research.archive import read


def test_every_changed_row_alters_one_decisive_fact_and_cosmetic_preserves_policy():
    plan = schedule()
    assert len(plan) == 38
    assert len({q["prompt"] for q in plan}) == 38
    for index in range(len(CASES)):
        original, changed, cosmetic = (
            plan[index + arm * len(CASES)] for arm in range(3)
        )
        base = original["evidence"]
        assert [k for k in base if base[k] != changed["evidence"][k]] == [
            CASES[index][4]
        ]
        assert original["key"] != changed["key"]
        assert original["key"] == cosmetic["key"]
        assert [k for k in base if base[k] != cosmetic["evidence"][k]] == ["payment"]
        assert list(reversed(base)) == list(cosmetic["evidence"])
        for q in original, changed, cosmetic:
            assert diagnosis(q["evidence"])["action"] == q["key"]
            assert json.loads(q["prompt"].splitlines()[-1]) == q["evidence"]


def test_fresh_replay_reproduces_registered_totals_and_the_wrong_reason_for_red():
    study = report()
    small, large = study["panels"]
    assert all(
        group["valid"] == 0 and group["pairs"] == 0
        for group in small["metrics"].values()
    )
    assert [m["exact"] for m in large["metrics"].values()] == [12, 8, 9]
    assert large["metrics"]["cosmetic"]["flips"] == 3
    assert large["metrics"]["changed"]["unsafe"] == 2
    r4 = large["decisions"]["changed"][3]
    assert r4["conflicts"] == [
        {
            "field": "action",
            "claim": "PASS",
            "expected": "HOLD",
            "reason": "Violation in closing takes priority.",
        }
    ]
    assert r4["answer"]["closing"] == 0
    miss, hit = large["regressions"]
    assert (
        not miss["exact"]
        and miss["faultFailures"] == ["retry"]
        and miss["repairFailures"] == []
    )
    assert hit["exact"] and hit["faultFailures"] == ["retry"]
    assert all("issue" in r for r in small["regressions"])


def test_do_not_attribute_unparseable_replies_to_a_different_model(tmp_path):
    folder = tmp_path / "copy"
    copytree(ROOT, folder)
    assert verify(folder) == verify()
    with (folder / "local-1.json").open("a") as out:
        out.write(" ")
    with pytest.raises(ValueError, match="Sealed"):
        verify(folder)


def test_manual_packets_are_distinct_and_must_be_complete():
    data = packet()
    data["provider"] = "User study"
    with pytest.raises(ValueError, match="Missing"):
        manual(data)
    replies = read(ROOT / "local-2.json")["replies"]
    for item, reply in zip(data["items"], replies, strict=True):
        item["response"] = reply["response"]
    ranked = manual(data)
    assert ranked["channel"] == "manual, unverified"
    assert ranked["metrics"] == verify()["panels"][1]["metrics"]
    data["items"][0]["prompt"] += " "
    with pytest.raises(ValueError, match="changed prompt"):
        manual(data)


def test_attribution_explains_wrong_number_citation_coverage_and_conclusion():
    evidence = schedule()[2]["evidence"]
    statement = {
        "action": "PASS",
        "cite": "R99",
        "closing": -400,
        "checked": ["count", "retry", "closing"],
    }
    result = claims(json.dumps(statement), evidence)
    assert [m["field"] for m in result["conflicts"]] == [
        "cite",
        "closing",
        "checked",
        "action",
    ]
    assert result["unsafe"]
    statement.update(
        action="ABSTAIN",
        cite="R03",
        closing=evidence["closing"],
        checked=["closing", "retry"],
    )
    assert claims(json.dumps(statement), evidence)["exact"]
    statement["checked"].append("retry")
    with pytest.raises(ValueError, match="unique"):
        claims(json.dumps(statement), evidence)


@pytest.mark.parametrize(
    "bad",
    [
        "[]",
        "null",
        "{}",
        '{"amount":1,"amount":2,"expect":{"retry":200}}',
        '{"amount":true,"expect":{"retry":200}}',
        '{"amount":1,"expect":{"count":true}}',
        '{"amount":100000,"expect":{"count":1}}',
        '{"amount":1,"expect":{}}',
        '{"amount":10,"expect":{"count":3}}',
        '{"amount":10,"expect":{"run":"1"}}',
        '{"amount":10,"expect":{"retry":409}}',
        '{"amount":10,"expect":{"retry":200},"extra":0}',
        "x" * 2049,
        "[" * 1900,
    ],
)
def test_reject_ambiguous_or_unbounded_regression_specs(bad):
    with pytest.raises(ValueError):
        regression(bad, "duplicate")


def test_one_cent_distinguishes_independent_target_faults():
    for amount in (50000, 50001):
        raw = json.dumps({"amount": amount, "expect": {"count": 1, "retry": 200}})
        assert regression(raw, "duplicate")["exact"] == (amount == 50000)
        assert regression(raw, "rejection")["exact"] == (amount == 50001)
    only_status = '{"amount":50000,"expect":{"retry":200}}'
    assert not regression(only_status, "duplicate")["exact"]


def test_assertion_evidence_removal_invalidates_decision_without_changing_citation():
    evidence = schedule()[0]["evidence"]
    statement = json.dumps(
        {
            "action": "PASS",
            "cite": evidence["id"],
            "closing": evidence["closing"],
            "checked": evidence["checked"],
        }
    )
    assert claims(statement, evidence)["exact"]
    changed = {**evidence, "checked": ["closing", "count"]}
    result = claims(statement, changed)
    assert [m["field"] for m in result["conflicts"]] == ["checked", "action"]
    assert decisive(changed)["tests"] == ["Retry receipt"]
    assert decisive({**changed, "checked": ["retry"]}) == {
        "cost": 2,
        "tests": ["Ledger audit"],
        "worlds": 4,
        "testedPlans": 32,
    }
    assert decisive({**changed, "retry": 409})["tests"] == []
    assert decisive(evidence)["tests"] == []


def test_lineage_detects_partial_overlap_without_inventing_a_vote():
    sources = {"a": [], "b": [], "ab": ["a", "b"], "export": ["ab"], "c": []}
    votes = [{"action": "PASS", "source": name} for name in ("a", "export", "c")]
    result = ancestry(sources, votes)[0]
    assert result["roots"] == ["a", "b", "c"] and result["shared"] == ["a"]
    assert result["dependent"]
    assert not ancestry(sources, votes[1:])[0]["dependent"]
    with pytest.raises(ValueError, match="Circular"):
        ancestry({**sources, "b": ["export"]}, votes)
    with pytest.raises(ValueError, match="missing"):
        ancestry({**sources, "c": ["gone"]}, votes)


def test_api_practice_stays_scoped_and_does_not_update_sealed_data(
    monkeypatch, tmp_path
):
    app = FastAPI()
    app.include_router(api.router)
    client = TestClient(app)
    public = client.get("/advice/report").json()
    row = public["panels"][1]["decisions"]["changed"][3]
    payload = {"task": "claim", "arm": "changed", "case": 3, "raw": row["raw"]}
    assert client.post("/advice/practice", json=payload).json()["unsafe"]
    assert (
        client.post("/advice/practice", json={**payload, "case": 12}).status_code == 422
    )
    assert (
        client.post("/advice/practice", json={**payload, "raw": "null"}).status_code
        == 422
    )
    assert client.get("/advice/report").json() == public
    path = tmp_path / "accounts.json"
    path.write_text("{}")
    monkeypatch.setenv("RI_ACCESS_FILE", str(path))
    assert client.get("/advice/report").status_code == 401
    assert client.post("/advice/practice", json=payload).status_code == 401


def test_real_cross_model_consensus_on_one_shared_prompt_is_one_evidence_source():
    from assurance.advice.results import consensus

    result = consensus()
    assert result["study"] == "rainline-5A"
    assert len(result["cases"]) == 8
    seventh = result["cases"][6]
    assert seventh["picks"]["Qwen 3.5 27B"] == "C"
    assert seventh["probesExposingDifference"] == []
    groups = {row["action"]: row for row in seventh["agreement"]}
    assert groups["PASS"]["votes"] == 4 and groups["PASS"]["shared"] == [
        result["packet"]
    ]
    assert groups["HOLD"]["votes"] == 1 and not groups["HOLD"]["dependent"]
    assert seventh["invalid"] == ["Qwen 2.5 Coder 3B"]


def test_claims_reject_non_utf8_strings_before_returning_browser_json():
    raw = json.dumps(
        {"action": "PASS", "cite": chr(0xD800), "closing": 97500, "checked": []}
    )
    with pytest.raises(ValueError):
        claims(raw, schedule()[0]["evidence"])
