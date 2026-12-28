import asyncio
import json
import os
from pathlib import Path

import httpx
import pytest

from bank.api import api
from observations import observation

_targets = {}
_calls = []


@pytest.fixture(autouse=True)
def record_calls(request):
    _targets.clear()
    _calls.clear()
    yield
    if path := os.environ.get("RI_CAPTURE"):
        (Path(path) / (request.node.name + ".json")).write_text(json.dumps(_calls))


def request(method, url, **kwargs):
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api), base_url="http://test"
        ) as client:
            return await client.request(method, url, **kwargs)

    kwargs["headers"] = {"x-ri-observe": "1"}
    result = asyncio.run(send())
    _calls.append(
        observation(_targets, method, result.url, result.status_code, result.headers)
    )
    return result


@pytest.fixture
def wallet():
    return "/accounts/" + request("POST", "/accounts").json()["id"]


def payment(wallet, cents=2500):
    row = request("POST", wallet + "/payments", json={"amount": cents}).json()
    return wallet + "/payments/" + row["id"] + "/settle"


def test_opening_balance(wallet):
    assert request("GET", wallet).json()["balance"] == 100000


def test_pending_payment(wallet):
    payment(wallet)
    data = request("GET", wallet).json()
    assert data["balance"] == 100000
    assert next(iter(data["transfers"].values()))["state"] == "pending"


def test_invalid_amount(wallet):
    assert request("POST", wallet + "/payments", json={"amount": 0}).status_code == 422


def test_confirmed_debit(wallet):
    assert request("POST", payment(wallet)).json()["state"] == "settled"
    assert request("GET", wallet).json()["balance"] == 97500


def test_insufficient_funds(wallet):
    assert request("POST", payment(wallet, 100001)).status_code == 409
    assert request("GET", wallet).json()["balance"] == 100000


def test_completed_replay(wallet):
    url = payment(wallet)
    for _ in range(2):
        assert request("POST", url).json()["state"] == "settled"
    assert request("GET", wallet).json()["balance"] == 97500
