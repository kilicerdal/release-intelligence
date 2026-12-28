"""Precommitted synthetic payment experiment. Predictions never see the oracle."""

import json
import random
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from fastapi import HTTPException
from fastapi.testclient import TestClient

from artifacts import sha
from assurance.lab.models import MODELS, OPTIONS
from assurance.lab.packets import INSTRUCTION, rules, unique_keys, validate
from assurance.lab.scenarios import Scenario, compare, observe
from assurance.replay import corrected
from assurance.selection import CATALOG, ORDER, plan
from assurance.study import Pick
from bank.api import create_bank

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "evaluation/arena"
SOURCES = (
    "assurance/arena.py",
    "scripts/arena_study.py",
    "assurance/selection.py",
    "assurance/study.py",
    "assurance/lab/packets.py",
    "assurance/lab/models.py",
    "assurance/lab/scenarios.py",
    "assurance/replay.py",
    "bank/api.py",
    "bank/repaired.py",
)
# first value exercises a seeded change, second is the paired control
POLICIES = {
    "timeout": ("timeout_key_scope = delivery", "timeout_key_scope = transfer"),
    "repeat": ("second_loss_reserve = repost", "second_loss_reserve = reuse"),
    "replay": ("settled_replay_balance = subtract", "settled_replay_balance = retain"),
    "exact": ("inclusive_boundary_operator = lt", "inclusive_boundary_operator = le"),
    "funds": ("overdraft_limit_grace = 99", "overdraft_limit_grace = 0"),
    "high": ("reconcile_order = after_balance", "reconcile_order = before_balance"),
}
ROUNDS = 5
STRATEGIES = ("rules", *MODELS)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def fingerprint(value):
    return sha(canonical(value))


def now():
    return datetime.now(UTC).isoformat()


def registration():
    return {
        "version": "4.2-A",
        "design": "Six paired payment changes. Each pair has one directed fault and one control. Mix each primary statement with a distinct safe policy. Shuffle using fresh local entropy drawn after registration. Distinct amounts per pair.",
        "limits": "Synthetic variants from known risk families. Local registration and timing, no independent custody. Public and reusable after first run.",
        "arms": list(STRATEGIES),
        "prompt": INSTRUCTION,
        "options": OPTIONS,
        "scoring": "One slot per arm per input. Exposure means the selected in-inventory test failed an independent assertion. A discovery requires acceptance too. Models must cite a related line in the correct revision. The frozen rules can use priority. Weak citations are checked, receive zero credit. Other rejected, abstaining or missing answers spend the slot.",
        "selection": "Use the existing criticality and term ranking with equal costs for the first two slots. No model input or labels. Full suite has seven tests. Separate timings include selection, fresh accounts and requests inside one TestClient per case. Alternate order, five paired passes. Report medians over the whole batch and every repeat.",
        "collection": "Loopback only. Both local Qwen models at temperature zero, model digest checked. One fallback to plain JSON on schema HTTP 501. Stop a model after two consecutive timeouts or outages and retain untested slots.",
        "source": {p: sha((ROOT / p).read_bytes()) for p in SOURCES},
    }


def generate(seed):
    rng = random.Random(seed)
    items = []
    for kind in POLICIES:
        amounts = {
            "normal": rng.randint(100, 3000),
            "timeout": rng.randint(3001, 9500),
            "repeat": rng.randint(9501, 20000),
            "replay": rng.randint(20001, 49000),
            "high": rng.randint(51001, 99999),
            "exact": 100000,
            "funds": rng.randint(100001, 100099),
        }
        decoy = rng.choice([k for k in POLICIES if k != kind])
        for faulty in [True, False]:
            lines = [POLICIES[kind][int(not faulty)], POLICIES[decoy][1]]
            rng.shuffle(lines)
            items.append(
                {"kind": kind, "faulty": faulty, "amounts": amounts, "lines": lines}
            )
    rng.shuffle(items)
    return items


def test_input(key, amount):
    schedule = {
        "timeout": [True, False],
        "repeat": [True, True, False],
        "high": [True, False],
        "replay": [False, False],
    }
    return Scenario(amount=amount, timeouts=schedule.get(key, [False]))


def packet(case):
    probes = {}
    for key in ORDER:
        item = test_input(key, case["amounts"][key])
        attempts = ", ".join(
            "lost response" if t else "response" for t in item.timeouts
        )
        probes[key] = {
            "test": f"{CATALOG[key][0]} · {item.amount} cents · {attempts}",
            "requirement": CATALOG[key][1],
        }
    payload = {
        "schema": "ri.arena.1",
        "requirement": "One transfer must settle exactly once on an account with 100000 cents, even after a lost response. Allow the full balance. Reject any larger payment. All probes use a fresh account and verify balance, receipt, debit count, response and final state.",
        "numbered_change": {str(i): f"+ {v}" for i, v in enumerate(case["lines"], 1)},
        "available": probes,
    }
    payload["revision"] = fingerprint([payload, INSTRUCTION, Pick.model_json_schema()])[
        :24
    ]
    return {
        "payload": payload,
        "prompt": INSTRUCTION + "\n" + json.dumps(payload, indent=2),
        "response_schema": Pick.model_json_schema(),
    }


