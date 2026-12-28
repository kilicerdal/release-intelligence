"""Check financial literals and the reviewed structure of every workshop template."""

import json
from hashlib import sha256

# Digests cover *only* the static template around the checked literals.
# A change to a route, assertion method or control flow needs a fresh review.
TEMPLATES = {
    "pytest": "e44d80514153f5ff6ea2c795532f7ee17cb485e7d16dff2694c6e1d79cebf5bb",
    "Playwright": "41a7b34e9ac63fa05ad946d3f50b5b37f49e0781802017f976906d3b830ef63e",
    "REST Assured": "03fa4c35d59e7c7555951a8c3b14d5ad7d10d0d29f6203dca8d74515fdc41eaf",
}


def contract(amount, timeouts):
    """Closed form independent of Scenario.expected and observed bank results."""
    if amount > 100000:
        return {
            "statuses": [409] * len(timeouts),
            "balance": 100000,
            "debits": 0,
            "state": "pending",
            "identity": True,
        }
    lost = timeouts.index(False) if False in timeouts else len(timeouts)
    confirmed = len(timeouts) - lost
    return {
        "statuses": [504] * lost + [200] * confirmed,
        "balance": 100000 - amount,
        "debits": 1,
        "state": "settled" if confirmed else "unconfirmed",
        "identity": True,
    }


def literals(case):
    expected = contract(case.amount, case.timeouts)
    if case.opening != 100000 or sorted(case.checks) != sorted(expected):
        raise ValueError("Incomplete workshop scenario")
    values = {
        "opening": 100000,
        "amount": case.amount,
        "timeouts": case.timeouts,
        "checks": case.checks,
    }
    payload = json.dumps(values, separators=(",", ":"))
    timeouts = json.dumps(case.timeouts)
    statuses = json.dumps(expected["statuses"])
    balance, debits, state = expected["balance"], expected["debits"], expected["state"]
    return {
        "pytest": [f"json.loads('{payload}')", f"assert actual == {expected!r}"],
        "Playwright": [
            f"amount: {case.amount} ",
            f"id:payment, amount:{case.amount}}}",
            f"timeout of {timeouts})",
            f"expect(statuses).toEqual({statuses})",
            f"expect(result.balance).toBe({balance})",
            f"Array({debits}).fill(payment)",
            f'.state).toBe("{state}")',
        ],
        "REST Assured": [
            f'Map.of("amount",{case.amount})',
            f'assertEquals({case.amount},r.jsonPath().getInt("amount"))',
            f"timeout : List.of({timeouts[1:-1]})",
            f"List.of({statuses[1:-1]}),statuses",
            f'assertEquals({balance},result.getInt("balance"))',
            f"Collections.nCopies({debits},payment)",
            f'assertEquals("{state}",result.getString',
        ],
    }


def fingerprint(source, fragments):
    for index, literal in enumerate(fragments):
        if source.count(literal) != 1:
            raise ValueError("Missing, duplicate or incorrect regression assertion")
        source = source.replace(literal, f"<slot-{index}>")
    return sha256(source.encode()).hexdigest()


def qualify(case, bundle):
    if set(bundle) != set(TEMPLATES):
        raise ValueError("Missing or unexpected draft language")
    for name, fragments in literals(case).items():
        if fingerprint(bundle[name], fragments) != TEMPLATES[name]:
            raise ValueError(f"Unreviewed regression template for {name}")
    return bundle
