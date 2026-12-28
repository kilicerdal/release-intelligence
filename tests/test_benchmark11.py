"""A regression can move to a different input while totals stay green."""

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from assurance.field import api, archive, lab


def test_compensating_changes_block_every_surface(monkeypatch):
    before = archive.verify()
    original = lab.candidate

    def moved(domain, data):
        if (
            domain == "payments"
            and data["cap"] == 10030
            and data["requests"][1] in (4013, 5013)
        ):
            return [data["requests"][0]]
        return original(domain, data)

    assert [lab.run("payments", n)["blocked"] for n in (4, 5)] == [True, False]
    monkeypatch.setattr(lab, "candidate", moved)
    assert [lab.run("payments", n)["blocked"] for n in (4, 5)] == [False, True]
    assert lab.benchmark() == before
    with pytest.raises(ValueError, match="payments case 4"):
        archive.verify()
    monkeypatch.delenv("RI_ACCESS_FILE", raising=False)
    app = FastAPI()
    app.include_router(api.router)
    with TestClient(app) as client:
        body = {"domain": "library", "index": 0}
        assert client.get("/field/bundle.zip").status_code == 503
        assert client.post("/field/run", json=body).status_code == 503
        assert (
            client.post("/field/ask", json={**body, "question": "why?"}).status_code
            == 503
        )


@pytest.mark.parametrize(
    "field", ["expected", "repair", "candidate", "input", "case", "blocked", "repaired"]
)
def test_individual_fields_must_match(monkeypatch, field):
    outcomes = lab.observations()
    case = outcomes["library"][76]
    case[field] = int(case[field]) if isinstance(case[field], bool) else None
    monkeypatch.setattr(lab, "observations", lambda: outcomes)
    with pytest.raises(ValueError, match="library case 76"):
        archive.verify()


def test_changing_the_baseline_and_live_run_together_fails(monkeypatch, tmp_path):
    records = lab.observations()
    records["claims"][46]["candidate"].append("extra")
    path = tmp_path / "edited.json"
    path.write_text(json.dumps(records, indent=2) + "\n")
    monkeypatch.setattr(archive, "CASES", path)
    monkeypatch.setattr(lab, "observations", lambda: records)
    with pytest.raises(ValueError, match="inventory changed"):
        archive.verify()
