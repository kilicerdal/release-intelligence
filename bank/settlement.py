"""Fictional provider. A timeout can happen after the debit commits."""

from fastapi import HTTPException


def settle(account, transfer, timeout=False):
    if transfer["state"] == "settled":
        return transfer
    if transfer["amount"] > account["balance"]:
        raise HTTPException(409, "Insufficient funds")

    transfer["attempts"] += 1
    key = f"{transfer['id']}:{transfer['attempts']}"
    if key not in account["debits"]:
        account["balance"] -= transfer["amount"]
        account["debits"].append(key)

    if timeout:
        transfer["state"] = "unconfirmed"
        raise HTTPException(504, "Confirmation timed out")
    transfer["state"] = "settled"
    return transfer
