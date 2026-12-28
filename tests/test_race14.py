"""Real PostgreSQL replay, deterministic controls, access checks and failure cleanup."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from assurance.field import api, race14, refunds
from assurance.rollout.api import capacity

ENDPOINT = "/field/race"
WAIT = {"schedule": "wait", "first": "Wallet", "policy": "candidate"}
TRANSFER = {"schedule": "deadlock"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    service = FastAPI()
    service.include_router(api.router)
    with TestClient(service) as browser:
        yield browser


def _schemas(monkeypatch):
    schemas = set()
    generate = refunds.uuid4

    def remember():
        value = generate()
        schemas.add("ri_refund_" + value.hex)
        return value

    monkeypatch.setattr(refunds, "uuid4", remember)
    return schemas


def _removed(schemas):
    assert schemas
    with refunds.connect() as db:
        assert not db.execute(
            "SELECT 1 FROM pg_namespace WHERE nspname = ANY(%s)", (list(schemas),)
        ).fetchall()


def test_saved_matrix_and_fresh_observations_cover_every_schedule_with_no_schema_left(
    monkeypatch,
):
    schemas = _schemas(monkeypatch)
    records = json.loads(race14.SOURCE.read_text())
    assert len(records) == 17
    for plan, saved in zip(race14.schedules(), records, strict=True):
        race14.verify(plan, saved)
        live = race14.run(plan)
        if isinstance(plan, race14.Transfer):
            # PostgreSQL is free to abort either transfer in a fresh run.
            for result in (saved, live):
                assert_transfer(result)
        else:
            assert saved == live
            reverse = plan.first == "Portal"
            if plan.schedule == "rollback":
                expected = [("Wallet", 6000)] if reverse else [("Portal", 5000)]
            elif plan.schedule == "serial" or plan.policy == "guarded":
                expected = (
                    [("Portal", 5000), ("Wallet", 0)]
                    if reverse
                    else [("Wallet", 6000), ("Portal", 0)]
                )
            else:
                expected = (
                    [("Portal", 5000), ("Wallet", 6000)]
                    if reverse
                    else [("Wallet", 6000), ("Portal", 5000)]
                )
            final = live["final"]
            assert [(row[1], row[4]) for row in final["journal"]] == expected
            assert sum(row[4] for row in final["journal"]) + final["remaining"] == 10000
            assert live["blockedBy"] == (
                plan.first if plan.schedule in {"wait", "rollback"} else None
            )
    assert len(schemas) == 17
    _removed(schemas)


def assert_transfer(result):
    assert result["cycle"] == [["Wallet", "Portal"], ["Portal", "Wallet"]]
    assert result["sqlstate"] == "40P01"
    victim = result["victim"]
    assert victim in {"Wallet", "Portal"} and result["retry"] == victim
    assert result["held"] == {"Wallet": 4000, "Portal": 5000}
    assert (
        result["opening"]
        == result["during"]
        == {"balances": {"Wallet": 10000, "Portal": 10000}, "legs": []}
    )
    before = result["survivor"]
    assert before["balances"] == (
        {"Wallet": 15000, "Portal": 5000}
        if victim == "Wallet"
        else {"Wallet": 4000, "Portal": 16000}
    )
    assert len(before["legs"]) == 2
    assert all(row[0] != victim and row[2] == 1 for row in before["legs"])
    after = result["final"]
    assert after["balances"] == {"Wallet": 9000, "Portal": 11000}
    assert after["legs"][:2] == before["legs"]
    assert all(row[0] == victim and row[2] == 2 for row in after["legs"][2:])
    assert len(after["legs"]) == 4
    assert {
        (sender, account, delta) for sender, account, _, delta in after["legs"]
    } == {
        ("Wallet", "Wallet", -6000),
        ("Wallet", "Portal", 6000),
        ("Portal", "Portal", -5000),
        ("Portal", "Wallet", 5000),
    }
    for snapshot in [before, after]:
        for account, balance in snapshot["balances"].items():
            assert (
                10000 + sum(row[3] for row in snapshot["legs"] if row[1] == account)
                == balance
            )
        assert sum(snapshot["balances"].values()) == 20000


def test_rollback_while_blocked_unwinds_the_credit_and_releases_the_second_writer(
    client,
):
    for first, other, amount in [
        ("Wallet", "Portal", 5000),
        ("Portal", "Wallet", 6000),
    ]:
        response = client.post(
            ENDPOINT,
            json={**WAIT, "schedule": "rollback", "first": first, "policy": "guarded"},
        )
        assert response.status_code == 200
        assert "no-store" in response.headers["cache-control"]
        result = response.json()
        assert result["blockedBy"] == first and result["opening"] == [10000, 10000]
        assert (
            result["during"]
            == result["released"]
            == {"remaining": 10000, "journal": []}
        )
        assert result["final"] == {
            "remaining": 10000 - amount,
            "journal": [[2, other, amount, 10000, amount, 10000 - amount]],
        }


def test_independent_deadlocks_do_not_cross_sessions_or_schemas(monkeypatch):
    schemas = _schemas(monkeypatch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(race14.run, race14.Transfer(**TRANSFER)) for _ in range(2)]
        for job in jobs:
            assert_transfer(job.result(timeout=15))
    assert len(schemas) == 2
    _removed(schemas)


def test_deadlock_retry_failure_aborts_both_legs_and_removes_private_schema(
    client, monkeypatch
):
    original = race14._leg
    schemas = _schemas(monkeypatch)
    seen = []

    def fail(db, sender, account, attempt):
        if attempt == 2:
            seen.append(account)
            if account != sender:
                raise psycopg.OperationalError("private connection details")
        return original(db, sender, account, attempt)

    monkeypatch.setattr(race14, "_leg", fail)
    result = client.post(ENDPOINT, json=TRANSFER)
    assert result.status_code == 503
    assert result.json() == {
        "detail": "PostgreSQL could not verify the selected schedule."
    }
    assert set(seen) == {"Wallet", "Portal"}
    _removed(schemas)


def test_missing_wait_cannot_be_reported_as_a_successful_rollback(monkeypatch, client):
    schemas = _schemas(monkeypatch)

    def missed(*args):
        raise RuntimeError("private wait error")

    monkeypatch.setattr(refunds, "_wait_for_block", missed)
    result = client.post(ENDPOINT, json={**WAIT, "schedule": "rollback"})
    assert result.status_code == 503
    assert "private" not in result.text
    _removed(schemas)


def test_guarded_update_cannot_silently_post_against_a_stale_read(client, monkeypatch):
    original = refunds._update

    def broken(db, policy, amount, opening):
        return original(db, "candidate", amount, opening)

    monkeypatch.setattr(refunds, "_update", broken)
    result = client.post(ENDPOINT, json={**WAIT, "policy": "guarded"})
    assert result.status_code == 503


def test_missing_legs_altered_balances_or_another_sqlstate_invalidate_the_whole_record():
    saved = json.loads(race14.SOURCE.read_text())[-1]
    plan = race14.Transfer(**TRANSFER)
    for path, value in [
        (("sqlstate",), "55P03"),
        (("victim",), "unknown"),
        (("retry",), race14.OTHER[saved["victim"]]),
        (("cycle",), [["Wallet", "Portal"]]),
        (("final", "legs", 2, 2), 1),
        (("final", "legs", 0, 3), 0),
        (("survivor", "legs"), []),
        (("survivor", "balances", "Portal"), 0),
        (("final", "balances", "Wallet"), 9000.0),
        (("during", "legs"), [None]),
        (("unexpected",), True),
    ]:
        changed = deepcopy(saved)
        pointer = changed
        for key in path[:-1]:
            pointer = pointer[key]
        pointer[path[-1]] = value
        with pytest.raises(ValueError):
            race14.verify(plan, changed)


def test_replay_accepts_only_the_bounded_request_and_respects_capacity(
    client, monkeypatch
):
    monkeypatch.setattr(race14, "run", lambda *_: pytest.fail("unexpected execution"))
    for payload in [
        None,
        [],
        {},
        {"schedule": "rollback"},
        {**WAIT, "first": "customer"},
        {**WAIT, "policy": "unguarded"},
        {**WAIT, "sql": "x"},
        {**WAIT, "amount": 3},
        {**WAIT, "schedule": "deadlock"},
        {**TRANSFER, "victim": "Wallet"},
        {**TRANSFER, "attempts": 4},
        {"schedule": "transfer"},
    ]:
        assert client.post(ENDPOINT, json=payload).status_code == 422
    assert client.get(ENDPOINT).status_code == 405
    with capacity, capacity:
        assert client.post(ENDPOINT, json=TRANSFER).status_code == 429


def test_replay_requires_reviewer_for_project_and_rejects_network_override(
    monkeypatch, client, tmp_path
):
    roles = tmp_path / "access.json"
    roles.write_text(
        json.dumps(
            {
                name: {
                    "role": role,
                    "projects": [project],
                    "digest": hashlib.sha256(b"sample").hexdigest(),
                }
                for name, role, project in [
                    ("observer", "reader", "northstar"),
                    ("other", "reviewer", "elsewhere"),
                    ("reviewer", "reviewer", "northstar"),
                ]
            }
        )
    )
    monkeypatch.setenv("RI_ACCESS_FILE", str(roles))
    assert client.post(ENDPOINT, json=WAIT).status_code == 401
    for name in ["observer", "other"]:
        assert (
            client.post(ENDPOINT, json=WAIT, auth=(name, "sample")).status_code == 403
        )
    assert (
        client.post(ENDPOINT, json=WAIT, auth=("reviewer", "sample")).status_code == 200
    )
    monkeypatch.setenv(
        "RI_DATABASE_URL", "host=example.invalid user=reviewer dbname=reviewer"
    )
    monkeypatch.setattr(
        refunds, "connect", lambda: pytest.fail("unexpected connection")
    )
    assert (
        client.post(ENDPOINT, json=TRANSFER, auth=("reviewer", "sample")).status_code
        == 503
    )
