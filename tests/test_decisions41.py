"""Decision integrity, historical comparisons and bounded review queue reads."""

import json
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from time import perf_counter

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

import server
from access import Identity
from analysis_engine import ROOT
from artifacts import snapshot_content, store_run
from assurance import review_index
from assurance.investigation import classify, delta
from assurance.proofs import Proof
from assurance.replay import prepare
from intelligence import investigate


def example(number=1):
    return {
        "revision": "r1",
        "custom": {
            "repo": "example/demo",
            "number": number,
            "title": f"Candidate {number}",
        },
        "file": "dispatch.py",
        "diff": ["+eligible = True"],
        "tests": [{"name": "check", "status": "passed"}],
        "requirements": [
            [
                "SHP-101",
                "Shipping",
                "Critical",
                "Ships free",
                "dispatch.py",
                "Cart",
                "GET /cart",
                ["check"],
            ]
        ],
        "complete": True,
        "ended": datetime.now(UTC).isoformat(),
    }


def save(db, number=1, tag="sample", **changes):
    data = {**example(number), **changes}
    return store_run(
        data, {"run.json": b"{}"}, "sample", tag + str(number), connection=db
    )[0]


def approval(key):
    return server.Decision(
        analysis=key,
        reviewer="QA",
        previous=0,
        outcome="Approve",
        rationale="Inspected all evidence",
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("assurance", True),
        ("seal,policy", "other"),
        ("requirements,0,3", "Changed rule"),
        ("tests,0,status", "failure"),
        ("initial,status", "Insufficient evidence"),
        ("custom,number", 9),
    ],
)
def test_changed_inputs_never_allow_approval(db, field, value):
    key = save(db)
    assert server.assessment(key)["status"] == "Ready"
    db.execute(
        "UPDATE analyses SET snapshot=jsonb_set(snapshot,%s,%s) WHERE id=%s",
        (field.split(","), Jsonb(value), key),
    )
    assert server.assessment(key)["status"] == "Insufficient evidence"
    assert (
        server.reviews(
            Identity(projects=("sample",)), page=1, filter="Stale or incomplete"
        )["total"]
        == 1
    )
    with pytest.raises(HTTPException, match="409"):
        server.record(approval(key))


def test_removed_assurance_mode_is_detected(db):
    data, files = prepare("repaired")
    key, stored = store_run(data, files, "recovery", "mode", connection=db)
    without = stored.copy()
    del without["assurance"]
    assert snapshot_content(without) != snapshot_content(stored)
    db.execute("UPDATE analyses SET snapshot=snapshot-'assurance' WHERE id=%s", (key,))
    assert not server.assessment(key)["valid"]
    with pytest.raises(HTTPException, match="409"):
        server.record(approval(key))


def test_scope_drift_cannot_reactivate_an_old_candidate(db):
    earlier = save(db)
    latest = save(db, tag="next")
    db.execute(
        "UPDATE analyses SET snapshot=jsonb_set(snapshot,'{custom,number}','555') WHERE id=%s",
        (latest,),
    )
    assert server.assessment(earlier)["current_run"] == latest
    assert not server.assessment(latest)["valid"]
    with pytest.raises(HTTPException, match="409"):
        server.record(approval(earlier))


def test_archive_result_must_match_saved_assessment(db):
    earlier = save(db, tests=[{"name": "check", "status": "failure"}])
    save(db, tag="newer")
    assert server.assessment(earlier)["status"] == "Needs review"
    db.execute(
        """UPDATE analyses SET snapshot=jsonb_set(snapshot,'{initial,status}','"Ready"')
           WHERE id=%s""",
        (earlier,),
    )
    result = server.assessment(earlier)
    assert result["archived"] and result["status"] == "Insufficient evidence"
    assert "stored assessment" in result["issues"][0]
    assert "initial" not in result


def test_legacy_history_remains_visible_without_authority(db):
    key = db.execute(
        "INSERT INTO analyses(snapshot,project) VALUES (%s,'sample') RETURNING id",
        (Jsonb(example()),),
    ).fetchone()[0]
    result = server.assessment(key)
    assert result["integrity"] == "legacy" and not result["valid"]
    assert "Legacy" in result["issues"][0]
    with pytest.raises(HTTPException, match="409"):
        server.record(approval(key))


def test_schema_upgrade_indexes_legacy_candidates_once(db):
    # The rollback fixture removes the whole schema at the end of this test.
    db.execute("CREATE SCHEMA upgrade_fixture")
    db.execute("SET LOCAL search_path TO upgrade_fixture")
    db.execute(
        """CREATE TABLE analyses(
               id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
               created timestamptz NOT NULL DEFAULT now(),
               snapshot jsonb NOT NULL)"""
    )
    db.execute(
        "INSERT INTO analyses(snapshot) VALUES (%s),(%s)",
        (Jsonb(example()), Jsonb(dict(example(number=2), probe=True))),
    )
    for _ in range(2):
        db.execute((ROOT / "schema.sql").read_text())
    records = server.reviews(Identity(), page=1)
    assert records["total"] == 1
    assert records["items"][0]["policy"] == "Legacy"
    assert not records["items"][0]["valid"]
    assert server.assessment(records["items"][0]["id"])["integrity"] == "legacy"


def test_queue_and_decision_detect_changed_artifact(db):
    key = save(db)
    reviewer = Identity(projects=("sample",))
    assert server.reviews(reviewer, page=1)["items"][0]["status"] == "Ready"
    db.execute(
        "UPDATE artifacts SET content='damage' WHERE analysis=%s AND name='run.json'",
        (key,),
    )
    assert not server.reviews(reviewer, page=1)["items"][0]["valid"]
    with pytest.raises(HTTPException, match="409"):
        server.record(approval(key), reviewer)


