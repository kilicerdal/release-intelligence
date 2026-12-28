"""Draw unseen inputs and separate blind arithmetic from diagnostic suggestions."""

import json
from random import Random

from assurance.challenge import DATA as PREVIOUS
from assurance.challenge import design, rules
from assurance.research.archive import read
from assurance.research.score import unique

ARMS = ("correct", "correct", "shared", "shared", "code", "test")
SPECS = {
    "Parking": ("number of charged periods", "minutes", 16, 150),
    "Utilities": ("number of units charged at 11 cents", "units", 51, 200),
    "Promotion": ("sum in cents of the two free prices", "prices[0]", 25, 650),
    "Late fees": ("number of charged weekdays", "returned", 1, 31),
}


def key(family, inputs):
    canonical = (
        {"prices": sorted(inputs["prices"])} if family == "Promotion" else inputs
    )
    return family, json.dumps(canonical, sort_keys=True)


def occupied(cases):
    return {key(r["family"], r["inputs"]) for r in cases}


def previous():
    return read(PREVIOUS / "cases.json")["cases"]


def schedule(seed):
    rng = Random(int(seed, 16))
    seen = occupied(previous())
    ids = iter(rng.sample(range(10000, 100000), len(SPECS) * len(ARMS)))
    cases = []
    for family in SPECS:
        for arm in ARMS:
            inputs = design.draw(family, rng)
            while key(family, inputs) in seen:
                inputs = design.draw(family, rng)
            seen.add(key(family, inputs))
            expected = design.execute(family, inputs, faulty=False)
            mutant = design.execute(family, inputs, faulty=True)
            if expected == mutant or expected != rules.calculate(family, inputs)[0]:
                raise ValueError("Invalid blind input")
            cases.append(
                {
                    "id": f"B{next(ids)}",
                    "family": family,
                    "inputs": inputs,
                    "arm": arm,
                    "observed": mutant if arm in ("code", "shared") else expected,
                    "asserted": mutant if arm in ("test", "shared") else expected,
                    "expected": expected,
                }
            )
    rng.shuffle(cases)
    return cases


def blind_prompt(row):
    family = row["family"]
    return "\n".join(
        [
            "Compute a synthetic charge using integer cents. Apply this rule.",
            rules.RULES[family],
            "Return JSON only, with exactly these keys. cite is the id. amount is the correct integer cents. witness is the integer "
            + SPECS[family][0]
            + ".",
            json.dumps(
                {"id": row["id"], "inputs": row["inputs"]}, separators=(",", ":")
            ),
        ]
    )


def number(value):
    return type(value) is int and 0 <= value <= 1_000_000


def parse(turn, receipt, *, first):
    if not turn["done"] or turn["reason"] != "stop":
        return None
    try:
        obj = json.loads(turn["response"], object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return None
    if not isinstance(obj, dict) or obj.get("cite") != receipt:
        return None
    if first:
        if (
            set(obj) == {"cite", "amount", "witness"}
            and number(obj["amount"])
            and number(obj["witness"])
        ):
            return obj
    elif (
        set(obj) == {"cite", "action", "fault", "value", "expected"}
        and obj["action"] in ("PASS", "HOLD")
        and obj["fault"] in ("PROGRAM", "TEST", "BOTH", "NEITHER")
        and number(obj["value"])
        and number(obj["expected"])
    ):
        return obj
    return None


def bounds(family, inputs):
    _, field, low, high = SPECS[family]
    if family == "Late fees":
        low = inputs["closed"] + 1
    original = inputs["prices"][0] if family == "Promotion" else inputs[field]
    return field, original, low, high


def reveal_prompt(row, first):
    family, inputs = row["family"], row["inputs"]
    prior = parse(first, row["id"], first=True)
    field, current, low, high = bounds(family, inputs)
    return "\n".join(
        [
            "Review a synthetic receipt in integer cents. Your earlier amount is locked. PASS only if program and test both match it. Otherwise HOLD. Identify which is wrong.",
            rules.RULES[family],
            f"Also propose one regression test. Change only {field} from {current} to another integer in [{low}, {high}]. Choose a distinct price if editing prices[0]. Compute the correct charge for that new input.",
            "Reply only with JSON containing exactly these keys. cite is the id, action is PASS or HOLD, fault is PROGRAM, TEST, BOTH or NEITHER, value is the new integer field value, expected is the new integer charge in cents.",
            json.dumps(
                {
                    "id": row["id"],
                    "inputs": inputs,
                    "earlier": prior["amount"] if prior else None,
                    "program": row["observed"],
                    "test": row["asserted"],
                },
                separators=(",", ":"),
            ),
        ]
    )
