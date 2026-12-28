import json
from contextlib import nullcontext
from datetime import timedelta
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials

import artifacts
import server
from access import Identity, authenticate, provision
from analysis_engine import ROOT, connect
from analyst import generate_analysis
from benchmark import FIX, NOW, predict, score
from intelligence import evaluate, investigate
from observations import SETTLE, matches
from onboarding import prepare, scrub
from operations import expire
from worker import claim, enqueue


def test_measured_paths(bundle):
    data = artifacts.validate(bundle)
    r = evaluate(data, data["revision"])
    assert {e["key"]: e["level"] for e in r["map"]} == {
        "SET-104": "Indirect",
        "SET-101": "Direct",
        "SET-102": "Direct",
        "SET-103": "Direct",
        "ACC-101": "Direct",
        "PAY-101": "Direct",
    }
    assert len(r["hits"]) == 3
    assert set(r["hits"]) == {
        "test_confirmed_debit",
        "confirm settlement",
        "test_completed_replay",
    }
    assert r["rows"][0]["direct"] == []
    assert len(r["rows"][0]["related"]) == 4
    assert r["findings"][0]["subject"] == "SET-104"
    assert len(r["rows"]) == 4


def test_route_drift(bundle):
    data = artifacts.validate(bundle)
    t = next(t for t in data["tests"] if t["name"] == "confirm settlement")
    t["calls"] = [c for c in t["calls"] if c["route"] != SETTLE]
    result = evaluate(data, data["revision"])
    assert result["rows"][1]["level"] == "Partial"
    assert result["findings"][0]["priority"] < result["findings"][1]["priority"]


def test_exact_sequence():
    normal = {"status": 200, "target": 1, "timeout": False}
    timeout = {"status": 504, "target": 1, "timeout": True}
    assert not matches("SET-104", [normal, normal])
    assert not matches("SET-104", [normal, timeout])
    assert not matches("SET-104", [timeout, {**normal, "target": 2}])
    assert matches("SET-104", [timeout, normal])
    assert matches("SET-103", [normal, normal])
    assert not matches("SET-103", [timeout, normal])


def test_probe():
    data = artifacts.validate(
        artifacts.unpack(
            (ROOT / ".local/probe.zip").read_bytes(),
            artifacts.REQUIRED | artifacts.BROWSER_FILES,
        )
    )
    result = evaluate(data, data["revision"])
    assert data["probe"] and not result["green"]
    assert result["rows"][0]["failed"] == ["test_timeout_retry"]
    assert result["failures"][0]["category"] == "Product defect"
    assert result["failures"][0]["confidence"] == "Likely"
    assert "95000" in result["failures"][0]["signal"]
    assert result["status"] == "Needs review"


@pytest.mark.parametrize(
    ("symptom", "cause"),
    [
        ("Connection refused", "Environment issue"),
        ("strict mode violation", "Test issue"),
        ("unclear", "Unknown"),
        ("strict mode violation ENOSPC", "Unknown"),
        (
            "Debit invariant failed: expected 400 cents, observed 300 cents",
            "Product defect",
        ),
    ],
)
def test_causes(symptom, cause):
    assert investigate({"name": "case", "raw": symptom})["category"] == cause


@pytest.mark.parametrize("age", [-1, 8])
def test_expiry(bundle, age):
    d = artifacts.validate(bundle)
    d["ended"] = (NOW - timedelta(days=age)).isoformat()
    result = evaluate(d, d["revision"], now=NOW)
    assert not result["valid"] and not result["green"]
    assert all(r["level"] == "Unverified" for r in result["map"])
    assert evaluate(d, d["revision"], now=NOW, archived=True)["valid"]


def test_frozen_metrics():
    scores = score(
        predict(json.loads((FIX / "inputs.json").read_text()), []),
        json.loads((FIX / "labels.json").read_text()),
    )
    expected = json.loads((FIX / "metrics.json").read_text())
    for name in [
        "classification",
        "disagreements",
        "safe_correct",
        "risks_caught",
        "insufficient_correct",
    ]:
        assert scores[name] == expected[name]
    saved = json.loads((FIX / "predictions.json").read_text())
    assert (
        score(saved["predictions"], json.loads((FIX / "labels.json").read_text()))
        == expected
    )


