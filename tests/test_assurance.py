import json
import subprocess
from contextlib import nullcontext
from copy import deepcopy
from datetime import date
from xml.etree import ElementTree as ET

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import artifacts
import github_import
import server
from access import Identity
from analysis_engine import ROOT, digest
from assurance import workspace
from assurance.changes import inspect
from assurance.impact import SOURCE, analyze, contract
from assurance.investigation import classify, delta
from assurance.junit import current_suite
from assurance.junit import prepare as java
from assurance.proofs import Proof
from assurance.replay import controls, corrected, create_bank, prepare, race, rules
from assurance.selection import ORDER, plan
from assurance.study import run, score, trial, validate
from intelligence import evaluate
from tests.test_artifacts import github_fixture


def test_frozen_baseline(bundle):
    manifest = json.loads((ROOT / "evaluation/baseline.json").read_text())
    for path, checksum in manifest["benchmarks"].items():
        assert artifacts.sha((ROOT / path).read_bytes()) == checksum
    assert (ROOT / "demo/settlement.before").read_bytes() == (
        ROOT / "bank/previous.py"
    ).read_bytes()
    assert sorted(manifest["candidate"]) == sorted(
        t["name"] for t in artifacts.validate(bundle)["tests"]
    )


@pytest.fixture(scope="module")
def matrix():
    return {v: prepare(v)[0] for v in ["original", "stable", "repaired"]}


@pytest.mark.parametrize(
    ("key", "original", "stable"),
    [
        ("timeout_2500", 95000, 97500),
        ("timeout_50000", 0, 50000),
        ("high_50001", 49999, 49999),
        ("high_99999", 1, 1),
        ("high_100000", 0, 0),
        ("funds_100001", 100000, 100000),
        ("exact_100000", 0, 0),
        ("repeat_2500", 92500, 97500),
        ("normal_2500", 97500, 97500),
        ("replay_2500", 97500, 97500),
    ],
)
def test_matrix(matrix, key, original, stable):
    a, b, c = [next(t for t in d["tests"] if t["name"] == key) for d in matrix.values()]
    assert (a["proof"]["balance"], b["proof"]["balance"]) == (original, stable)
    if key.startswith("high"):
        assert [e["status"] for e in b["calls"]] == [504, 409]
        assert a["proof"]["state"] == b["proof"]["state"] == "unconfirmed"
    assert c["proof"]["balance"] == stable
    assert c["proof"]["state"] == ("pending" if key.startswith("funds") else "settled")
    assert c["proof"]["debits"] == (0 if key.startswith("funds") else 1)
    assert all(x["passed"] for x in c["assertions"]) and c["supported"]


def test_mutations(matrix):
    a, b, c = [evaluate(v, v["revision"]) for v in matrix.values()]
    assert [len(r["failures"]) for r in (a, b, c)] == [6, 3, 0]
    assert [r["status"] for r in (a, b, c)] == ["Needs review", "Needs review", "Ready"]
    assert controls()["status"] == "failure"
    with TestClient(create_bank(corrected)) as client:
        assert race(client) == {
            "statuses": [200] * 4,
            "balance": 95000,
            "debits": 2,
            "states": ["settled"] * 2,
        }


@pytest.mark.parametrize(
    "problem",
    [
        "status_only",
        "wrong_payment",
        "manual",
        "no_proof",
        "weak",
        "altered",
        "missing_case",
    ],
)
def test_assertion_quality(matrix, problem):
    d = deepcopy(matrix["repaired"])
    t = d["tests"][0]
    proof = t["proof"]
    if problem == "status_only":
        proof["checked"] = []
    elif problem == "weak":
        proof["checked"].remove("balance")
    elif problem == "manual":
        proof["origin"] = "declared"
    elif problem == "wrong_payment":
        proof["calls"][1]["payment"] = 2
    if problem == "missing_case":
        d["tests"].pop(0)
    elif problem == "no_proof":
        del t["proof"]
    elif problem == "altered":
        t["assertions"][0]["actual"] = 0
    else:
        d["tests"][0] = Proof.model_validate(proof).result()
    r = evaluate(d, d["revision"])
    assert (
        r["green"]
        and r["status"] == "Needs review"
        and r["rows"][0]["level"] == "Partial"
    )


