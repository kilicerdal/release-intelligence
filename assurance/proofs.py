"""Versioned, framework-neutral evidence for the fixed $1,000 sandbox."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from observations import SETTLE

FIELDS = ("balance", "debits", "state")
OPENING = 100000


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Step(Strict):
    payment: int = Field(gt=0)
    timeout: bool
    status: int = Field(ge=100, le=599)


class Proof(Strict):
    name: str = Field(min_length=1, max_length=180)
    source: str = Field(min_length=1, max_length=160)
    scenario: Literal["normal", "replay", "funds", "timeout", "exact", "high", "repeat"]
    amount: int = Field(gt=0, le=10000000)
    payment: int = Field(gt=0)
    calls: list[Step] = Field(max_length=8)
    balance: int
    debits: int = Field(ge=0)
    state: Literal["pending", "unconfirmed", "settled"]
    checked: list[Literal["balance", "debits", "state"]] = Field(max_length=3)
    origin: Literal["captured", "declared"] = "captured"

    def requirement(self):
        return {
            "normal": "SET-101",
            "funds": "SET-102",
            "replay": "SET-103",
            "exact": "SET-105",
        }.get(self.scenario, "SET-104")

    def expected(self):
        timeout = (True, 504)
        success = (False, 200)
        return {
            "normal": ([success], self.amount < OPENING),
            "exact": ([success], self.amount == OPENING),
            "replay": ([success, success], self.amount <= OPENING),
            "funds": ([(True, 409), (False, 409)], self.amount > OPENING),
            "timeout": ([timeout, success], self.amount <= OPENING // 2),
            "high": ([timeout, success], OPENING // 2 < self.amount <= OPENING),
            "repeat": ([timeout, timeout, success], self.amount <= OPENING),
        }[self.scenario]

    def result(self, group="API", duration=0.0, artifact="assertions.json"):
        steps, in_range = self.expected()
        if not in_range or len(self.checked) != len(set(self.checked)):
            raise ValueError("Wrong boundary or duplicate check")
        rejected = self.scenario == "funds"
        expected = {
            "balance": OPENING if rejected else OPENING - self.amount,
            "debits": 0 if rejected else 1,
            "state": "pending" if rejected else "settled",
        }
        assertions = [
            {
                "field": field,
                "operator": "==",
                "actual": getattr(self, field),
                "expected": expected[field],
                "passed": getattr(self, field) == expected[field],
            }
            for field in self.checked
        ]
        calls = [
            {
                "route": SETTLE,
                "target": c.payment,
                "status": c.status,
                "timeout": c.timeout,
                "lines": [],
            }
            for c in self.calls
        ]
        identity = all(c.payment == self.payment for c in self.calls)
        sequence = [(c.timeout, c.status) for c in self.calls] == steps
        missing = [f for f in FIELDS if f not in self.checked]
        if not identity:
            missing.append("same payment")
        if self.origin != "captured":
            missing.append("captured evidence")
        failed = not sequence or any(not a["passed"] for a in assertions)
        raw = {
            "proof": self.model_dump(),
            "assertions": assertions,
            "expectedCalls": steps,
            "missing": missing,
        }
        return {
            "name": self.name,
            "duration": duration,
            "group": group,
            "calls": calls,
            "raw": json.dumps(raw, indent=2),
            "status": "failure" if failed else "passed",
            "artifacts": [artifact],
            "requirement": self.requirement(),
            "supported": not (failed or missing),
            "sequence": sequence,
            **raw,
        }


def supports(key, test):
    # Rebuild the evidence from typed observations. Never trust a submitted flag.
    if not test.get("proof"):
        return False
    proof = Proof.model_validate(test["proof"])
    result = proof.result()
    return (
        result["supported"]
        and result["requirement"] == key
        and proof.name == test["name"]
        and result["calls"] == test.get("calls")
        and result["assertions"] == test.get("assertions")
    )