@pytest.mark.parametrize("fault", ["test", "explanation", "added_line", "extra", None])
def test_graph(bundle, fault):
    data = artifacts.validate(bundle)
    answer = {
        "test": "timeout",
        "explanation": "timeout_unchecked",
        "requirement": "SET-104",
        "added_line": next(l[1:].strip() for l in data["diff"] if l.startswith("+ ")),
    }
    if fault:
        answer[fault] = "replay" if fault == "test" else "replay_unchecked"

    class Fake:
        def generate(self, prompt, schema):
            assert "SET-104" in prompt
            return {"output": json.dumps(answer)}

    report = {
        **data,
        **evaluate(data, data["revision"]),
        "project": "northstar",
        "archived": False,
    }
    if fault:
        with pytest.raises(ValueError):
            generate_analysis(report, Fake())
    else:
        result = generate_analysis(report, Fake())
        assert result["stages"][-1] == "validate"
        assert set(result["sources"]) <= set(artifacts.REQUIRED) | {"assessment.json"}


def test_project_scope_and_override(db, bundle):
    viewer = Identity("kim", ("northstar",), False)
    wrong = Identity("tom", ("parcel",), True)
    reviewer = Identity("lee", ("northstar",), True)
    bundle["run.json"] += b" "
    run, _ = artifacts.persist(bundle)
    review = server.Decision(
        analysis=run,
        previous=0,
        reviewer="lee",
        outcome="Hold",
        rationale="Follow up duplicate debit",
    )
    assert server.assessment(run, viewer)["projects"] == ["northstar"]
    with pytest.raises(HTTPException, match="404"):
        server.assessment(run, wrong)
    with pytest.raises(HTTPException, match="404"):
        server.download(run, "api.xml", wrong)
    with pytest.raises(HTTPException, match="403"):
        server.record(review, viewer)
    with pytest.raises(HTTPException, match="403"):
        server.record(review.model_copy(update={"reviewer": "kim"}), reviewer)
    result = server.record(review, reviewer)
    entry = result["history"][0]
    assert entry["context"]["verified_user"]
    assert "SET-104" in entry["context"]["findings"]
    assert entry["context"]["manifest"]
    with pytest.raises(HTTPException, match="409"):
        server.record(review, reviewer)
    review.previous = entry["id"]
    review.outcome = "Approve"
    review.followup = "QA owner to verify retry"
    with pytest.raises(HTTPException, match="422"):
        server.record(review, reviewer)
    review.accept_risk = True
    result = server.record(review, reviewer)
    assert result["history"][0]["context"]["previous"] == entry["id"]
    assert result["history"][0]["context"]["override"]
    assert result["status"] == "Needs review"


def test_access_file(tmp_path, monkeypatch):
    monkeypatch.setenv("RI_ACCESS_FILE", str(tmp_path / "access.json"))
    secret = provision("reviewer", ["parcel"], "reader")
    with pytest.raises(HTTPException):
        authenticate(None)
    with pytest.raises(HTTPException):
        authenticate(HTTPBasicCredentials(username="reviewer", password="wrong"))
    user = authenticate(HTTPBasicCredentials(username="reviewer", password=secret))
    assert user.permits("parcel") and not user.review and not user.permits("northstar")


def test_retention_and_delivery(db, bundle):
    bundle["run.json"] += b"  "
    first, _ = artifacts.persist(bundle)
    assert artifacts.persist(bundle)[0] == first
    original = bundle["api.log"]
    bundle["api.log"] += b"!"
    with pytest.raises(ValueError, match="different evidence"):
        artifacts.persist(bundle)
    bundle["api.log"] = original
    db.execute(
        "UPDATE analyses SET created=now()-interval '100 days' WHERE id=%s", (first,)
    )
    assert first not in expire(db, 30)
    bundle["run.json"] += b" "
    last, _ = artifacts.persist(bundle)
    assert first in expire(db, 30) and server.download(first, "api.xml").body
    assert first in expire(db, 30, True)
    with pytest.raises(HTTPException):
        server.download(first, "api.xml")
    assert server.assessment(first)["status"] == "Insufficient evidence"
    assert server.assessment(last)["green"]