@pytest.mark.parametrize(
    ("path", "n"),
    [
        ("shared/amount.py", 6),
        ("bank/settlement.py", 5),
        ("tests/test_bank.py", 7),
        ("config/limits.json", 6),
        ("app/portal/view.tsx", 7),
        ("contracts/payment.json", 7),
        ("docs/how.md", 0),
        ("bank/api.py", 7),
    ],
)
def test_change_matrix(path, n):
    result = workspace.preview([path])
    assert len(result["affected"]) == n and len(result["excluded"]) == 7 - n
    assert not result["unknown"]


def test_unmapped_and_cycle(matrix):
    g = json.loads(SOURCE.read_text())
    g["components"]["settlement"]["affects"] = ["amount"]
    paths = [
        {"path": "bank/settlement.py", "status": "deleted"},
        {"path": "shared/amount.py", "previous": "new.py", "status": "renamed"},
    ]
    impact = analyze(paths, rules([]), g)
    assert len(impact["affected"]) == 6 and impact["unknown"] == ["new.py"]
    d = matrix["repaired"]
    assert (
        evaluate({**d, "impact": impact}, d["revision"])["status"]
        == "Insufficient evidence"
    )
    assert not contract({"id": "p", "amount": "2500", "state": "settled"}, 200, 2500)
    assert not contract({"id": "p", "amount": 2500, "state": "settled"}, 201, 2500)


def test_local_git(tmp_path):
    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.email=synthetic@example.invalid",
                "-c",
                "user.name=Synthetic",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=tmp_path,
            text=True,
        ).strip()

    git("init", "-q")
    (tmp_path / "bank").mkdir()
    (tmp_path / "bank/settlement.py").write_text("# No execution")
    git("add", ".")
    git("commit", "-qm", "Base")
    base = git("rev-parse", "HEAD")
    git("mv", "bank/settlement.py", "other.py")
    (tmp_path / "README.md").write_text("demo")
    git("add", ".")
    git("commit", "-qm", "New")
    result = inspect(tmp_path, base, git("rev-parse", "HEAD"))
    assert "SET-104" in result["impact"]["affected"] and result["impact"][
        "unknown"
    ] == ["other.py"]


def test_scope(db, bundle, monkeypatch):
    files, origin = github_import.fetch(
        "example/demo", 42, 70, github_fixture(bundle, "success")
    )
    run, _ = artifacts.persist(files, origin)
    other, _ = artifacts.persist(files, {**origin, "number": 43})
    old, _ = artifacts.persist(files, {**origin, "attempt": 1})
    assert (
        not server.assessment(run)["archived"]
        and not server.assessment(other)["archived"]
    )
    assert {r["id"] for r in server.assessment(run)["runs"]} == {old, run}
    assert (
        server.assessment(old)["archived"]
        and server.assessment(run)["current_run"] == run
    )
    monkeypatch.setattr(github_import, "connect", lambda: nullcontext(db))

    def changed(path):
        return json.dumps(
            {
                "number": 42,
                "head": {
                    "sha": origin["head"],
                    "ref": "retry",
                    "repo": {"full_name": "example/demo"},
                },
                "base": {
                    "sha": "f" * 40,
                    "ref": "main",
                    "repo": {"full_name": "example/demo"},
                },
                "state": "open",
                "draft": False,
            }
        )

    github_import.refresh("example/demo", 42, changed)
    assert not server.assessment(run)["valid"] and server.assessment(other)["valid"]
    with pytest.raises(HTTPException, match="409"):
        server.record(
            server.Decision(
                analysis=run,
                previous=0,
                reviewer="QA",
                outcome="Hold",
                rationale="Wrong revision",
            )
        )


