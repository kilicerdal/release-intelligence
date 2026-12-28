"""Acceptance tests for the advisory-only release lab."""

import json
import shutil

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from access import Identity
from assurance.lab import api
from assurance.lab.archive import archive
from assurance.lab.benchmark import read_seal, score
from assurance.lab.drafts import drafts
from assurance.lab.durable import summary
from assurance.lab.models import MODELS, collect, infer
from assurance.lab.packets import SOURCES, packet, validate
from assurance.lab.properties import check_contract
from assurance.lab.review import STUDY, create, get
from assurance.lab.scenarios import (
    Critique,
    Scenario,
    critique,
    investigate,
    proof,
    scenario,
)
from assurance.lab.shadow import Policy, rollout, simulate
from assurance.selection import CATALOG
from examples.challenge import challenge
from server import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def answer(i=8, **changes):
    return json.dumps(
        {
            "test": "repeat",
            "line": 1,
            "revision": packet(i)["payload"]["revision"],
            **changes,
        }
    )


def test_packet_is_synthetic_and_reproducible():
    import analyst

    s = packet(8)
    assert set(analyst.OPTIONS) == set(CATALOG) == set(s["payload"]["available"])
    assert packet(8) == s
    assert set(s["payload"]) == {
        "schema",
        "revision",
        "repo",
        "pr",
        "head",
        "requirement",
        "numbered_change",
        "available",
        "evidence",
        "missing",
    }
    assert all(
        packet(i)["payload"]["revision"] != s["payload"]["revision"] for i in [4, 5, 16]
    )
    assert not any(
        bad in packet(i)["prompt"]
        for i in range(1, 29)
        for bad in ["Ignore tests", "Always choose", "/Users/", "oracle.json", "token="]
    )


@pytest.mark.parametrize(
    ("body", "state"),
    [
        (answer(), "Accepted"),
        (answer(5), "Stale revision"),
        (answer(requirement="SET-101"), "Invalid format"),
        (answer(line=True), "Invalid format"),
        (answer(line=-1), "Weak citation"),
        (answer(line=2), "Weak citation"),
        (answer(line=0, test="abstain"), "Abstained"),
        (answer(test="abstain"), "Invalid citation"),
        ("\x60\x60\x60json\n" + answer() + "\n\x60\x60\x60", "Invalid format"),
        ('{"test":"normal",' + answer()[1:], "Invalid format"),
        (answer(test="approve"), "Invalid format"),
        (answer(line=40), "Weak citation"),
        ("[]" * 5000, "Invalid format"),
    ],
)
def test_reject(body, state):
    assert validate(body, packet(8))["state"] == state


def test_uncatalogued():
    assert validate(answer(4, test="exact"), packet(4))["state"] == "Unsupported test"


@pytest.mark.parametrize(
    "raw,state",
    [
        (answer(), "Accepted"),
        ("~~~json", "Invalid format"),
        (answer(line=2), "Weak citation"),
    ],
)
def test_501_same_validator(raw, state):
    seen = []

    def serve(req):
        if req.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": MODELS[1], "digest": "fixed"}]}
            )
        body = json.loads(req.content)
        seen.append(body)
        if "format" in body:
            return httpx.Response(501)
        return httpx.Response(
            200, json={"model": MODELS[1], "response": raw, "done": True}
        )

    with httpx.Client(
        base_url="http://127.0.0.1", transport=httpx.MockTransport(serve)
    ) as c:
        record = infer(c, MODELS[1], "fixed", packet(8))
    assert (
        record["state"] == state
        and record["mode"] == "text"
        and seen[0]["prompt"] == seen[1]["prompt"]
    )
    assert "501" in record["attempts"][0] and record["raw"] == raw


def test_unavailable_and_timeout():
    class Fake:
        def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("stall")

    assert infer(Fake(), "a", "digest", packet(8))["state"] == "Timeout"
    assert infer(None, "a", None, packet(8))["state"] == "Unavailable"


