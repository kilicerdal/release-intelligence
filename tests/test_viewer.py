"""A verified identity takes precedence over any name in a practice form."""

from fastapi.testclient import TestClient

from access import Identity
from assurance.lab import api
from assurance.lab.scenarios import proof, scenario
from server import app


def test_practice_account_and_permissions(monkeypatch):
    with TestClient(app) as client:
        sample = scenario("repeat")
        payload = {
            "case": 8,
            "rationale": "A retry reduced the balance twice.",
            "scenario": sample.model_dump(),
            "artifact": proof(8, sample)["artifact"],
            "decision": "Hold candidate",
        }
        monkeypatch.setattr(
            api, "authenticate", lambda _: Identity("analyst", ("northstar",), True)
        )
        who = client.get("/lab/viewer")
        assert who.json() == {"name": "analyst", "review": True}
        assert "no-store" in who.headers["Cache-Control"]
        assert client.post("/lab/receipt", json=payload).json()["reviewer"] == "analyst"
        assert (
            client.post("/lab/receipt", json={**payload, "reviewer": "wrong"}).json()[
                "reviewer"
            ]
            == "analyst"
        )
        monkeypatch.setattr(
            api, "authenticate", lambda _: Identity("reader", ("northstar",), False)
        )
        assert not client.get("/lab/viewer").json()["review"]
        assert client.post("/lab/receipt", json=payload).status_code == 403
        monkeypatch.setattr(
            api, "authenticate", lambda _: Identity("other", ("parcel",), False)
        )
        assert client.get("/lab/viewer").status_code == 403
