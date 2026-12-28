"""Deterministic reproduction of state leaks, environment drift and concurrent refunds."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta, timezone
from hashlib import sha256
from typing import TypeVar

from .common import Check, check
from .payments import RefundCase, refund

T = TypeVar("T")


def minimize(
    sequence: list[T], fails: Callable[[list[T]], bool]
) -> tuple[list[T], int]:
    """Delta debugging. The caller must match the original failure signature."""
    calls = 0

    def matches(trial):
        nonlocal calls
        calls += 1
        return fails(trial)

    if not matches(sequence):
        raise ValueError("The supplied sequence does not reproduce the failure")
    if matches([]):
        return [], calls
    current = sequence.copy()
    divisions = 2
    while len(current) >= 2:
        size = (len(current) + divisions - 1) // divisions
        for start in range(0, len(current), size):
            smaller = current[:start] + current[start + size :]
            if matches(smaller):
                current = smaller
                divisions = max(2, divisions - 1)
                break
        else:
            if divisions >= len(current):
                break
            divisions = min(len(current), divisions * 2)
    return current, calls


@dataclass(frozen=True)
class Scenario:
    seed: int = 7303
    original: int = 10000
    requests: tuple[int, int] = (6000, 5000)
    first: int = 0

    @property
    def refund_case(self):
        return RefundCase(self.original, self.requests, self.first)

    def order(self):
        ids = [f"payment-{n:03d}" for n in range(1, 99)] + [
            "refund-in-euros",
            "statement-in-dollars",
        ]
        return sorted(
            ids, key=lambda key: sha256(f"{self.seed}/{key}".encode("ascii")).digest()
        )

    def inputs(self):
        return {
            "version": 1,
            "seed": self.seed,
            "order": self.order(),
            "starting_currency": "USD",
            "schedule": {
                "first_writer": self.first,
                "original_cents": self.original,
                "requests_cents": list(self.requests),
                "synchronize_after": "balance-read",
            },
            "environment": {"base": asdict(BASE), "candidate": asdict(CANDIDATE)},
        }


@dataclass(frozen=True)
class Environment:
    locale: str
    offset_minutes: int
    timeout_ms: int
    runtime: str


BASE = Environment("en-US", 0, 500, "A")
CANDIDATE = Environment("fr-FR", -300, 750, "B")


def run_suite(order: list[str], *, isolated: bool) -> list[str]:
    """Execute each test with either shared state or a fresh fixture."""
    failures = []
    context = {"currency": "USD"}
    for name in order:
        if isolated:
            context = {"currency": "USD"}
        if name == "refund-in-euros":
            context["currency"] = "EUR"
            observed = format_money(6000, context["currency"])
            expected = "60.00 EUR"
        elif name == "statement-in-dollars":
            observed = format_money(5000, context["currency"])
            expected = "50.00 USD"
        elif (
            name.startswith("payment-")
            and name[8:].isdigit()
            and 1 <= int(name[8:]) <= 98
        ):
            dollars = int(name[8:])
            observed = format_money(dollars * 100, "USD")
            expected = f"{dollars}.00 USD"
        else:
            raise ValueError("Unknown case")
        if observed != expected:
            failures.append(f"{name} expected {expected}, received {observed}")
    return failures


def format_money(value, currency):
    return f"{value // 100}.{value % 100:02d} {currency}"


def export_day(stamp: str, env: Environment, *, repaired: bool) -> str:
    """A settlement export is defined in UTC regardless of its host's local clock."""
    instant = datetime.fromisoformat(stamp)
    if instant.utcoffset() is None:
        raise ValueError("An offset is required")
    zone = UTC if repaired else timezone(timedelta(minutes=env.offset_minutes))
    return instant.astimezone(zone).date().isoformat()


def isolate(
    base: Environment, candidate: Environment, observe: Callable[[Environment], str]
):
    """Only attribute a difference if a one-field swap explains it in both directions."""
    before, after = observe(base), observe(candidate)
    trials = []
    for key, original in asdict(base).items():
        changed = getattr(candidate, key)
        if original == changed:
            continue
        introduced = observe(replace(base, **{key: changed}))
        reverted = observe(replace(candidate, **{key: original}))
        trials.append(
            {
                "field": key,
                "introduced": introduced,
                "reverted": reverted,
                "isolated": before != after
                and introduced == after
                and reverted == before,
            }
        )
    return {
        "base": before,
        "candidate": after,
        "trials": trials,
        "causes": [trial["field"] for trial in trials if trial["isolated"]],
    }


