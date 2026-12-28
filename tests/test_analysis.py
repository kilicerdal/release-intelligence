from contextlib import nullcontext

import pytest
from fastapi import HTTPException

import server
from analysis_engine import assess, connect, evidence
from artifacts import store_run


@pytest.fixture
def snapshot():
    data = evidence()
    tests = [
        {"name": t, "status": "passed"} for req in data["requirements"] for t in req[-1]
    ]
    return dict(data, tests=tests, complete=True)


def test_green_gap(snapshot):
    report = assess(snapshot, snapshot["revision"])
    assert report["green"] and report["status"] == "Needs review"
    assert [r["key"] for r in report["rows"] if not r["covered"]] == ["SET-104"]


@pytest.mark.parametrize(
    "scenario,expected",
    [
        ("stale", "Insufficient evidence"),
        ("missing", "Insufficient evidence"),
        ("incomplete", "Insufficient evidence"),
        ("failed", "Needs review"),
        ("covered", "Ready"),
        ("omitted", "Needs review"),
    ],
)
def test_rules(snapshot, scenario, expected):
    snapshot["requirements"][0][-1].append("timeout")
    snapshot["tests"].append(
        {"name": "timeout", "status": "failure" if scenario == "failed" else "passed"}
    )
    if scenario == "omitted":
        snapshot["tests"].pop()
    if scenario == "missing":
        snapshot["tests"] = []
    if scenario == "incomplete":
        snapshot["complete"] = False
    assert (
        assess(snapshot, "old" if scenario == "stale" else snapshot["revision"])[
            "status"
        ]
        == expected
    )


def test_audit(snapshot, monkeypatch):
    with connect() as db, db.transaction(force_rollback=True):
        monkeypatch.setattr(server, "connect", lambda: nullcontext(db))

        def insert(delivery):
            return store_run(
                snapshot, {"run.json": b"{}"}, "northstar", delivery, connection=db
            )[0]

        run = insert("audit-first")
        body = server.Decision(
            analysis=run,
            previous=0,
            reviewer="Test QA",
            outcome="Hold",
            rationale="Missing timeout evidence",
        )
        result = server.record(body)
        assert result["history"][0]["assessment"] == "Needs review"
        with pytest.raises(HTTPException, match="409"):
            server.record(body)
        body.previous = result["history"][0]["id"]
        body.outcome = "Approve"
        body.rationale = "Override for isolated demo"
        with pytest.raises(HTTPException, match="422"):
            server.record(body)
        body.followup = "Recheck before deployment"
        body.accept_risk = True
        server.record(body)
        insert("audit-second")
        old = server.assessment(run)
        assert old["archived"]
        assert [d["outcome"] for d in old["history"]] == ["Approve", "Hold"]
        with pytest.raises(HTTPException, match="409"):
            server.record(body)


@pytest.mark.parametrize("error", ["source", "requirement", "scenario", "none"])
def test_model_gate(snapshot, error):
    from analyst import Pick, validate

    pick = Pick(
        requirement="SET-101" if error == "requirement" else "SET-104",
        test="normal" if error == "scenario" else "timeout",
        added_line="invented"
        if error == "source"
        else next(
            line[1:].strip() for line in snapshot["diff"] if line.startswith("+ ")
        ),
    )
    report = assess(snapshot, snapshot["revision"])
    if error == "none":
        assert "$975" in validate(pick, report, snapshot["diff"])
    else:
        with pytest.raises(ValueError):
            validate(pick, report, snapshot["diff"])
