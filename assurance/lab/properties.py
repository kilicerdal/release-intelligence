"""Find and shrink witnesses on real payment functions, then replay them over HTTP."""

from random import Random

from fastapi import HTTPException
from hypothesis import find, given, seed, settings
from hypothesis import strategies as st
from hypothesis.errors import NoSuchExample

from assurance.lab.scenarios import (
    Scenario,
    compare,
    corrected,
    execute,
    original,
    stable,
    variant,
)
from assurance.replay import encoded, strict

SEED = 18406
samples = st.builds(
    Scenario,
    amount=st.one_of(
        st.integers(1, 110000), st.sampled_from([1, 2500, 50000, 50001, 100000, 100001])
    ),
    timeouts=st.lists(st.booleans(), min_size=1, max_size=6),
)


def direct(fn, s):
    wallet = {"balance": s.opening, "debits": []}
    transfer = {"amount": s.amount, "id": "p", "state": "pending", "attempts": 0}
    statuses = []
    for lost in s.timeouts:
        try:
            fn(wallet, transfer, lost)
            statuses.append(200)
        except HTTPException as exc:
            statuses.append(exc.status_code)
    return compare(
        {
            "statuses": statuses,
            "state": transfer["state"],
            "balance": wallet["balance"],
            "debits": len(wallet["debits"]),
            "identity": all(d.partition(":")[0] == "p" for d in wallet["debits"]),
        },
        s,
    )


@seed(SEED)
@settings(max_examples=350, deadline=None, database=None)
@given(samples)
def check_contract(s):
    assert direct(corrected, s)["outcome"] == "Pass"


def audit():
    check_contract()
    rows = []
    for name, fn in [
        ("Attempt-specific key", original),
        ("Late reconciliation", stable),
        ("Exclusive limit", strict),
        ("Phantom debit", variant(8)),
        ("Repeated callback", variant(23)),
        ("Minimum payment", variant(21)),
    ]:
        record = {"mutant": name, "seed": SEED}
        try:
            witness = find(
                samples,
                lambda s, fn=fn: direct(fn, s)["outcome"] == "Failure",
                settings=settings(max_examples=500, deadline=None, database=None),
                random=Random(SEED),
            )
            result = execute(fn, witness)
            control = execute(corrected, witness)
            status = (
                "Killed"
                if result["failed"] and control["outcome"] == "Pass"
                else "Invalid"
            )
            record.update(
                input=witness.model_dump(),
                killed_by=result["failed"],
                status=status,
                actual=result["actual"],
                expected=result["expected"],
            )
        except NoSuchExample:
            record.update(status="Survived")
        rows.append(record)
    return {
        "seed": SEED,
        "budget": 350,
        "results": rows,
        "equivalent": [],
        "survivors": [r["mutant"] for r in rows if r["status"] == "Survived"],
        "invalid": [r["mutant"] for r in rows if r["status"] == "Invalid"],
    }


if __name__ == "__main__":
    print(encoded(audit()).decode())