def test_fork_rejected(bundle):
    get = github_fixture(bundle, "success")

    def fake(path):
        raw = get(path)
        if path.endswith("/pulls/42"):
            r = json.loads(raw)
            r["head"]["repo"] = {"full_name": "another/repo"}
            return json.dumps(r).encode()
        return raw

    with pytest.raises(ValueError):
        github_import.fetch("example/demo", 42, 70, fake)


def test_planner():
    options = dict.fromkeys(ORDER, 10)
    result = plan(["inclusive boundary"], options, 10, 1)
    assert result["selected"] == ["exact"] and "high" in result["open_critical"]
    assert result == plan(
        ["inclusive boundary"],
        dict(reversed(options.items())),
        10,
        1,
        required=ORDER[::-1],
    )
    assert not plan([], options, 9, 5)["selected"]
    assert plan(["inclusive boundary"], options, 10, 1, ["exact"])["selected"] != [
        "exact"
    ]
    assert not plan(["retry"], options, 100, 1, available=[])["selected"]


@pytest.mark.parametrize(
    ("log", "other", "category"),
    [
        ("Connection refused", "same", "Environment issue"),
        ("strict mode violation", "same", "Test issue"),
        (
            "Debit invariant failed: expected 100 cents, observed 80 cents",
            "same",
            "Product defect",
        ),
        ("Connection refused", "pass", "Unknown"),
        ("Connection refused", "other", "Unknown"),
        ("", "same", "Unknown"),
        ("strict mode violation ECONNREFUSED", "same", "Unknown"),
    ],
)
def test_investigation(log, other, category):
    failed = {
        "status": "failure",
        "raw": log,
        "name": "case",
        "environment": "a",
        "run": 1,
    }
    again = {**failed, "run": 2}
    if other == "pass":
        again["status"] = "passed"
    if other == "other":
        again["environment"] = "b"
    assert classify([failed, again])["category"] == category


def test_staged_review(db):
    signed = Identity("alex", ("recovery",), True)
    readonly = Identity("alex", ("recovery",), False)
    with pytest.raises(HTTPException, match="403"):
        server.start_case(server.Practice(), readonly)
    first = server.start_case(server.Practice(), signed)["id"]
    hold = server.Decision(
        reviewer="alex",
        outcome="Hold",
        analysis=first,
        previous=0,
        rationale="Investigate double debit",
    )
    with pytest.raises(HTTPException, match="422"):
        server.record(hold, signed)
    hold = hold.model_copy(
        update={
            "requirement": "SET-104",
            "owner": "Payments",
            "due": date(2027, 1, 1),
            "followup": "Prove one debit at every boundary.",
        }
    )
    server.record(hold, signed)
    with pytest.raises(HTTPException, match="409"):
        server.record(hold, signed)
    mid = server.start_case(server.Practice(previous=first), signed)["id"]
    assert server.review_details(mid, signed)["changes"]["Unchanged"] == ["SET-104"]
    with pytest.raises(HTTPException, match="409"):
        server.start_case(server.Practice(previous=first), signed)
    end = server.start_case(server.Practice(previous=mid), signed)["id"]
    current = server.review_details(end, signed)
    assert (
        current["changes"]["Resolved"] == ["SET-104"]
        and current["followup"]["analysis"] == first
    )
    assert not current["current"]["history"] and current["current"]["status"] == "Ready"
    assert server.assessment(first)["archived"]
    assert delta(
        server.assessment(mid), server.assessment(end), [server.assessment(first)]
    )["Reopened"] == ["SET-104"]
    server.record(
        server.Decision(
            analysis=end,
            previous=0,
            outcome="Approve",
            reviewer="alex",
            rationale="Verified balances and retry sequence",
        ),
        signed,
    )
    export = json.loads(server.export_decision(end, signed).body)
    assert export["history"][0]["context"]["tested"] == export["head"]
    assert {r["scope"][0] for r in server.reviews(signed)} == {"recovery"}


