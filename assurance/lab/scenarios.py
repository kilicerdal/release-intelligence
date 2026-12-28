"""Execute only typed payment operations. Text is never interpreted as code."""

from typing import Literal

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import Field, model_validator

from artifacts import sha
from assurance.lab.packets import spec
from assurance.proofs import Strict
from assurance.replay import corrected, encoded, original, stable, start
from assurance.study import AMOUNTS, provider
from bank.api import create_bank


class Scenario(Strict):
    opening: int = Field(default=100000, ge=100000, le=100000)
    amount: int = Field(gt=0, le=200000)
    timeouts: list[bool] = Field(min_length=1, max_length=6)
    checks: list[Literal["statuses", "balance", "debits", "state", "identity"]] = Field(
        default_factory=lambda: ["statuses", "balance", "debits", "state", "identity"],
        min_length=1,
        max_length=5,
    )

    @model_validator(mode="after")
    def no_duplicates(self):
        if len(set(self.checks)) != len(self.checks):
            raise ValueError("Duplicate check")
        return self

    def expected(self):
        decline = self.amount > self.opening
        confirmed = False
        statuses = []
        for lost in self.timeouts:
            confirmed = confirmed or not lost
            statuses.append(409 if decline else 200 if confirmed else 504)
        return {
            "statuses": statuses,
            "balance": self.opening if decline else self.opening - self.amount,
            "debits": int(not decline),
            "state": "pending"
            if decline
            else "settled"
            if confirmed
            else "unconfirmed",
            "identity": True,
        }


def scenario(key):
    schedule = {
        "normal": [False],
        "exact": [False],
        "replay": [False, False],
        "repeat": [True, True, False],
    }
    return Scenario(amount=AMOUNTS[key], timeouts=schedule.get(key, [True, False]))


def permit_overdraft(wallet, transfer, timeout=False):
    # The v4.1 fixture admits an overdraft exactly once, then lets ordinary
    # reconciliation handle lost confirmations and repeated submissions.
    if (
        transfer["amount"] > wallet["balance"]
        and transfer["id"] not in wallet["debits"]
    ):
        wallet["balance"] -= transfer["amount"]
        wallet["debits"].append(transfer["id"])
    return corrected(wallet, transfer, timeout)


def variant(i, *, isolated_overdraft=False):
    config = spec(i)[1]
    if isolated_overdraft and config.get("overdraft_limit") == "allow":
        return permit_overdraft
    if config.get("minimum_amount") == "reject_one_cent":

        def minimum(wallet, transfer, timeout=False):
            if transfer["amount"] < 2:
                raise HTTPException(409, "Minimum")
            return corrected(wallet, transfer, timeout)

        return minimum
    return provider(config)


def observe(client, s):
    account, payment = start(client, s.amount)
    statuses = []
    identity = True
    for lost in s.timeouts:
        res = client.post(
            f"{account}/payments/{payment}/settle", params={"timeout": lost}
        )
        statuses.append(res.status_code)
        if res.status_code == 200:
            identity &= (
                res.json().get("id") == payment and res.json().get("amount") == s.amount
            )
    wallet = client.get(account).raise_for_status().json()
    debits = wallet["debits"]
    identity &= (
        all(d.partition(":")[0] == payment for d in debits)
        and payment in wallet["transfers"]
    )
    return {
        "statuses": statuses,
        "balance": wallet["balance"],
        "debits": len(debits),
        "state": wallet["transfers"][payment]["state"],
        "identity": identity,
    }


def compare(actual, s):
    expected = s.expected()
    failed = [k for k in s.checks if actual[k] != expected[k]]
    missing = [k for k in expected if k not in s.checks]
    return {
        "actual": actual,
        "expected": expected,
        "failed": failed,
        "missing": missing,
        "outcome": "Failure" if failed else "Incomplete" if missing else "Pass",
    }


def execute(fn, s):
    with TestClient(create_bank(fn)) as client:
        return compare(observe(client, s), s)


def proof(i, s):
    original_fn = variant(i)
    # Reintroduce the original fault on a fresh account after testing the repair.
    runs = [execute(fn, s) for fn in (original_fn, corrected, variant(i))]
    reproduced = [r["outcome"] for r in runs] == [
        "Failure",
        "Pass",
        "Failure",
    ] and runs[0] == runs[2]
    result = {
        "case": i,
        "input": s.model_dump(),
        "runs": runs,
        "reproduced": reproduced,
    }
    return {**result, "artifact": sha(encoded(result))}


def comparison():
    return [
        {
            "amount": amount,
            "versions": [
                execute(fn, Scenario(amount=amount, timeouts=[True, False]))
                for fn in (original, stable, corrected)
            ],
        }
        for amount in [2500, 50001]
    ]


class Critique(Strict):
    revision: str
    scenario: Scenario
    expected_state: Literal["pending", "unconfirmed", "settled"]
    invariant: Literal["balance", "state", "statuses", "debits", "identity"]


def critique(i, rev, claim):
    if claim.revision != rev:
        raise ValueError("Stale revision")
    s = claim.scenario
    if claim.expected_state != s.expected()["state"] or claim.invariant not in s.checks:
        return {
            "verdict": "Untestable",
            "reason": "Claim does not match the independent contract or omits its assertion.",
        }
    evidence = proof(i, s)
    failed = evidence["runs"][0]["failed"]
    return {
        "verdict": "Confirmed"
        if evidence["reproduced"] and claim.invariant in failed
        else "Untestable"
        if evidence["runs"][0]["missing"]
        else "Contradicted",
        "evidence": evidence,
    }


def investigate(i, rerun=None, evidence=True):
    from assurance.lab.packets import packet

    data = packet(i)["payload"]
    changed = " ".join(data["numbered_change"].values())
    diagnostic = next(
        (
            k
            for hint, k in [
                ("second_timeout", "repeat"),
                ("overdraft", "funds"),
                ("boundary", "exact"),
            ]
            if hint in changed
        ),
        None,
    )
    reads = [
        {"artifact": "Numbered change", "value": data["numbered_change"]},
        {
            "artifact": "Test inventory",
            "value": list(data["available"]) if evidence else None,
        },
    ]
    report = {
        "reads": reads,
        "decision": "Abstain",
        "request": diagnostic,
        "missing": diagnostic not in data["available"],
        "diagnostics": [],
    }
    if not evidence or not diagnostic or data["evidence"] == "incomplete":
        return {**report, "reason": "Required evidence missing"}
    result = execute(variant(i), scenario(diagnostic))
    report["diagnostics"].append(result)
    if rerun is not None and rerun != result:
        return {**report, "reason": "Conflicting rerun"}
    return {
        **report,
        "decision": "Abstain" if report["missing"] else "Review",
        "reason": "Request a new exact-balance regression"
        if report["missing"] and diagnostic == "exact"
        else "Add the missing scenario"
        if report["missing"]
        else "Inspect the captured assertions",
    }
