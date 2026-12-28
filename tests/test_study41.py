"""Independent controls for the frozen study and offline v4.1 replay."""

import json
import shutil

import httpx
import pytest
from fastapi.testclient import TestClient

from artifacts import sha
from assurance.lab import archive
from assurance.lab.accounting import attempts, usage
from assurance.lab.benchmark import score
from assurance.lab.models import MODELS, infer
from assurance.lab.packets import packet
from assurance.lab.scenarios import Scenario, execute, variant
from server import app


def test_replay_is_byte_reproducible_and_reuses_only_saved_answers(monkeypatch):
    def reject_generation(*args, **kwargs):
        pytest.fail("Model inference forbidden during archived replay")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reject_generation)
    before = {
        p.name: sha(p.read_bytes()) for p in archive.STUDY.iterdir() if p.is_file()
    }
    for name, raw in archive.supplement().items():
        assert raw == (archive.SUPPLEMENT / name).read_bytes()
    assert before == {
        p.name: sha(p.read_bytes()) for p in archive.STUDY.iterdir() if p.is_file()
    }
    with pytest.raises(ValueError, match="fresh folder"):
        score(archive.STUDY)


def test_all_four_coverage_exports_follow_the_observed_inventory():
    rows = json.loads(archive.verified_supplement()["bridge.json"])["northstar"]
    assert set(rows) == {"4", "5", "8", "16"}
    assert rows["4"]["gaps"] == ["exact"]
    assert [r["case"] for r in rows.values() if r["gaps"]] == [4]
    for item in archive.archive()["observations"]["examples"]:
        row = rows[str(item["case"])]
        diagnostic = item["study"]["request"]
        inventory = item["study"]["reads"][1]["value"]
        assert row["diagnostic"] == diagnostic
        assert row["gaps"] == ([] if diagnostic in inventory else [diagnostic])
        assert row["fields"] == item["evidence"]["runs"][0]["failed"]
        assert row["revision"] == item["revision"]


@pytest.mark.parametrize("case", [2, 16, 27])
@pytest.mark.parametrize("amount", [50001, 100000, 100001])
def test_isolated_overdraft_does_not_credit_retries(case, amount):
    replay = Scenario(amount=amount, timeouts=[True, True, False, False])
    result = execute(variant(case, isolated_overdraft=True), replay)
    assert result["actual"]["balance"] == 100000 - amount
    assert result["actual"]["debits"] == 1
    assert result["actual"]["statuses"] == [504, 504, 200, 200]
    assert result["outcome"] == ("Failure" if amount == 100001 else "Pass")


def test_eligibility_and_catalog_detection_remain_distinct():
    audit = archive.archive()["audit"]
    assert [row["case"] for row in audit["changes"]] == [2, 16, 27]
    assert audit["new_model_requests"] == 0
    assert all(
        audit["corrected_oracle"][str(i)]["failures"].keys() == {"funds"}
        for i in (2, 16, 27)
    )
    rows = audit["original_grades"]
    assert [
        r["case"] for r in rows if r["grades"][0]["citation"] == "Priority only"
    ] == [3, 4, 11, 25]
    weak = rows[13]["grades"][2]
    assert weak["selection"] == "replay" and weak["citation"] == "Rejected"
    assert weak["failed_fields"] == ["balance"] and not weak["credited"]
    unavailable = [
        g for r in rows for g in r["grades"] if g["state"] == "Unsupported test"
    ]
    assert unavailable and all(g["failed_fields"] is None for g in unavailable)
    for index, name in enumerate(("rules", *MODELS)):
        total = sum(r["grades"][index]["credited"] for r in rows)
        assert total == audit["corrected_discoveries"][name] == (9, 3, 3)[index]


def test_exposure_counts_cases_once_before_applying_the_citation_rule():
    data = archive.archive()
    rows = data["audit"]["original_grades"]
    original = {row["case"]: row for row in data["study"]["by_case"]}
    assert len(rows) == len(original) == 28
    assert data["study"]["defects"] == 14
    assert data["study"]["detectable"] == 11
    for method, exposures, credits in zip(
        ("rules", *MODELS), (9, 3, 4), (9, 3, 3), strict=True
    ):
        revealed, credited = set(), set()
        for row in rows:
            case = row["case"]
            (grade,) = (g for g in row["grades"] if g["method"] == method)
            if grade["failed_fields"]:
                assert (
                    grade["failed_fields"]
                    == original[case]["failures"][grade["selection"]]
                )
                revealed.add(case)
            if grade["credited"]:
                credited.add(case)
            assert grade["credited"] == (method in original[case]["discoveries"])
        assert (len(revealed), len(credited)) == (exposures, credits)
        assert credited <= revealed
        assert revealed - credited == ({14} if method == MODELS[1] else set())


def test_generation_requests_are_distinct_from_trials_replays_and_timers():
    data = archive.archive()["audit"]["original_usage"]
    assert data[MODELS[0]]["requests"] == 28
    assert data[MODELS[1]] == {
        "trials": 28,
        "requests": 29,
        "retries": 1,
        "timed_trials": 28,
        "reused": 0,
    }
    for name, reused in (("rules", 0), ("fallback", 28), ("selective", 8)):
        assert data[name]["reused"] == reused
        assert data[name]["requests"] == data[name]["timed_trials"] == 0
    uninstalled = infer(None, MODELS[1], None, packet(8))
    assert uninstalled["ms"] is not None and attempts(uninstalled) == 0
    assert usage([{MODELS[1]: uninstalled}], MODELS[1])["timed_trials"] == 0


def test_fresh_score_accounts_for_retries_without_charging_replays(tmp_path):
    folder = tmp_path / "candidate"
    folder.mkdir()
    for name in ("protocol.json", "predictions.json", "seal.json"):
        shutil.copyfile(archive.STUDY / name, folder / name)
    result = score(folder)
    methods = {d["name"]: d for d in result["methods"]}
    assert result["fixture"] == "v4.1" and result["version"] == 2
    assert methods[MODELS[1]]["requests"] == 29
    assert methods["selective"]["reused"] == 8
    assert methods["fallback"]["requests"] == 0
    assert methods["fallback"]["median_ms"] is None
    assert (
        json.loads((folder / "oracle.json").read_bytes())
        == archive.archive()["audit"]["corrected_oracle"]
    )


def test_downloads_bound_to_source_and_to_versioned_export(monkeypatch, tmp_path):
    copy = tmp_path / "v4.1"
    shutil.copytree(archive.SUPPLEMENT, copy)
    monkeypatch.setattr(archive, "SUPPLEMENT", copy)
    with TestClient(app) as client:
        manifest = client.get("/lab/archive").json()["supplement"]
        for name, digest in manifest.items():
            response = client.get("/lab/supplement/" + name)
            assert response.is_success and sha(response.content) == digest
            assert f'filename="v4.1-{name}"' in response.headers["Content-Disposition"]
        assert client.get("/lab/supplement/predictions.json").status_code == 404
        (copy / "bridge.json").write_bytes(b"{}")
        assert client.get("/lab/supplement/bridge.json").status_code == 409
        assert client.get("/lab/archive").status_code == 409