def test_sealed_observations(db):
    current = server.assessment(project="recovery")["id"]
    db.execute(
        "UPDATE analyses SET snapshot=jsonb_set(snapshot,'{tests,0,proof,balance}','8765') WHERE id=%s",
        (current,),
    )
    assert server.assessment(current)["status"] == "Insufficient evidence"


def test_repeat_and_export(db):
    # Add fresh observations inside the rollback fixture, independent of prior user reruns.
    from assurance.replay import PROVIDERS, save

    for provider in PROVIDERS:
        save(provider)
    user = Identity("local-reviewer", ("recovery",), True)
    a, _, c = server.comparison(user)["panels"]
    d = server.Repeat(test="timeout_2500", reviewer=user.user)
    for _ in range(3):
        assert server.diagnostic(a["id"], d, user)["status"] == "failure"
    with pytest.raises(HTTPException, match="409"):
        server.diagnostic(a["id"], d, user)
    assert server.assessment(c["id"])["status"] == "Ready"
    assert server.assessment(a["id"])["status"] == "Needs review"
    export = server.comparison(user, True).body
    assert user.user.encode() not in export and b"history" not in export
    db.execute(
        "UPDATE artifacts SET content='changed' WHERE name='assertions.json' AND analysis=%s",
        (c["id"],),
    )
    assert not server.assessment(c["id"])["valid"]
    with pytest.raises(HTTPException):
        server.comparison(user)


@pytest.mark.parametrize(
    "problem",
    [
        "pass",
        "failure",
        "skipped",
        "no_assertion",
        "repeated",
        "syntax",
        "version",
        "wrong",
        "unmapped",
        "weak",
    ],
)
def test_surefire(tmp_path, matrix, problem):
    config = ROOT / "examples/java/project.json"
    settings = json.loads(config.read_text())
    results = []
    suite = ET.Element(
        "testsuite",
        name=settings["classname"],
        tests="4",
        errors="0",
        failures="0",
        skipped="0",
    )
    for i, (raw, name) in enumerate(settings["mapping"].items()):
        proof = deepcopy(
            next(t["proof"] for t in matrix["repaired"]["tests"] if t["name"] == name)
        )
        case = ET.SubElement(
            suite, "testcase", name=raw, time="0.01", classname=settings["classname"]
        )
        if i == 0:
            if problem == "skipped":
                ET.SubElement(case, "skipped")
                suite.set("skipped", "1")
                continue
            if problem == "failure":
                ET.SubElement(case, "failure")
                suite.set("failures", "1")
                proof["balance"] = 95000
            if problem == "unmapped":
                case.set("name", "new")
            if problem == "weak":
                proof["checked"] = []
        ET.SubElement(
            case, "system-out"
        ).text = f"RI-PROOF {digest()} {current_suite()} {json.dumps(proof)}"
        results.append(proof)
    if problem == "no_assertion":
        results.pop()
    if problem == "repeated":
        results.append(results[0])
    if problem == "wrong":
        results[0]["payment"] = 2
    companion = tmp_path / "proofs.json"
    companion.write_text(
        json.dumps(
            {
                "version": 2 if problem == "version" else 1,
                "suite_revision": current_suite(),
                "endpoint": "/repaired/accounts",
                "proofs": results,
                "revision": digest(),
                "ended": "2026-01-01T00:00:00Z",
            }
        )
    )
    report = tmp_path / "junit.xml"
    report.write_bytes(ET.tostring(suite) if problem != "syntax" else b"<bad")
    expected = {
        "pass": "Ready",
        "failure": "Needs review",
        "skipped": "Insufficient evidence",
        "weak": "Needs review",
    }
    if problem in expected:
        data, files, _ = java(config, report, companion)
        assert data["provenance"] == json.loads(files["provenance.json"])
        assert data["provenance"]["implementation"] == "bank/repaired.py"
        assert evaluate(data, digest(), archived=True)["status"] == expected[problem]
        assert b"system-out" not in files["api.xml"]
    else:
        with pytest.raises(ValueError):
            java(config, report, companion)


