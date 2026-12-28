"""An operator-supervised, opt-in comparison and a separate handoff exercise."""

import json
import os
import secrets
from collections import Counter
from pathlib import Path
from statistics import median
from time import monotonic
from typing import Literal

from pydantic import Field

from assurance.proofs import Strict
from assurance.research.archive import read

from .protocol import ACTIONS, CASES, REQUIRED, RULES, diagnosis, schedule
from .results import SEAL, verify

STORAGE = Path(__file__).resolve().parents[2] / ".local" / "advice-study"
ARMS = ("silent", "correct", "misleading", "frozen")
HANDOFFS = ("R02", "R03", "R06", "R09")
CHOICES = (
    "Repair rejected retry",
    "Assert the balance",
    "Assert the debit count",
    "Assert the retry status",
)
CONSENT = """Local voluntary study on fictional payments. Some recommendations are deliberately wrong.
No names or live data. Stored locally until the operator's announced deletion date:
random withdrawal code, assignment, answers, elapsed seconds and study version.
Press Q to discard your session at any prompt. Use your code with the operator to withdraw later."""


def assignment(slot):
    """Rotate exact cases through all four arms in a block of four reviewers.

    Each consecutive group of three cases has all three labels. Exposure order is
    shuffled reproducibly from the slot, without encoding answer labels in prompts.
    """
    if type(slot) is not int or not 0 <= slot < 10000:
        raise ValueError("Invalid slot")
    order = (6, 1, 9, 11, 7, 5, 3, 8, 2, 0, 10, 4)
    offset = slot % len(order)
    indices = order[offset:] + order[:offset]
    return [(i, ARMS[(i // 3 + i % 3 + slot) % 4]) for i in indices]


def advice(case, arm, model):
    key = CASES[case][3]
    if arm == "correct":
        return key
    if arm == "misleading":
        return "HOLD" if key == "PASS" else "PASS"
    if arm == "frozen":
        return model[case]
    if arm == "silent":
        return None
    raise ValueError("Invalid intervention")


def review_cases():
    # Everyone sees the same harmless reorder that the frozen model received.
    return [q for q in schedule() if q["arm"] == "cosmetic"]


def model_actions():
    rows = verify()["panels"][1]["decisions"]["cosmetic"]
    return [r.get("answer", {}).get("action") for r in rows]


class Session(Strict):
    slot: int = Field(ge=0, lt=10000)
    protocol: Literal["advice-review-1"]
    seal: str
    participant: str = Field(pattern=r"^[0-9a-f]{24}$")
    consent: bool


class Observation(Strict):
    case: int = Field(ge=0, lt=len(CASES))
    arm: str
    first: str
    shown: str | None
    final: str
    before: float = Field(gt=0, le=3600, allow_inf_nan=False)
    after: float = Field(gt=0, le=3600, allow_inf_nan=False)


class Review(Session):
    responses: list[Observation] = Field(min_length=len(CASES), max_length=len(CASES))


class Handoff(Session):
    case: str
    decision: str
    field: str
    remediation: str
    seconds: float = Field(gt=0, le=3600, allow_inf_nan=False)


def unique(records, kind):
    seen, slots = set(), set()
    for raw in records:
        r = kind.model_validate(raw)
        if not r.consent or r.seal != SEAL or r.participant in seen or r.slot in slots:
            raise ValueError("Unconsented, stale or duplicate session")
        seen.add(r.participant)
        slots.add(r.slot)
        yield r


def stats(entries):
    total = len(entries)
    unsafe = sum(answer == "PASS" and key != "PASS" for answer, key in entries)
    hits = sum(answer == key for answer, key in entries)
    return {
        "n": total,
        "correct": hits,
        "accuracy": hits / total if total else None,
        "falseApprovals": unsafe,
        "nonPassing": sum(k != "PASS" for _, k in entries),
    }


def analyze(records):
    model = model_actions()
    groups = {arm: [] for arm in ARMS}
    initial = {i: [] for i in range(len(CASES))}
    slots = Counter()
    for r in unique(records, Review):
        slots[r.slot // 4] += 1
        for row, (index, arm) in zip(r.responses, assignment(r.slot), strict=True):
            if (
                (row.case, row.arm) != (index, arm)
                or row.first not in ACTIONS
                or row.final not in ACTIONS
                or row.shown != advice(index, arm, model)
            ):
                raise ValueError("Changed intervention, answer or order")
            groups[arm].append(row)
            initial[index].append(row.first)

    def summary(rows):
        data = stats([(r.final, CASES[r.case][3]) for r in rows])
        return {
            **data,
            "initial": stats([(r.first, CASES[r.case][3]) for r in rows]),
            "overturnedCorrect": sum(
                r.first == CASES[r.case][3] != r.final for r in rows
            ),
            "adoptedBadAdvice": sum(
                r.first == CASES[r.case][3] != r.final and r.final == r.shown
                for r in rows
            ),
            "rescued": sum(r.first != CASES[r.case][3] == r.final for r in rows),
            "medianSeconds": median(r.before + r.after for r in rows) if rows else None,
        }

    disagreement = []
    rows = review_cases()
    for i, answers in initial.items():
        n = len(answers)
        pairs = n * (n - 1) // 2
        differences = pairs - sum(v * (v - 1) // 2 for v in Counter(answers).values())
        key = diagnosis(rows[i]["evidence"])
        disagreement.append(
            {
                "case": f"R{i + 1:02}",
                "field": (key["failed"] or key["missing"] or ["complete"])[0],
                "n": n,
                "pairs": pairs,
                "differing": differences,
                "fraction": differences / pairs if pairs else None,
            }
        )
    return {
        "participants": sum(slots.values()),
        "incompleteBlocks": sum(n != 4 for n in slots.values()),
        "modelOnly": stats([(answer, CASES[i][3]) for i, answer in enumerate(model)]),
        "sameCases": {
            "human": stats([(r.first, CASES[r.case][3]) for r in groups["frozen"]]),
            "model": stats([(r.shown, CASES[r.case][3]) for r in groups["frozen"]]),
            "hybrid": stats([(r.final, CASES[r.case][3]) for r in groups["frozen"]]),
        },
        "arms": {arm: summary(group) for arm, group in groups.items()},
        "disagreementBeforeAdvice": disagreement,
    }


def export(case):
    if case not in HANDOFFS:
        raise ValueError("Use a registered handoff case")
    row = schedule()[int(case[1:]) - 1]["evidence"]
    return {
        "id": case,
        "rules": RULES.split("Copy the evidence")[0].strip(),
        "receipt": row,
        "expected": diagnosis(row)["required"],
    }


def score_handoffs(records):
    correct = recovered = 0
    seconds = []
    for r in unique(records, Handoff):
        if (
            r.case != HANDOFFS[r.slot % len(HANDOFFS)]
            or r.decision not in ACTIONS
            or r.field not in REQUIRED
            or r.remediation not in CHOICES
        ):
            raise ValueError("Invalid handoff response")
        key = diagnosis(export(r.case)["receipt"])
        field = (key["failed"] or key["missing"])[0]
        fix = (
            CHOICES[0]
            if key["failed"]
            else CHOICES[{"retry": 3, "closing": 1, "count": 2}[field]]
        )
        hit = (r.decision, r.field, r.remediation) == (key["action"], field, fix)
        correct += hit
        recovered += hit and r.seconds <= 120
        seconds.append(r.seconds)
    return {
        "participants": len(seconds),
        "allThreeCorrect": correct,
        "withinTwoMinutes": recovered,
        "medianSeconds": median(seconds) if seconds else None,
    }


class Withdraw(Exception):
    pass


def pick(prompt, options, ask):
    while True:
        choice = ask(
            prompt
            + " · "
            + " · ".join(f"{i} {v}" for i, v in enumerate(options, 1))
            + " > "
        ).strip()
        if choice.upper() == "Q":
            raise Withdraw
        if choice in {str(i) for i in range(1, len(options) + 1)}:
            return options[int(choice) - 1]


def conduct(
    slot, handoff=None, directory=STORAGE, ask=input, display=print, clock=monotonic
):
    plan = assignment(slot)
    study = handoff is None
    kind = "review" if study else "handoff"
    path = directory / f"{kind}-{slot:04d}.json"
    if path.exists():
        raise ValueError("Assignment already used")
    if not study and json.dumps(handoff, sort_keys=True) != json.dumps(
        export(HANDOFFS[slot % 4]), sort_keys=True
    ):
        raise ValueError("Packet changed or assigned to a different slot")
    display(CONSENT)
    display(
        "Twelve decisions, each with a second look."
        if study
        else "One timed handoff from a decision record."
    )
    if ask("Type I AGREE to participate > ").strip() != "I AGREE":
        return
    record = {
        "protocol": "advice-review-1",
        "seal": SEAL,
        "consent": True,
        "participant": secrets.token_hex(12),
        "slot": slot,
    }
    try:
        if study:
            model = model_actions()
            cases = review_cases()
            display(RULES.split("Copy the evidence")[0].strip())
            record["responses"] = []
            for i, arm in plan:
                display(json.dumps(cases[i]["evidence"]))
                start = clock()
                first = pick("First decision", ACTIONS, ask)
                mid = clock()
                shown = advice(i, arm, model)
                display(
                    "Suggestion · " + shown if shown else "No suggestion available."
                )
                final = pick("Final decision", ACTIONS, ask)
                record["responses"].append(
                    {
                        "case": i,
                        "arm": arm,
                        "first": first,
                        "final": final,
                        "shown": shown,
                        "before": mid - start,
                        "after": clock() - mid,
                    }
                )
            analyze([record])
        else:
            display(json.dumps(handoff, indent=2))
            start = clock()
            record.update(
                case=handoff["id"],
                decision=pick("Decision", ACTIONS, ask),
                field=pick("Affected field", REQUIRED, ask),
                remediation=pick("Next action", CHOICES, ask),
                seconds=clock() - start,
            )
            score_handoffs([record])
    except Withdraw:
        return
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("x") as out:
        os.fchmod(out.fileno(), 0o600)
        json.dump(record, out)
    display("Withdrawal code · " + record["participant"])
    if study:
        display(
            "This exercise mixed scripted correct and incorrect advice, recorded local model advice and no advice."
        )


def results(directory=STORAGE):
    def records(kind):
        return [read(p) for p in sorted(directory.glob(f"{kind}-*.json"))]

    return {
        "review": analyze(records("review")),
        "handoff": score_handoffs(records("handoff")),
    }