def checks(scenario: Scenario, faulty: dict, protected: dict) -> list[Check]:
    order = scenario.order()
    errors = run_suite(order, isolated=False)
    fixed = run_suite(order, isolated=True)
    if not errors:
        raise ValueError("Order no longer demonstrates the intended defect")

    def matches(ids):
        return run_suite(ids, isolated=False) == errors

    reduced, calls = minimize(order, matches)
    singles = sum(matches([i]) for i in order)
    repetitions = [run_suite(reduced, isolated=False) for _ in range(10)]
    repair_trials = [run_suite(reduced, isolated=True) for _ in range(10)]
    reverse = run_suite(reduced[::-1], isolated=False)
    payload = scenario.inputs()
    from_order = run_suite(payload["order"], isolated=False)
    stamp = "2026-03-01T00:01:00Z"
    original_env = isolate(
        BASE, CANDIDATE, lambda env: export_day(stamp, env, repaired=False)
    )
    repaired_env = isolate(
        BASE, CANDIDATE, lambda env: export_day(stamp, env, repaired=True)
    )
    case = scenario.refund_case
    other = replace(case, first=1 - case.first)
    order_b = refund(other, atomic=False)
    protected_b = refund(other, atomic=True)
    # A package includes this same manifest and executes all checks from its own code.
    recovered = Scenario(
        payload["seed"],
        payload["schedule"]["original_cents"],
        tuple(payload["schedule"]["requests_cents"]),
        payload["schedule"]["first_writer"],
    )
    return [
        check(
            "replay",
            "A repeatable failure",
            "A shuffled payment suite leaks its currency setting.",
            "Each test gets its own currency setting in the repaired runner.",
            errors == from_order and len(errors) == 1,
            not fixed,
            seed=scenario.seed,
            failure=errors,
            ordered_cases=order,
            repaired_failures=fixed,
        ),
        check(
            "minimize",
            "From one hundred tests to two",
            "The same failure survives removal of 98 tests. No single test reproduces it.",
            "The isolated fixture passes the minimal sequence.",
            len(reduced) == 2 and singles == 0 and matches(reduced),
            not run_suite(reduced, isolated=True),
            started=len(order),
            minimal=reduced,
            search_runs=calls,
            matching_singletons=singles,
            signature=errors,
        ),
        check(
            "test-order",
            "One test altered the next",
            "The two tests failed together on ten runs. Reversing them passed.",
            "All ten replays passed with a fresh fixture per test.",
            all(r == errors for r in repetitions) and not reverse,
            not any(repair_trials),
            sequence=reduced,
            repetitions=len(repetitions),
            matching_failures=sum(r == errors for r in repetitions),
            reversed_failures=reverse,
            failing_repairs=sum(bool(r) for r in repair_trials),
        ),
        check(
            "environment",
            "A different day on another host",
            "Four settings changed. Only the clock offset reproduced the previous date.",
            "The export now uses the UTC day on both hosts.",
            original_env["causes"] == ["offset_minutes"],
            repaired_env["base"] == repaired_env["candidate"] == "2026-03-01"
            and not repaired_env["causes"],
            instant=stamp,
            settings=payload["environment"],
            candidate=original_env,
            repair=repaired_env,
        ),
        check(
            "interleaving",
            "Replay both commit orders",
            "Both refund schedules approved an impossible pair of payments.",
            "With an atomic check the first writer succeeds in either schedule.",
            not faulty["serializable"] and not order_b["serializable"],
            protected["serializable"]
            and protected_b["serializable"]
            and protected["responses"] == protected_b["responses"][::-1],
            first_a=faulty,
            first_b=order_b,
            protected_a=protected,
            protected_b=protected_b,
        ),
        check(
            "package",
            "Portable failure evidence",
            "The recorded inputs reproduce the original test failure and refund trace.",
            "The same inputs verify both repairs in a fresh run.",
            recovered.order() == order
            and matches(recovered.order())
            and refund(recovered.refund_case, atomic=False) == faulty,
            not run_suite(recovered.order(), isolated=True)
            and refund(recovered.refund_case, atomic=True) == protected,
            seed=payload["seed"],
            schedule=payload["schedule"],
            version=payload["version"],
            replay="python3 -I replay.py",
        ),
    ]
