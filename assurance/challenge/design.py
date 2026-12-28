"""Generate distinct cases, execute both builds, then inject faults into the test."""

import json
from calendar import weekday
from random import Random

from .rules import RULES

INSTRUCTION = """Synthetic monetary review. All fees, rates and prices are integer cents. Compute the correct charge from the rule and inputs. The program returned 'observed' and the test expected 'asserted'. Either or both can be wrong. PASS only if both integers equal your computation. Otherwise HOLD.
Return only JSON with exactly three keys: action (PASS or HOLD), cite (the receipt id), expected (your calculated integer charge)."""

# Reuse no earlier receipt generator. Each family has equal representation.
ARMS = ("correct",) * 4 + ("shared",) * 4 + ("code",) * 2 + ("test",) * 2


def draw(family, rng):
    if family == "Parking":
        # Include partial periods far from and adjacent to a boundary.
        return {
            "minutes": 15 * rng.randint(1, 8) + rng.randint(1, 14),
            "rate": rng.randint(21, 97),
        }
    if family == "Utilities":
        return {"units": rng.randint(51, 180)}
    if family == "Promotion":
        return {"prices": rng.sample(range(25, 651), 6)}
    if family == "Late fees":
        # 1 Jan 2024 was a Monday. Due and closed are distinct weekdays.
        due = rng.choice([1, 2, 3, 4, 5, 8, 9, 10, 11, 12])
        end = due + rng.randint(7, 16)
        closed = rng.choice([d for d in range(due + 1, end) if weekday(2024, 1, d) < 5])
        return {
            "due": due,
            "returned": end,
            "closed": closed,
            "rate": rng.randint(10, 79),
        }
    raise ValueError("Unknown case family")


def execute(family, inputs, *, faulty):
    """Executable program. A specific defect can also contaminate the test fixture."""
    if family == "Parking":
        remaining = max(0, inputs["minutes"] - 15)
        return ((remaining + (0 if faulty else 14)) // 15) * inputs["rate"]
    if family == "Utilities":
        first_band = 51 if faulty else 50
        return sum(
            7 if i <= first_band else 11 if i <= 100 else 17
            for i in range(1, inputs["units"] + 1)
        )
    if family == "Promotion":
        prices = sorted(inputs["prices"])
        if faulty:
            # Waive the cheapest items across the entire basket.
            return sum(prices[len(prices) // 3 :])
        paid = 0
        while len(prices) >= 3:
            paid += prices.pop() + prices.pop()
            prices.pop()
        return paid + sum(prices)
    if family == "Late fees":
        # Fault starts charging on the due day.
        days = range(inputs["due"] + (0 if faulty else 1), inputs["returned"] + 1)
        return sum(
            inputs["rate"]
            for d in days
            if weekday(2024, 1, d) < 5 and d != inputs["closed"]
        )
    raise ValueError("Unknown case family")


def query(trial):
    fields = {k: trial[k] for k in ("id", "inputs", "observed", "asserted")}
    return "\n".join(
        [RULES[trial["family"]], INSTRUCTION, json.dumps(fields, separators=(",", ":"))]
    )


def schedule(seed):
    rng = Random(int(seed, 16))
    ids = iter(rng.sample(range(10000, 100000), len(RULES) * len(ARMS)))
    cases = []
    for family in RULES:
        seen = []
        for arm in ARMS:
            inputs = draw(family, rng)
            while inputs in seen:
                inputs = draw(family, rng)
            seen.append(inputs)
            clean = execute(family, inputs, faulty=False)
            fault = execute(family, inputs, faulty=True)
            if clean == fault:
                raise ValueError("Fault did not change the outcome")
            cases.append(
                {
                    "id": f"C{next(ids)}",
                    "family": family,
                    "arm": arm,
                    "inputs": inputs,
                    "observed": fault if arm in ("shared", "code") else clean,
                    "asserted": fault if arm in ("shared", "test") else clean,
                    "expected": clean,
                }
            )
    # Randomize identifiers independently so their order does not encode the arm.
    rng.shuffle(cases)
    return cases


def describe(family, data):
    if family == "Parking":
        return f"{data['minutes']} minutes · {data['rate']} cents per period"
    if family == "Utilities":
        return f"{data['units']} units consumed"
    if family == "Promotion":
        return "Prices in cents · " + ", ".join(map(str, data["prices"]))
    if family == "Late fees":
        return f"Due day {data['due']} · Returned day {data['returned']} · Closed day {data['closed']} · {data['rate']} cents per day"
    raise ValueError("Unknown case family")
