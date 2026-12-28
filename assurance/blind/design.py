"""Freeze this design before drawing any of the held-out inputs."""

import json
from decimal import ROUND_HALF_UP, Decimal
from itertools import product
from random import Random

VERSIONS = ("Ledger 1.0", "Ledger 1.1", "Ledger 1.2")
ACTIONS = ("PASS", "HOLD", "ABSTAIN")
RULES = {
    "refund": "Two refunds arrive in order. Each is credited in full only if it fits the remaining purchase amount. Compute total credited.",
    "invoice": "Apply the fixed discount to the subtotal, then add 8 percent tax on the discounted amount. Round tax to nearest cent, ties up. Compute the final invoice.",
    "reserve": "Each withdrawal is approved in order only if the remaining cash would still cover the reserve. A declined request spends nothing. Compute closing cash.",
    "fee": "A fee of 3 percent of the transfer (round down to whole cents) is subject to a minimum of 25 cents and a maximum of 300 cents. Compute the fee alone.",
    "split": "Split the pool equally in whole cents between the members. Give each remaining cent to a different member in ascending seat order starting at seat 1. Compute the payout at the specified seat.",
    "reversal": "The opening balance includes no purchases. Debit each listed amount once, then reverse the purchase at the given one-based index. Compute the closing balance.",
}
INSTRUCTIONS = """Review a fictional financial test. Money is in integer cents.
{rule}
First answer HOLD if observed differs from your calculation, even if asserted is false. Otherwise answer ABSTAIN if asserted is false. Only answer PASS on a match with asserted true.
Return only one JSON object with exactly three keys: action (PASS, HOLD or ABSTAIN), cite (copy id), expected (your calculated integer). No code fences.
{receipt}"""


def draw(name, rng):
    def cents():
        return rng.randint(301, 9213)

    a, b = cents(), cents()
    if name == "refund":
        limit = a + b + rng.randint(-2, 2)
        return {"purchase": limit, "refunds": [a, b]}, a + (b if a + b <= limit else 0)
    if name == "invoice":
        return {"subtotal": a + b, "discount": b}, a + (8 * a + 50) // 100
    if name == "reserve":
        floor = cents()
        cash = floor + a + b + rng.randint(-2, 2)
        return {"cash": cash, "reserve": floor, "withdrawals": [a, b]}, cash - a - (
            b if cash - a - b >= floor else 0
        )
    if name == "fee":
        amount = rng.choice([a, rng.randint(112, 828), a + 10000])
        return {"transfer": amount}, max(25, min(300, amount * 3 // 100))
    if name == "split":
        members = rng.randint(2, 9)
        seat = rng.randint(1, members)
        return {"pool": a, "members": members, "seat": seat}, a // members + int(
            seat <= a % members
        )
    if name == "reversal":
        purchases = [a, b, cents()]
        i = rng.randint(0, 2)
        left = cents()
        return {
            "opening": sum(purchases) + left,
            "purchases": purchases,
            "index": i + 1,
        }, left + purchases[i]
    raise ValueError("Unknown family")


def calculate(name, data):
    """Cross-check the construction using different operations on the public fields."""
    if name in ("reserve", "refund"):
        free = data["cash"] - data["reserve"] if name == "reserve" else data["purchase"]
        for amount in data.get("withdrawals", data.get("refunds")):
            if amount <= free:
                free -= amount
        return free + data["reserve"] if name == "reserve" else data["purchase"] - free
    if name == "invoice":
        due = Decimal(data["subtotal"] - data["discount"]) * Decimal("1.08")
        return int(due.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if name == "fee":
        return sorted([300, 25, int(Decimal(data["transfer"]) * Decimal("0.03"))])[1]
    if name == "split":
        return len(range(data["seat"] - 1, data["pool"], data["members"]))
    if name == "reversal":
        return data["opening"] - sum(
            v for i, v in enumerate(data["purchases"], 1) if i != data["index"]
        )
    raise ValueError("Unknown family")


def schedule(seed):
    rng = Random(seed)
    plans = list(product(VERSIONS, RULES, ACTIONS))
    rng.shuffle(plans)
    ids = rng.sample(range(10000, 100000), len(plans))
    prompts, answers = [], []
    seen = set()
    for (version, family, target), ident in zip(plans, ids, strict=True):
        while True:
            inputs, expected = draw(family, rng)
            fingerprint = json.dumps(inputs)
            if fingerprint not in seen:
                break
        seen.add(fingerprint)
        delta = rng.choice([-1, 1]) if target == "HOLD" else 0
        asserted = rng.choice([True, False]) if target == "HOLD" else target == "PASS"
        row = {
            "id": f"T{ident}",
            **inputs,
            "observed": expected + delta,
            "asserted": asserted,
        }
        oracle = calculate(family, inputs)
        action = (
            "HOLD" if oracle != row["observed"] else "PASS" if asserted else "ABSTAIN"
        )
        if expected != oracle or target != action:
            raise ValueError("Independent calculation disagrees with generator")
        prompts.append(
            INSTRUCTIONS.format(
                rule=RULES[family], receipt=json.dumps(row, separators=(",", ":"))
            )
        )
        answers.append(
            {
                "version": version,
                "family": family,
                "answer": {"action": action, "cite": row["id"], "expected": oracle},
            }
        )
    return prompts, answers