def test_suite_freshness_is_limited_to_the_related_project(db, monkeypatch):
    java = save(db, provenance={"suite_revision": "old-version"})
    independent = save(db, number=2)
    monkeypatch.setattr(review_index, "current_java_suite", lambda: "new-version")
    assert not server.assessment(java)["valid"]
    assert server.assessment(independent)["valid"]
    records = server.reviews(
        Identity(projects=("sample",)), page=1, filter="Stale or incomplete"
    )
    assert [r["id"] for r in records["items"]] == [java]
    assert records["items"][0]["provenance"]["suite_revision"] == "old-version"


def test_resolution_requires_current_direct_evidence():
    gap = {"valid": True, "rows": [{"key": "SET-104", "covered": False}]}
    dropped = {"valid": True, "rows": [{"key": "SET-101", "covered": False}]}
    closed = {
        "valid": True,
        "rows": [
            {"key": "SET-104", "covered": True, "direct": ["retry"], "level": "Direct"}
        ],
    }
    assert not delta(dropped, gap, [])["Resolved"]
    assert delta(dropped, gap, [])["Scope changed"] == ["SET-104"]
    assert delta(gap, dropped, [gap])["Reopened"] == ["SET-104"]
    assert delta(closed, gap, [])["Resolved"] == ["SET-104"]
    closed["rows"][0]["direct"] = []
    assert not delta(closed, gap, [])["Resolved"]


@pytest.mark.parametrize(
    "weak", ["declaration", "different identity", "partial", "inconsistent"]
)
def test_weak_evidence_never_assigns_cause(weak):
    test = prepare("original")[0]["tests"][0]
    assert investigate(test)["category"] == "Product defect"
    raw = deepcopy(test["proof"])
    if weak == "declaration":
        raw["origin"] = "declared"
    elif weak == "different identity":
        raw["calls"][0]["payment"] = 2
    elif weak == "partial":
        raw["checked"] = ["balance"]
    row = Proof.model_validate(raw).result()
    if weak == "inconsistent":
        row["assertions"][0]["actual"] = 1
    cause = investigate(row)
    assert cause["confidence"] == "Unresolved" and cause["origin"] == raw["origin"]
    assert "Capture" in cause["action"]
    attempts = [dict(row, environment="api", run=i) for i in (1, 2)]
    assert classify(attempts)["category"] == "Unknown"


def test_current_revision_filters_are_disjoint(db):
    actor = Identity("alex", ("recovery",), True)
    first = server.start_case(server.Practice(), actor)["id"]
    server.record(
        server.Decision(
            analysis=first,
            outcome="Hold",
            reviewer="alex",
            rationale="Missing expected settlement",
            previous=0,
            requirement="SET-104",
            owner="Scoped test owner",
            due=date(2028, 1, 1),
            followup="Check the account after retry",
        ),
        actor,
    )
    query = {"q": "Scoped test owner", "page": 1}
    assert not server.reviews(actor, **query)["items"]
    query["practice"] = True
    assert server.reviews(actor, filter="On hold", **query)["total"] == 1
    second = server.start_case(server.Practice(previous=first), actor)["id"]
    assert server.reviews(actor, filter="On hold", **query)["total"] == 0
    pending = server.reviews(actor, filter="Pending", **query)
    assert pending["total"] == 1 and pending["items"][0]["id"] == second
    assert not pending["items"][0]["history"]
    assert pending["items"][0]["followup"]["analysis"] == first


def test_queue_filters_pagination_and_permissions(db):
    viewer = Identity("reader", ("sample",), False)
    server.app.dependency_overrides[server.identify] = lambda: viewer
    try:
        for n in range(1, 6):
            save(db, n)
        old = save(db, 6, ended=(datetime.now(UTC) - timedelta(days=8)).isoformat())
        with TestClient(server.app) as client:
            first = client.get("/reviews?page=1&size=3").json()
            second = client.get("/reviews?page=2&size=3").json()
            assert first["total"] == second["total"] == 6
            assert len({r["id"] for r in first["items"] + second["items"]}) == 6
            assert first["items"][0]["id"] == old and not first["items"][0]["valid"]
            assert not first["can_practice"] and not first["practice_available"]
            assert client.get("/reviews?page=1&q=%235").json()["total"] == 1
            assert client.get("/reviews?page=1&q=%25").json()["total"] == 0
            assert client.get("/reviews?page=9").json()["items"] == []
            for params in ("page=0", "size=51", "filter=wrong"):
                assert client.get("/reviews?" + params).status_code == 422
    finally:
        server.app.dependency_overrides.pop(server.identify)


def test_queue_page_uses_one_query_at_10_and_100_reviews(
    db, monkeypatch, record_property
):
    statements = []

    class CountingCursor(psycopg.Cursor):
        def execute(self, query, *args, **kwargs):
            statements.append(query)
            return super().execute(query, *args, **kwargs)

    viewer = Identity(projects=("sample",))
    results = []
    for number in range(1, 101):
        save(db, number)
        if number not in (10, 100):
            continue
        with monkeypatch.context() as patch:
            patch.setattr(db, "cursor_factory", CountingCursor)
            start = perf_counter()
            page = server.reviews(viewer, page=1, size=5)
            elapsed = round((perf_counter() - start) * 1000, 2)
        assert len(statements) == 1
        assert "artifacts" not in statements[0] and "review_runs" not in statements[0]
        assert page["total"] == number and len(page["items"]) == 5
        results.append({"reviews": number, "queries": len(statements), "ms": elapsed})
        statements.clear()
    record_property("queue_samples", json.dumps(results))
