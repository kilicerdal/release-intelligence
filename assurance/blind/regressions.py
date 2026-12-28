"""Requalify all model-generated bank tests using a separate contract and replay."""

import json
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from assurance.advice import results
from bank import previous, repaired, settlement


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    amount: int = Field(ge=1, le=99999)
    expect: dict[Literal["retry", "closing", "count"], int] = Field(min_length=1)


def no_duplicates(items):
    obj = dict(items)
    if len(items) != len(obj):
        raise ValueError("duplicate property")
    return obj


def independent(raw, target):
    """Compare target behavior, status, actual journal and final state on fresh accounts."""
    if target not in ("duplicate", "rejection"):
        raise ValueError("Unknown regression target")
    if type(raw) is not str or not 0 < len(raw) <= 2048:
        return "invalid"
    try:
        spec = Spec.model_validate(json.loads(raw, object_pairs_hook=no_duplicates))
    except (ValidationError, ValueError, RecursionError):
        return "invalid"

    amount = spec.amount
    truth = {"retry": 200, "count": 1, "closing": 100000 - amount}
    if not spec.expect.items() <= truth.items():
        return "wrong expectation"

    def replay(provider):
        account = {"balance": 100000, "debits": []}
        order = {"id": "audit", "amount": amount, "state": "new", "attempts": 0}
        try:
            provider.settle(account, order, True)
        except HTTPException as err:
            if err.status_code != 504:
                raise ValueError("First request failed before timeout") from err
        else:
            raise ValueError("Initial timeout was not raised")
        journal = ["audit:1"] if provider is settlement else ["audit"]
        if (
            account != {"balance": truth["closing"], "debits": journal}
            or order["state"] != "unconfirmed"
        ):
            raise ValueError("Initial commitment disagrees with contract")
        code = 200
        try:
            provider.settle(account, order, False)
        except HTTPException as err:
            code = err.status_code
        if account["balance"] != 100000 - amount * len(account["debits"]):
            raise ValueError("Journal and balance disagree")
        return code, account["debits"], order["state"]

    if replay(repaired) != (200, ["audit"], "settled"):
        raise ValueError("Repair violates the independent bank contract")
    if target == "duplicate":
        affordable = 2 * amount <= 100000
        expected_fault = (
            (200, ["audit:1", "audit:2"], "settled")
            if affordable
            else (409, ["audit:1"], "unconfirmed")
        )
        if replay(settlement) != expected_fault:
            raise ValueError("Duplicate fault no longer matches the registered target")
        hits = affordable and bool(set(spec.expect) & {"count", "closing"})
    else:
        rejected = 2 * amount > 100000
        expected_fault = (
            (409, ["audit"], "unconfirmed") if rejected else (200, ["audit"], "settled")
        )
        if replay(previous) != expected_fault:
            raise ValueError("Rejection fault no longer matches the registered target")
        hits = rejected and "retry" in spec.expect
    return "detected" if hits else "missed target"


def audit():
    records = []
    panels = results.verify()["panels"]
    for panel in panels:
        for target, item in zip(
            ("duplicate", "rejection"), panel["regressions"], strict=True
        ):
            finding = independent(item["raw"], target)
            if item["id"] != target or (finding == "detected") != item["exact"]:
                raise ValueError(
                    "Independent regression verdict differs from the original"
                )
            records.append(
                {"model": panel["model"], "target": target, "result": finding}
            )
    return records
