"""Explicit diagnostic suite. Kept outside the green candidate test inventory."""

from tests.test_bank import payment, record_calls, request, wallet  # noqa: F401


def test_timeout_retry(wallet):  # noqa: F811
    url = payment(wallet)
    assert request("POST", url + "?timeout=true").status_code == 504
    assert request("POST", url).json()["state"] == "settled"
    balance = request("GET", wallet).json()["balance"]
    assert balance == 97500, (
        f"Debit invariant failed: expected 97500 cents, observed {balance} cents"
    )
