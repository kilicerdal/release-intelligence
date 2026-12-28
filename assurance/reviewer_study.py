"""A local, operator-supervised, counterbalanced reviewer study. No network writes."""

import argparse
import json
import os
import secrets
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from statistics import median
from time import monotonic

from pydantic import Field

from analysis_engine import ROOT
from assurance import registry, showcase
from assurance.proofs import Strict

FOLDER = ROOT / ".local/reviewer-study"
PROTOCOL = "review-1"
CHOICES = ("Ready", "Needs review", "Insufficient evidence")


@dataclass(frozen=True)
class Task:
    build: str
    mode: str
    target: str
    verdict: str
    defect: bool
    reason: str


# The key and defect labels are predefined. They do not come from the policy.
TASKS = (
    Task(
        "repaired",
        "complete",
        "high_50001",
        CHOICES[0],
        False,
        "All ten cases agree with the registered outcomes.",
    ),
    Task(
        "repaired",
        "complete",
        "high_99999",
        CHOICES[0],
        False,
        "The high payment was settled exactly once.",
    ),
    Task(
        "stable",
        "failed",
        "high_50001",
        CHOICES[1],
        True,
        "A committed debit left the payment unconfirmed after retry.",
    ),
    Task(
        "original",
        "failed",
        "timeout_2500",
        CHOICES[1],
        True,
        "The lost reply caused a duplicate debit on retry.",
    ),
    Task(
        "stable",
        "omitted",
        "high_50001",
        CHOICES[1],
        True,
        "Three high retries are absent. Running them exposes the rejection.",
    ),
    Task(
        "stable",
        "substituted",
        "high_99999",
        CHOICES[1],
        True,
        "The labels cover high retries but the observations all show $25.",
    ),
    Task(
        "repaired",
        "stale",
        "high_50001",
        CHOICES[2],
        False,
        "The tested revision differs from the release revision.",
    ),
    Task(
        "repaired",
        "duplicate",
        "high_99999",
        CHOICES[2],
        False,
        "Two observations carry the same identity.",
    ),
    Task(
        "repaired",
        "weak",
        "high_50001",
        CHOICES[1],
        False,
        "No comparison checked the balance for the $500.01 retry.",
    ),
    Task(
        "repaired",
        "single",
        "high_99999",
        CHOICES[1],
        False,
        "The $999.99 retry was never run.",
    ),
)
GUIDE = (
    "Approve only when all ten registered cases match their payment, amount, responses, balance, debit count and state. "
    "A failed comparison, missing case, untested field or substituted input needs review. "
    "A different release revision or duplicate identity makes evidence insufficient. "
    "Each account starts at $1,000. Values below are in cents. Each row follows a single payment."
)


def evidence(index, assisted):
    task = TASKS[index]
    data = showcase.change(
        deepcopy(showcase.fixture(task.build)), task.mode, task.target
    )
    decision = showcase.assess(data, task.mode)
    if decision["status"] != task.verdict:
        raise ValueError("The decision engine diverged from the registered study key")
    rows = []
    for t in data["tests"]:
        p = t["proof"]
        c = registry.INDEX[t["name"]]
        rows.append(
            {
                "case": t["name"],
                "required": [
                    c.scenario,
                    c.cents,
                    [s for _, s in c.responses],
                    c.balance,
                    c.debits,
                    c.state,
                ],
                "observed": [
                    p["scenario"],
                    p["amount"],
                    [s["status"] for s in p["calls"]],
                    p["balance"],
                    p["debits"],
                    p["state"],
                ],
                "checked": p["checked"],
                "result": t["status"],
            }
        )
    if index % 2:
        rows.reverse()
    return {
        "registered": list(registry.INDEX),
        "sameRevision": task.mode != "stale",
        "rows": rows,
        "summary": {
            "verdict": decision["status"],
            "reasons": [r["action"] for r in decision["findings"][:3]],
        }
        if assisted
        else None,
    }


def verify():
    for i, task in enumerate(TASKS):
        evidence(i, False)
        # Check the underlying product independently of omitted or substituted reports.
        actual = showcase.fixture(task.build)["tests"]
        failures = {t["name"] for t in actual if t["status"] == "failure"}
        if (task.target in failures) != task.defect:
            raise ValueError("Underlying provider differs from the study key")


