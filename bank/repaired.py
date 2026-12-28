"""Reconcile an existing debit before authorizing any new movement of funds."""

from fastapi import HTTPException


def settle(account, transfer, timeout=False):
    # The caller holds the account lock through both lookup and debit.
    if transfer["state"] == "settled":
        return transfer
    key = transfer["id"]
    if key not in account["debits"]:
        if transfer["amount"] > account["balance"]:
            raise HTTPException(409, "Insufficient funds")
        account["balance"] -= transfer["amount"]
        account["debits"].append(key)
    transfer["attempts"] += 1
    if timeout:
        transfer["state"] = "unconfirmed"
        raise HTTPException(504, "Confirmation timed out")
    transfer["state"] = "settled"
    return transfer