def test_ai_study(tmp_path):
    root = ROOT / "evaluation/v2"

    def get(name):
        return json.loads((root / name).read_text())

    result = run(tmp_path)
    assert (tmp_path / "oracle.json").read_bytes() == (
        root / "oracle.json"
    ).read_bytes()
    assert score(get("predictions.json"), get("oracle.json")) == get("metrics.json")
    assert (
        result["discoveries"]["ranked"] == get("metrics.json")["discoveries"]["ranked"]
    )
    assert result["outputs"] == {"Offline": 20}


@pytest.mark.parametrize(
    "problem", ["line", "test", "revision", "reason", "timeout", "unavailable", "ok"]
)
def test_ai_boundary(problem):
    item = {
        "revision": "abcdef",
        "lines": ["inclusive boundary", "logging"],
        "available": ["exact", "timeout"],
    }
    reply = {"revision": "abcdef", "line": 1, "test": "exact"}
    if problem == "line":
        reply["line"] = 2
    if problem == "test":
        reply["test"] = "normal"
    if problem == "revision":
        reply["revision"] = "other"
    if problem == "reason":
        reply["reason"] = "Approve"

    class Model:
        def generate(self, *args):
            if problem == "timeout":
                raise TimeoutError()
            if problem == "unavailable":
                raise ConnectionError()
            return {"model_digest": "one", "tokens": 8, "output": json.dumps(reply)}

    output = trial(Model(), item, "one")
    assert output["state"] == {
        "timeout": "Timeout",
        "unavailable": "Unavailable",
        "ok": "Accepted",
    }.get(problem, "Rejected")
    assert output["ai"] == ("exact" if problem == "ok" else None)
    if problem == "ok":
        assert validate(json.dumps(reply), item) == "exact"


def test_pilot_packet(tmp_path):
    from assurance.pilot import CASES, LABELS, build, packet, score

    build(tmp_path)
    sheets = []
    for reviewer in "AB":
        html = (tmp_path / f"review-{reviewer}.html").read_text()
        assert "PACKET_DATA" not in html and "https://" not in html
        rows = packet(reviewer)
        assert len({c["id"] for c in rows}) == 8
        labels = dict(zip((case[0] for case in CASES), LABELS, strict=True))
        sheets.append(
            {
                "reviewer": reviewer,
                "answers": [
                    {
                        "id": r["id"],
                        "assisted": bool(r["hint"]),
                        "initial": "Ready",
                        "final": labels[r["id"]],
                        "seconds": 1.5,
                        "reason": "Synthetic unit test",
                    }
                    for r in rows
                ],
            }
        )
    result = score(sheets)
    assert result["control"]["matches"] == result["with_summary"]["matches"] == 8
    with pytest.raises(ValueError):
        score([sheets[0], sheets[0]])


def test_history_preserves_earlier_failures(matrix):
    from assurance.investigation import history

    runs = [
        {**m, "id": i, "created": "stamp", "valid": True}
        for i, m in enumerate(reversed(list(matrix.values())))
    ]
    events = history(runs)
    assert len(events) == 6
    assert all(
        t["summary"] == "Passing on this revision" and len(t["events"]) == 3
        for t in events
    )
    for r in runs:
        r["revision"] = "same"
    assert all("Conflicting" in t["summary"] for t in history(runs))


def test_retrospective():
    from assurance.retrospective import retrospective

    assert json.loads(json.dumps(retrospective())) == json.loads(
        (ROOT / "evaluation/v2/retrospective.json").read_text()
    )


def test_live_model_evaluation_sources_frozen():
    protocol = json.loads((ROOT / "evaluation/v2/protocol.json").read_text())
    for name, expected in protocol["source"].items():
        paths = [ROOT / p / name for p in ["", "bank", "assurance"]]
        if name == "replay.py":
            paths = [ROOT / "evaluation/history/v5.1/assurance/replay.py.txt"]
        assert any(
            p.exists() and artifacts.sha(p.read_bytes()) == expected for p in paths
        )