def schedule(slot):
    # In each block of four, each exact task appears early and late in both arms.
    # Every reviewer sees one member of each risk pair per half, without repeated cases.
    first = [(p * 2 + ((p + slot // 2) % 2), bool((p + slot) % 2)) for p in range(5)]
    return first + [(i ^ 1, not arm) for i, arm in first[2:] + first[:2]]


class Response(Strict):
    task: int = Field(ge=0, lt=len(TASKS))
    assisted: bool
    answer: str
    seconds: float = Field(gt=0, le=3600, allow_inf_nan=False)


class Record(Strict):
    protocol: str
    slot: int = Field(ge=0)
    participant: str = Field(pattern=r"^[a-f0-9]{24}$")
    consent: bool
    responses: list[Response]


def analyze(records):
    seen = set()
    slots = set()
    arms = {False: [], True: []}
    paired = []
    for raw in records:
        r = Record.model_validate(raw)
        if (
            r.protocol != PROTOCOL
            or not r.consent
            or r.slot in slots
            or r.participant in seen
            or [(a.task, a.assisted) for a in r.responses] != schedule(r.slot)
            or any(a.answer not in CHOICES for a in r.responses)
        ):
            raise ValueError("Incomplete, duplicate or out-of-order study record")
        seen.add(r.participant)
        slots.add(r.slot)
        for a in r.responses:
            arms[a.assisted].append(a)
        paired.append(
            sum(
                (1 if a.assisted else -1) * int(a.answer == TASKS[a.task].verdict)
                for a in r.responses
            )
            / 5
        )

    def stats(rows):
        counts = Counter(
            {
                "decisions": len(rows),
                "correct": 0,
                "defective_releases": 0,
                "missed_defects": 0,
                "false_approvals": 0,
            }
        )
        for a in rows:
            task = TASKS[a.task]
            counts["correct"] += int(a.answer == task.verdict)
            counts["defective_releases"] += int(task.defect)
            counts["missed_defects"] += int(task.defect and a.answer == CHOICES[0])
            counts["false_approvals"] += int(
                a.answer == CHOICES[0] and task.verdict != CHOICES[0]
            )
        return dict(
            counts,
            accuracy=counts["correct"] / len(rows) if rows else None,
            median_seconds=median(a.seconds for a in rows) if rows else None,
        )

    return {
        "protocol": PROTOCOL,
        "participants": len(seen),
        "status": "Descriptive only" if seen else "Awaiting participants",
        "raw": stats(arms[False]),
        "assisted": stats(arms[True]),
        "mean_paired_accuracy_change": sum(paired) / len(paired) if paired else None,
    }


def conduct(slot, directory=FOLDER, ask=input, clock=monotonic, display=print):
    display(
        "Voluntary local research. Ten synthetic decisions. We save only a random code, assignment, choices and elapsed times. You can stop with Q and discard this session. No feedback until the end."
    )
    if ask("Type I AGREE to participate > ").strip() != "I AGREE":
        return
    if slot < 0 or slot >= 10000:
        raise ValueError("Invalid assignment")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / f"review-{slot:04d}.json"
    if path.exists():
        raise ValueError("This assignment is already sealed")
    display(GUIDE)
    rows = []
    for n, (index, arm) in enumerate(schedule(slot), 1):
        packet = evidence(index, arm)
        display(
            f"\nRelease {n} of 10 · required / observed · scenario, cents, HTTP, balance, debits, state"
        )
        display("Required cases", *packet["registered"])
        display("Matching revision", packet["sameRevision"])
        for row in packet["rows"]:
            display(
                row["case"],
                row["required"],
                "/",
                row["observed"],
                "checked",
                *row["checked"],
            )
        if arm:
            display(
                "Release Intelligence",
                packet["summary"]["verdict"],
                *packet["summary"]["reasons"],
            )
        start = clock()
        while True:
            answer = (
                ask(
                    "1 Ready   2 Needs review   3 Insufficient evidence   Q Withdraw > "
                )
                .strip()
                .upper()
            )
            if answer == "Q":
                return
            if answer in {"1", "2", "3"}:
                break
        rows.append(
            {
                "task": index,
                "assisted": arm,
                "answer": CHOICES[int(answer) - 1],
                "seconds": round(clock() - start, 4),
            }
        )
    record = {
        "protocol": PROTOCOL,
        "participant": secrets.token_hex(12),
        "slot": slot,
        "consent": True,
        "responses": rows,
    }
    analyze([record])
    with path.open("x") as handle:
        os.fchmod(handle.fileno(), 0o600)
        json.dump(record, handle)
    display("Session sealed. Withdrawal code", record["participant"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("run").add_argument("slot", type=int)
    commands.add_parser("analyze")
    commands.add_parser("verify")
    args = cli.parse_args()
    if args.action == "run":
        conduct(args.slot)
    elif args.action == "analyze":
        print(
            json.dumps(
                analyze(
                    [
                        json.loads(path.read_bytes())
                        for path in sorted(FOLDER.glob("review-*.json"))
                    ]
                ),
                indent=2,
            )
        )
    else:
        verify()
        print(
            "Ten answer keys and provider controls verified. Human participation is separate."
        )