def test_atomic_write_rollback(bundle):
    with connect() as db:
        before = db.execute("SELECT count(*) FROM analyses").fetchone()
        with (
            pytest.raises(Exception, match="simulated interruption"),
            db.transaction(),
            patch.object(artifacts, "connect", lambda: nullcontext(db)),
        ):
            db.execute("""CREATE FUNCTION pg_temp.interrupt() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN RAISE EXCEPTION 'simulated interruption'; END $$""")
            db.execute(
                "CREATE TRIGGER interrupt BEFORE INSERT ON artifacts FOR EACH ROW EXECUTE FUNCTION pg_temp.interrupt()"
            )
            bundle["run.json"] += b"    "
            artifacts.persist(bundle)
        assert before == db.execute("SELECT count(*) FROM analyses").fetchone()


def test_job_recovery(db, bundle):
    bundle["run.json"] += b"     "
    run, _ = artifacts.persist(bundle)
    key = enqueue(db)
    assert enqueue(db) == key
    db.execute("UPDATE jobs SET state='done' WHERE id<>%s", (key,))
    assert claim(db) == (key, run, 1)
    assert claim(db) is None
    db.execute(
        "UPDATE jobs SET updated=now()-interval '11 minutes' WHERE id=%s", (key,)
    )
    assert claim(db) == (key, run, 2)


def test_configured_import(db):
    d, files, project = prepare(
        ROOT / "examples/parcel/project.json", ROOT / ".local/parcel.xml"
    )
    run, _ = artifacts.store_run(d, files, project, "ci-replay")
    report = server.assessment(run, Identity("operator", ("parcel",), True))
    assert report["status"] == "Ready"
    assert {row["key"] for row in report["map"]} == {"SHP-501", "SHP-502"}
    assert report["projects"] == ["parcel"]
    assert "person" not in scrub("token=secret person@example.test")
    assert "secret" not in scrub("Authorization: Bearer secret")


def test_api_permissions_over_http(tmp_path, monkeypatch):
    import asyncio

    import httpx

    monkeypatch.setenv("RI_ACCESS_FILE", str(tmp_path / "access.json"))
    reader = provision("reader", ["parcel"], "reader")
    qa = provision("qa", ["northstar"], "reviewer")

    async def exercise():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app), base_url="http://test"
        ) as client:
            assert (await client.get("/assessment")).status_code == 401
            candidate = (await client.get("/assessment", auth=("qa", qa))).json()
            assert candidate["viewer"] == {"name": "qa", "review": True}
            assert candidate["projects"] == ["northstar"]
            assert (
                await client.get(
                    "/assessment",
                    params={"run": candidate["id"]},
                    auth=("reader", reader),
                )
            ).status_code == 404
            assert (
                await client.get(
                    f"/runs/{candidate['id']}/artifacts/manifest.json",
                    auth=("reader", reader),
                )
            ).status_code == 404
            assert (
                await client.post(
                    "/decisions",
                    auth=("reader", reader),
                    json={
                        "outcome": "Hold",
                        "reviewer": "reader",
                        "previous": 0,
                        "analysis": candidate["id"],
                        "rationale": "Permission denial check",
                    },
                )
            ).status_code == 403

    asyncio.run(exercise())


def test_study_matches_recorded_oracle(tmp_path):
    from holdout import run

    study = ROOT / "evaluation/holdout"
    run(tmp_path, 73952, None)
    measured = json.loads((tmp_path / "metrics.json").read_text())
    saved = json.loads((study / "metrics.json").read_text())
    for key in (
        "n",
        "safe",
        "defective",
        "ci_detected",
        "rules_flagged",
        "safe_flagged",
        "misses",
    ):
        assert saved[key] == measured[key]
    assert (study / "oracle.json").read_bytes() == (
        tmp_path / "oracle.json"
    ).read_bytes()