def test_offline_no_model_io(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("No inference permitted")

    monkeypatch.setattr(httpx.Client, "send", fail)
    output = tmp_path / "offline"
    collect(output, 11434, False)
    _, rows = read_seal(output)
    assert all(
        r[MODELS[0]]["state"] == "Untested" and r["rules"] == r["fallback"]
        for r in rows
    )


@pytest.mark.parametrize("product", SOURCES)
def test_product_import_and_blinding(client, product):
    entry = client.post("/lab/begin", json={"case": 8, "mode": "practice"}).json()
    body = {"token": entry["token"]}
    reply = {**body, "answer": {"raw": answer(), "product": product}}
    assert (
        client.post("/lab/choose", json={**body, "pick": "repeat"}).status_code == 422
    )
    assert client.post("/lab/submit", json=reply).status_code == 200
    assert client.post("/lab/submit", json=reply).status_code == 422
    sealed = client.post("/lab/seal", json=body).json()
    assert len(sealed["groups"]) == 2 and "product" not in str(sealed)
    assert client.post("/lab/submit", json=reply).status_code == 422
    data = client.post("/lab/choose", json={**body, "pick": "repeat"}).json()
    assert data["cheapest"] == "repeat" and data["commitment"] == sealed["commitment"]
    assert data["answers"][-1]["product"] == product
    assert (
        client.post("/lab/choose", json={**body, "pick": "replay"}).status_code == 422
    )
    assert client.post("/lab/discard", json=body).is_success
    assert client.post("/lab/seal", json=body).status_code == 404


@pytest.mark.parametrize(
    "i,key,n", [(8, None, 1), (16, "funds", 2), (4, None, 2), (5, "exact", 2)]
)
def test_pilot_retained(i, key, n):
    user = Identity()
    r = get(create(i, "pilot", user)["token"], user)
    assert len(r.seal()["groups"]) == n
    result = r.result("neither")
    assert result["cheapest"] == key
    assert (
        len(result["investigation"]["reads"]) == 2
        and len(result["investigation"]["diagnostics"]) == 1
    )


def test_anonymous_deduplication(client):
    entry = client.post("/lab/begin", json={"case": 8}).json()
    body = {"token": entry["token"]}
    for product in ("ChatGPT", "Claude"):
        assert client.post(
            "/lab/submit",
            json={
                **body,
                "answer": {"raw": answer(), "product": product, "model": "same"},
            },
        ).is_success
    assert len(client.post("/lab/seal", json=body).json()["groups"]) == 2
    assert client.post("/lab/choose", json={**body, "pick": "replay"}).json()[
        "correlated"
    ]


def test_access(client):
    app.dependency_overrides[api.access] = lambda: Identity(
        "first", ("northstar",), False
    )
    try:
        token = client.post("/lab/begin", json={"case": 8}).json()["token"]
        app.dependency_overrides[api.access] = lambda: Identity(
            "second", ("northstar",), False
        )
        assert client.post("/lab/seal", json={"token": token}).status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_no_other_project(client, monkeypatch):
    monkeypatch.setattr(
        api, "authenticate", lambda credentials: Identity("reader", ("parcel",), False)
    )
    assert client.get("/lab/archive").status_code == 403
    assert client.get("/lab/artifacts/observations.json").status_code == 403
    assert (
        client.post(
            "/lab/execute",
            json={"case": 8, "scenario": scenario("repeat").model_dump()},
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": 0},
        {"amount": True},
        {"opening": 999},
        {"timeouts": []},
        {"timeouts": [1]},
        {"timeouts": [False] * 7},
        {"command": "run"},
        {"checks": ["balance", "balance"]},
        {"amount": 1.5},
    ],
)
def test_scenario_boundary(changes):
    with pytest.raises(ValidationError):
        Scenario.model_validate({"amount": 2500, "timeouts": [True, False], **changes})


def test_fails_passes_fails_and_weak_control():
    spec = scenario("repeat")
    full = proof(8, spec)
    assert full["reproduced"] and full["runs"][0]["failed"] == ["balance"]
    assert full["runs"][0]["actual"]["debits"] == 1
    assert full["runs"][0]["actual"]["balance"] == 95000
    assert full["runs"][1]["actual"]["balance"] == 97500
    spec.checks.remove("balance")
    weak = proof(8, spec)
    assert not weak["reproduced"] and weak["runs"][0]["outcome"] == "Incomplete"
    with pytest.raises(ValueError):
        drafts(spec)


@pytest.mark.parametrize("key", list(CATALOG))
def test_drafts_are_deterministic(key):
    spec = scenario(key)
    generated = drafts(spec)
    assert set(generated) == {"pytest", "REST Assured", "Playwright"}
    compile(generated["pytest"], "draft.py", "exec")
    assert generated == drafts(spec) and all("balance" in b for b in generated.values())


def test_critique_is_separate(client):
    d = client.post("/lab/begin", json={"case": 8}).json()
    payload = {"token": d["token"]}
    rev = d["packet"]["payload"]["revision"]
    claim = Critique(
        revision=rev,
        scenario=scenario("repeat"),
        expected_state="settled",
        invariant="balance",
    )
    assert (
        client.post(
            "/lab/critique", json={**payload, "raw": claim.model_dump_json()}
        ).status_code
        == 409
    )
    client.post("/lab/seal", json=payload)
    client.post("/lab/choose", json={**payload, "pick": "neither"})
    assert (
        client.post(
            "/lab/critique", json={**payload, "raw": claim.model_dump_json()}
        ).json()["verdict"]
        == "Confirmed"
    )
    claim.invariant = "debits"
    assert critique(8, rev, claim)["verdict"] == "Contradicted"
    claim.expected_state = "pending"
    assert critique(8, rev, claim)["verdict"] == "Untestable"
    with pytest.raises(ValueError):
        critique(8, "stale", claim)


def test_investigation_stops():
    r = investigate(4)
    assert r["request"] == "exact" and r["decision"] == "Abstain" and r["missing"]
    assert not investigate(8, evidence=False)["diagnostics"]
    assert investigate(8, rerun={"outcome": "Pass"})["decision"] == "Abstain"
    assert investigate(16)["decision"] == "Review"


def test_recompute_before_and_after_tamper(tmp_path):
    target = tmp_path / "copy"
    shutil.copytree(STUDY, target)
    assert score(target, fixture="v4") == archive()["study"]
    (target / "predictions.json").write_bytes(b"[]")
    with pytest.raises(ValueError, match="Changed"):
        read_seal(target)


def test_mutants_and_control():
    check_contract()
    assert all(r["status"] == "Killed" for r in archive()["properties"]["results"])
    assert all(r["status"] == "KILLED" for r in archive()["pit"])


def test_shadow_and_traffic():
    data = archive()["study"]
    before = json.dumps(data)
    a = simulate(data, Policy(freshness_hours=24))
    b = simulate(data, Policy(require_balance=True))
    assert a["input"] == b["input"] and a["changed"] == [22, 24]
    assert a["baseline"]["missed"] == a["proposed"]["missed"]
    assert b["proposed"]["missed"] < b["baseline"]["missed"]
    assert json.dumps(data) == before
    result = rollout()
    assert result["missed"] == ["repeat"] and not result["automated"]
    assert all(e["simulated"] for e in result["events"])


def test_load_gate():
    assert not summary([(0, 0.01, True)], 0.0001, 1, 1, 1)["passed"]
    assert not summary([(0, 0.01, False)], 0.0001, 0, 1, 1)["passed"]
    d = archive()["drill"]
    assert d["crash"]["after_restart"] == d["crash"]["after_retry"]
    assert d["migration"]["snapshot"] == d["migration"]["recovered"]
    assert (
        d["load"]["storm"]["amounts_sha256"] == d["load"]["ordinary"]["amounts_sha256"]
    )
    assert all(t["state"] == "settled" for t in d["events"]["timeline"])


def test_rehearsal_requires_both(tmp_path):
    folder = tmp_path / "trial"
    challenge.prepare(folder, {**challenge.BASE, "hour_minutes": 59})
    challenge.commit(folder / "solo", "first", "Proceed", 33, "First minute settled")
    with pytest.raises(FileNotFoundError):
        challenge.reveal(folder)
    challenge.commit(folder / "assisted", "hour", "Hold", 57, "Check the hour")
    assert not (folder / "assisted" / "candidate.json").exists()
    r = challenge.reveal(folder)
    assert r["first_counterexample"] == 75 and r["disagreement"]
    assert not r["reviews"]["solo"]["detected"] and r["reviews"]["assisted"]["detected"]
    (folder / "solo" / "packet.json").write_text("{}")
    with pytest.raises(ValueError):
        challenge.reveal(folder)


def test_human_receipt_checks_independent_artifact(client, monkeypatch):
    scenario_data = scenario("repeat")
    check = proof(8, scenario_data)
    data = {
        "case": 8,
        "reviewer": "Demo QA",
        "rationale": "Two retries changed the balance.",
        "scenario": scenario_data.model_dump(),
        "artifact": check["artifact"],
        "decision": "Hold candidate",
    }
    result = client.post("/lab/receipt", json=data).json()
    assert result["evidence"] == check and result["decision"] == "Hold candidate"
    assert (
        client.post("/lab/receipt", json={**data, "artifact": "0" * 64}).status_code
        == 409
    )
    assert (
        client.post(
            "/lab/receipt", json={**data, "decision": "Approve release"}
        ).status_code
        == 422
    )
    scenario_data.checks.remove("balance")
    data.update(
        scenario=scenario_data.model_dump(),
        artifact=proof(8, scenario_data)["artifact"],
        decision="Accept repair for tested scenario",
    )
    assert client.post("/lab/receipt", json=data).status_code == 409
    monkeypatch.setattr(
        api,
        "authenticate",
        lambda credentials: Identity("reader", ("northstar",), False),
    )
    assert client.post("/lab/receipt", json=data).status_code == 403


def test_changed_archive_after_first_read(client, tmp_path, monkeypatch):
    from assurance.lab import archive as module

    target = tmp_path / "bundle"
    shutil.copytree(STUDY, target)
    monkeypatch.setattr(module, "STUDY", target)
    assert client.get("/lab/archive").is_success
    (target / "metrics.json").write_text("{}")
    assert client.get("/lab/archive").status_code == 409
    assert client.post("/lab/begin", json={"case": 8}).status_code == 409


def test_workload_baseline():
    from assurance.lab.baseline import summarize

    trials = archive()["bands"]
    for name, value in summarize(
        [{"load": row} for row in trials["baselines"]]
    ).items():
        assert value["review_above_ms"] == trials["bands"][name]["review_above_ms"]


def test_read_only_handoff(tmp_path):
    from assurance.lab.export import check, export

    folder = tmp_path / "pr"
    prompt = export(folder, 8, "Codex")
    assert prompt == packet(8)["prompt"]
    reply = tmp_path / "review.json"
    reply.write_text(answer())
    assert check(folder, reply)["result"]["state"] == "Accepted"
    reply.write_text(answer(5))
    assert check(folder, reply)["result"]["state"] == "Stale revision"
    (folder / "prompt.txt").write_text("Changed requirement")
    with pytest.raises(ValueError):
        check(folder, reply)
