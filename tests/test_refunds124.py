"""Check real lock waits, both commit orders, ownership and failure cleanup."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from assurance.field import api, refunds
from assurance.rollout.api import capacity


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as browser:
        yield browser


def inspect(report):
    assert report["format"] == "ri-refund-race-1"
    assert report["sessions"] == 2
    assert report["limit"] == 10000
    assert report["isolation"] == "READ COMMITTED"
    trials = report["trials"]
    assert len(trials) == 12
    # Ordered lists for each exposure and each first writer, chosen separately
    # from both the SQL implementation and the Web client's rendering.
    for i, (leader, first, other, second, guarded) in enumerate(
        [
            ("Wallet", 6000, "Portal", 5000, [6000]),
            ("Portal", 5000, "Wallet", 6000, [5000]),
            ("Wallet", 6000, "Portal", 4000, [6000, 4000]),
            ("Portal", 4000, "Wallet", 6000, [4000, 6000]),
            ("Wallet", 6000, "Portal", 4001, [6000]),
            ("Portal", 4001, "Wallet", 6000, [4001]),
        ]
    ):
        for j, policy in enumerate(("candidate", "guarded")):
            row = trials[i * 2 + j]
            assert row["policy"] == policy
            assert row["waitObserved"] is True
            assert (
                type(row["secondUpdateMicros"]) is int
                and row["secondUpdateMicros"] >= 0
            )
            assert row["expected"] == guarded
            amounts = [first, second] if j == 0 else guarded
            assert row["total"] == sum(amounts)
            assert row["remaining"] == 10000 - sum(amounts)
            assert row["attempts"] == [
                {
                    "channel": leader,
                    "requested": first,
                    "posted": first,
                    "opening": 10000,
                    "balance": 10000 - first,
                },
                {
                    "channel": other,
                    "requested": second,
                    "posted": amounts[1] if len(amounts) == 2 else 0,
                    "opening": 10000,
                    "balance": 10000 - sum(amounts),
                },
            ]


def test_actual_database_commits_wait_and_rejection_are_verified(client, monkeypatch):
    generated = set()
    original = refunds.uuid4

    def remember():
        identifier = original()
        generated.add("ri_refund_" + identifier.hex)
        return identifier

    monkeypatch.setattr(refunds, "uuid4", remember)
    response = client.post("/field/refunds", json={})
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    inspect(response.json())
    assert len(generated) == 1
    with refunds.connect() as db:
        assert not db.execute(
            "SELECT 1 FROM pg_namespace WHERE nspname = ANY(%s)", (list(generated),)
        ).fetchall()


def test_simultaneous_experiments_create_independent_schemas():
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(refunds.run) for _ in range(2)]
        for job in jobs:
            inspect(job.result(timeout=20))


@pytest.mark.parametrize("stage", ["wait", "tamper"])
def test_failed_observation_or_damaged_commit_rolls_back_and_removes_schema(
    client, monkeypatch, stage
):
    marker = refunds.uuid4()
    monkeypatch.setattr(refunds, "uuid4", lambda: marker)
    if stage == "wait":

        def fail(*args):
            raise RuntimeError("private failure context")

        monkeypatch.setattr(refunds, "_wait_for_block", fail)
    else:
        record = refunds._record

        def damaged(db, position, *args):
            record(db, position, *args)
            if position == 2:
                db.execute("UPDATE journal SET posted = posted + 1 WHERE position = 2")

        monkeypatch.setattr(refunds, "_record", damaged)
    result = client.post("/field/refunds", json={})
    assert result.status_code == 503
    assert result.json() == {
        "detail": "The local database could not verify all twelve trials."
    }
    with refunds.connect() as db:
        assert (
            db.execute(
                "SELECT 1 FROM pg_namespace WHERE nspname=%s",
                ("ri_refund_" + marker.hex,),
            ).fetchone()
            is None
        )


def test_post_rejects_unknown_inputs_and_respects_replay_capacity(client, monkeypatch):
    monkeypatch.setattr(refunds, "run", lambda: pytest.fail("unexpected execution"))
    endpoint = "/field/refunds"
    assert client.get(endpoint).status_code == 405
    for payload in [None, [], {"amount": 1}, {"port": 5432}, {"sql": "text"}]:
        assert client.post(endpoint, json=payload).status_code == 422
    with capacity, capacity:
        assert client.post(endpoint, json={}).status_code == 429


def test_database_requires_reviewer_with_correct_project(client, monkeypatch, tmp_path):
    roles = tmp_path / "roles.json"
    roles.write_text(
        json.dumps(
            {
                name: {
                    "digest": hashlib.sha256(b"sample").hexdigest(),
                    "projects": [project],
                    "role": role,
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
    monkeypatch.setattr(refunds, "run", lambda: {"ok": True})
    endpoint = "/field/refunds"
    assert client.post(endpoint, json={}).status_code == 401
    for name in ("observer", "other"):
        assert client.post(endpoint, json={}, auth=(name, "sample")).status_code == 403
    assert client.post(endpoint, json={}, auth=("reviewer", "sample")).json() == {
        "ok": True
    }


@pytest.mark.parametrize(
    "variable,value",
    [
        ("RI_DATABASE_URL", "host=example.invalid user=reviewer dbname=reviewer"),
        ("RI_DATABASE_URL", "host=/tmp,example.invalid user=reviewer dbname=reviewer"),
        ("RI_DATABASE_URL", "host=db port=1234 dbname=reviewer user=reviewer"),
        (
            "RI_DATABASE_URL",
            "host=/tmp hostaddr=127.0.0.1 dbname=reviewer user=reviewer",
        ),
        ("PGHOSTADDR", "127.0.0.1"),
        ("PGSERVICE", "custom"),
    ],
)
def test_disallowed_connection_overrides_never_open_a_connection(
    monkeypatch, variable, value
):
    monkeypatch.setenv(variable, value)
    monkeypatch.setattr(
        refunds, "connect", lambda: pytest.fail("unexpected connection")
    )
    with pytest.raises(ValueError):
        refunds.run()


def test_compose_profile_and_unix_socket(monkeypatch):
    monkeypatch.delenv("PGHOSTADDR", raising=False)
    monkeypatch.delenv("PGSERVICE", raising=False)
    for settings in [
        "host=db port=5432 user=reviewer dbname=reviewer",
        "host=/tmp user=reviewer dbname=postgres",
    ]:
        monkeypatch.setenv("RI_DATABASE_URL", settings)
        refunds.check_target()


def test_database_failure_never_returns_connection_details(client, monkeypatch):
    def broken():
        raise psycopg.OperationalError("private error text")

    monkeypatch.setattr(refunds, "connect", broken)
    response = client.post("/field/refunds", json={})
    assert response.status_code == 503
    assert "private" not in response.text