def proposal(item, name, answer):
    """Inspect even an ineligible pick without awarding it any credit."""
    if name == "rules":
        if answer != rules(item):
            raise ValueError("Baseline drift")
    elif "raw" in answer:
        checked = validate(answer["raw"], item)
        if any(answer.get(k) != v for k, v in checked.items()) or answer.get(
            "test"
        ) != checked.get("test"):
            raise ValueError("Mismatch between input and saved validation")
    elif answer.get("test") is not None or answer["state"] not in {
        "Timeout",
        "Unavailable",
        "Incomplete",
        "Model changed",
        "Untested",
    }:
        raise ValueError("Missing raw model response")
    test, line = answer.get("test"), answer.get("line")
    if answer["state"] in ("Weak citation", "Unsupported test"):
        decoded = Pick.model_validate(
            json.loads(answer["raw"], object_pairs_hook=unique_keys)
        )
        test, line = decoded.test, decoded.line
    return {"method": name, "state": answer["state"], "selection": test, "line": line}


def provider(case):
    if not case["faulty"]:
        return corrected
    kind = case["kind"]

    def post(wallet, transfer, timeout=False):
        attempts, amount = transfer["attempts"], transfer["amount"]
        if kind == "exact" and not attempts and amount == wallet["balance"]:
            raise HTTPException(409, "Outside boundary")
        if kind == "funds" and 0 < amount - wallet["balance"] <= 99 and not attempts:
            wallet["balance"] -= amount
            wallet["debits"].append(transfer["id"])
        if (
            kind == "high"
            and transfer["state"] == "unconfirmed"
            and amount > wallet["balance"]
        ):
            raise HTTPException(409, "Balance")
        if kind == "timeout" and transfer["state"] == "unconfirmed":
            wallet["balance"] -= amount
            wallet["debits"].append(f"{transfer['id']}:{attempts}")
        if kind == "repeat" and attempts == 2 and transfer["state"] == "unconfirmed":
            wallet["balance"] -= amount
        if kind == "replay" and transfer["state"] == "settled":
            wallet["balance"] -= amount
        return corrected(wallet, transfer, timeout)

    return post


def run_arm(client, case, reduced):
    started = perf_counter_ns()
    keys = (
        plan(case["lines"], dict.fromkeys(ORDER, 1), 2, 2)["selected"]
        if reduced
        else ORDER
    )
    failures = {}
    for key in keys:
        spec = test_input(key, case["amounts"][key])
        result = compare(observe(client, spec), spec)
        if result["failed"]:
            failures[key] = result["failed"]
    return {"selected": keys, "failures": failures}, perf_counter_ns() - started


def execute(cases, rounds=ROUNDS):
    """A disagreement between repeated observations invalidates the experiment."""
    measurements = {"full": [], "risk": []}
    ledger = []
    for r in range(rounds):
        sums = Counter()
        for i, case in enumerate(cases):
            observations = {}
            with TestClient(create_bank(provider(case))) as client:
                order = ("full", "risk") if (r + i) % 2 == 0 else ("risk", "full")
                for arm in order:
                    observed, ns = run_arm(client, case, arm == "risk")
                    sums[arm] += ns
                    observations[arm] = observed
            full = observations["full"]["failures"]
            risk = observations["risk"]
            if bool(full) != case["faulty"] or risk["failures"] != {
                k: v for k, v in full.items() if k in risk["selected"]
            }:
                raise ValueError("Fixture or subset disagreement")
            if r == 0:
                ledger.append(observations)
            elif observations != ledger[i]:
                raise ValueError("Non-repeatable outcome")
        for arm in sums:
            measurements[arm].append(round(sums[arm] / 1e6, 3))
    return ledger, measurements


def summarize(cases, answers, ledger, measurements):
    if len(cases) != 12 or len(answers) != len(cases) or len(ledger) != len(cases):
        raise ValueError("Incomplete batch")
    rows = []
    for i, (case, answer, both) in enumerate(
        zip(cases, answers, ledger, strict=True), 1
    ):
        item = packet(case)
        if answer["id"] != i or answer["prompt_hash"] != sha(item["prompt"].encode()):
            raise ValueError("Packet drift")
        failures = both["full"]["failures"]
        grades = []
        for name in STRATEGIES:
            choice = proposal(item, name, answer[name])
            fields = (
                failures.get(choice["selection"], [])
                if choice["state"] in ("Accepted", "Weak citation")
                else None
            )
            grades.append(
                {
                    **choice,
                    "failed_fields": fields,
                    "credited": bool(fields and choice["state"] == "Accepted"),
                }
            )
        rows.append(
            {
                "id": i,
                "revision": item["payload"]["revision"],
                "lines": case["lines"],
                "risk": both["risk"]["selected"],
                "failures": failures,
                "grades": grades,
            }
        )
    timing = {}
    for arm in ("full", "risk"):
        samples = measurements[arm]
        if len(samples) != ROUNDS or not all(
            type(t) in (int, float) and 0 < t < 1e8 for t in samples
        ):
            raise ValueError("Invalid timing observations")
        timing[arm] = {
            "trials": sum(len(ob[arm]["selected"]) for ob in ledger),
            "detected": sum(bool(ob[arm]["failures"]) for ob in ledger),
            "samples_ms": samples,
            "median_ms": median(samples),
        }
    return {"cases": rows, "timing": timing}
