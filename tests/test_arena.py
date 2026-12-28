"""Offline controls for the registered draw, comparison and local-only imports."""

import json
import shutil

import httpx
import pytest
from fastapi.testclient import TestClient

from access import Identity
from artifacts import sha
from assurance import arena_api
from assurance.arena import STORE, STRATEGIES, generate, packet
from assurance.lab import api
from assurance.lab.packets import SOURCES
from scripts import arena_study as study
from server import app


@pytest.fixture
def browser(monkeypatch):
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    with TestClient(app) as client:
        yield client


def test_original_run_is_replayable_without_any_model_or_disk_write(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Outbound traffic during offline replay")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)
    before = {p.name: sha(p.read_bytes()) for p in STORE.iterdir()}
    study.evaluate(STORE, replay=True)
    assert before == {p.name: sha(p.read_bytes()) for p in STORE.iterdir()}
    assert len(before) == 6


def test_draw_was_fixed_before_scoring_and_cannot_be_overwritten(tmp_path):
    folder = tmp_path / "run"
    shutil.copytree(STORE, folder)
    cases, answers, seal = study.verify_inputs(folder)
    assert len(cases) == len(answers) == 12
    assert cases == generate(study.load(folder, "draw")["seed"])
    assert len({packet(c)["payload"]["revision"] for c in cases}) == 12
    assert sum(case["faulty"] for case in cases) == 6
    assert all(
        {"kind", "faulty", "failures", "risk"}.isdisjoint(packet(c)["payload"])
        for c in cases
    )
    assert study.load(folder, "result")["started_utc"] >= seal["sealed_utc"]
    with pytest.raises(ValueError, match="new directory"):
        study.register(folder)
    with pytest.raises(ValueError, match="already exists"):
        study.collect(folder, 11434)
    with pytest.raises(ValueError, match="previously scored"):
        study.evaluate(folder)


@pytest.mark.parametrize("name", ["protocol", "draw", "answers", "seal"])
def test_changed_inputs_rejected(tmp_path, name):
    folder = tmp_path / "trial"
    shutil.copytree(STORE, folder)
    obj = study.load(folder, name)
    if name == "answers":
        obj[0]["id"] = 100
    elif name == "seal":
        obj["answers"] = "different"
    else:
        obj["unexpected"] = True
        if name == "draw":
            obj["seed"] = "other"
    (folder / f"{name}.json").write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        study.verify_inputs(folder)


def test_result_integrity_check_wraps_both_read_and_compare(
    tmp_path, monkeypatch, browser
):
    folder = tmp_path / "arena"
    shutil.copytree(STORE, folder)
    for v in ["v4", "v4.1", "v2"]:
        shutil.copytree(STORE.parent / v, tmp_path / v)
    monkeypatch.setattr(arena_api, "STORE", folder)
    assert browser.get("/arena").is_success
    saved = study.load(folder, "result")
    saved["timing"]["full"]["median_ms"] = 0
    (folder / "result.json").write_text(json.dumps(saved))
    assert browser.get("/arena").status_code == 409
    assert browser.post("/arena/compare", json=entry("{}")).status_code == 409


def test_timeline_distinguishes_slot_eligibility_from_observed_failure(browser):
    response = browser.get("/arena")
    assert response.headers["cache-control"] == "private, no-store"
    report = response.json()
    assert '"raw"' not in response.text
    assert set(report["batches"]) == {"v4", "4.2-A"}
    assert [len(report["batches"][name]) for name in ("v4", "4.2-A")] == [28, 12]
    v4 = report["batches"]["v4"]
    larger = v4[13]["grades"][2]
    assert larger["state"] == "Weak citation"
    assert larger["failed_fields"] == ["balance"]
    assert not larger["matches"] and not larger["credited"]
    assert v4[7]["grades"][1]["matches"] == ["second"]
    assert set(v4[3]["failures"]).isdisjoint(v4[3]["available"])
    stats = report["history"]
    assert [s["credited"] for s in stats] == [7, 1, 9, 3, 3, 3, 1, 1]
    assert [s["requests"] for s in stats] == [None, None, 0, 28, 29, 0, 12, 13]
    for row in stats:
        assert row["method"] in STRATEGIES
        assert row["trials"] == sum(
            row[k] for k in ["accepted", "weak", "unsupported", "abstained"]
        )
        assert row["faults"] == row["credited"] + row["missed"]


def test_budget_uses_observed_faulty_changes_and_all_five_passes(browser):
    report = browser.get("/arena").json()
    fresh = report["batches"]["4.2-A"]
    full, risk = (report["timing"][k] for k in ("full", "risk"))
    assert full["trials"] == sum(len(r["available"]) for r in fresh) == 84
    assert risk["trials"] == sum(len(r["risk"]) for r in fresh) == 24
    assert full["detected"] == risk["detected"] == 6
    assert sum(bool(set(r["risk"]) & r["failures"].keys()) for r in fresh) == 6
    assert set(fresh[11]["failures"]) - set(fresh[11]["risk"]) == {"repeat", "high"}
    for stats in (full, risk):
        assert len(stats["samples_ms"]) == 5
        assert stats["median_ms"] == sorted(stats["samples_ms"])[2]


def entry(raw, product="ChatGPT", batch="v4", case=8):
    return {"product": product, "batch": batch, "case": case, "raw": raw}


@pytest.mark.parametrize("product", SOURCES)
def test_manual_reply_has_ephemeral_attribution_and_cannot_change_grades(
    browser, product
):
    before = browser.get("/arena").json()
    packet = before["batches"]["4.2-A"][7]
    raw = json.dumps({"revision": packet["revision"], "test": "replay", "line": 1})
    response = browser.post("/arena/compare", json=entry(raw, product, "4.2-A", 8))
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json()["credited"]
    assert response.json()["method"] == product
    assert (
        browser.post("/arena/compare", json=entry(raw, product)).json()["detail"]
        == "Stale revision"
    )
    assert before == browser.get("/arena").json()


def test_manual_import_is_strict_and_does_not_echo_untrusted_text(browser):
    row = browser.get("/arena").json()["batches"]["v4"][7]
    valid = {"revision": row["revision"], "line": 1, "test": "repeat"}
    for fields, reason in [
        ({"line": True}, "Invalid format"),
        ({"line": 2}, "Weak citation"),
        ({"test": "abstain"}, "Invalid citation"),
        ({"extra": "sample-only"}, "Invalid format"),
    ]:
        response = browser.post(
            "/arena/compare", json=entry(json.dumps(valid | fields))
        )
        assert response.status_code == 422
        assert response.json()["detail"] == reason
        assert "sample-only" not in response.text
    abstain = valid | {"test": "abstain", "line": 0}
    assert (
        browser.post("/arena/compare", json=entry(json.dumps(abstain))).json()["state"]
        == "Abstained"
    )
    for bad in [
        entry('{"line":1,"line":1}'),
        entry("{}", "Unlisted"),
        entry("{}", batch="4.2-A", case=13),
        entry("sample-only" * 400),
    ]:
        result = browser.post("/arena/compare", json=bad)
        assert result.status_code == 422 and "sample-only" not in result.text
    assert browser.post("/arena/compare", content=b"." * 16385).status_code == 413


def test_both_routes_enforce_project_scope(browser, monkeypatch):
    monkeypatch.setattr(
        api, "authenticate", lambda _: Identity("outsider", ("elsewhere",), False)
    )
    assert browser.get("/arena").status_code == 403
    assert browser.post("/arena/compare", json=entry("{}")).status_code == 403
