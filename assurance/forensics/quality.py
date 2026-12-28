"""Instrumented test probes and an independent fee policy for a synthetic processor."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext

from .common import Check, cents, check

AMOUNT = 10020
# The independent acceptance criteria are fixed in advance of both test builds.
POLICY = {"status": 200, "fee": 311, "charged": 10331}
FIELDS = frozenset(POLICY)


def accepted_fee(amount: int) -> int:
    """Policy amount in cents. Calculate 2.75% to nearest cent, then add 35 cents."""
    with localcontext() as ctx:
        ctx.prec = 32
        variable = Decimal(cents(amount)) * Decimal("0.0275")
        return int(variable.to_integral_value(rounding=ROUND_HALF_UP)) + 35


def process(amount: int, build: str) -> dict[str, int]:
    """Integer implementation. The candidate accidentally truncates before posting."""
    if build not in {"base", "candidate", "duplicate", "response"}:
        raise ValueError("Unknown payment build")
    adjustment = 0 if build == "candidate" else 5000
    fee = (cents(amount) * 275 + adjustment) // 10000 + 35
    return {
        "status": 202 if build == "response" else 200,
        "fee": fee,
        "charged": (amount + fee) * (2 if build == "duplicate" else 1),
    }


@dataclass(frozen=True)
class Rule:
    """Closed integer interval. Missing bounds mean the field is unconstrained."""

    field: str
    low: int | None = None
    high: int | None = None

    def __post_init__(self):
        if self.field not in FIELDS or any(
            n is not None and type(n) is not int for n in (self.low, self.high)
        ):
            raise ValueError("Invalid assertion")
        if self.low is not None and self.high is not None and self.low > self.high:
            raise ValueError("Empty assertion interval")

    def accepts(self, value: int) -> bool:
        return (
            type(value) is int
            and (self.low is None or self.low <= value)
            and (self.high is None or self.high >= value)
        )


def exact(field, expected):
    return Rule(field, expected, expected)


def compare(before: Rule, after: Rule) -> str:
    """Compare the sets of accepted integers, independently of any one observation."""
    if before.field != after.field:
        raise ValueError("Compare the same field")

    def subset(a, b):
        return (b.low is None or (a.low is not None and a.low >= b.low)) and (
            b.high is None or (a.high is not None and a.high <= b.high)
        )

    if before == after:
        return "unchanged"
    if subset(before, after):
        return "weakened"
    if subset(after, before):
        return "strengthened"
    return "changed"


class Probe:
    """A small trusted runner. Only executed checks contribute to field coverage."""

    def __init__(self, receipt):
        self.receipt = receipt
        self.observations = {}

    def expect(self, rule: Rule):
        field = rule.field
        if field in self.observations:
            raise ValueError("Duplicate field assertion")
        self.observations[field] = {
            "low": rule.low,
            "high": rule.high,
            "observed": self.receipt[field],
            "passed": rule.accepts(self.receipt[field]),
        }


def execute(receipt, body, required=FIELDS):
    """Compare completed assertion events with the external set of obligations."""
    if not required or not required <= FIELDS:
        raise ValueError("Require at least one known field")
    probe = Probe(receipt)
    body(probe)
    seen = probe.observations
    meaningful = {
        k for k, v in seen.items() if v["low"] is not None or v["high"] is not None
    }
    passed = all(v["passed"] for v in seen.values())
    missing = sorted(required - meaningful)
    return {
        "runner_passed": passed,
        "complete": not missing,
        "missing": missing,
        "assertions": seen,
    }


def payment_test(probe, fee=311, *, skip_on_success=False, allow_lower=False):
    probe.expect(exact("status", 200))
    if skip_on_success and probe.receipt["status"] == 200:
        return
    probe.expect(Rule("fee", 0 if allow_lower else fee, fee))
    probe.expect(Rule("charged", AMOUNT if allow_lower else AMOUNT + fee, AMOUNT + fee))


def cross_check(expected_fee: int):
    """Run base and candidate test logic against both processor builds."""
    rows = {}
    for build in ("base", "candidate"):
        receipt = process(AMOUNT, build)
        rows[build] = {
            "base_tests": execute(receipt, payment_test)["runner_passed"],
            "candidate_tests": execute(
                receipt, lambda p: payment_test(p, expected_fee)
            )["runner_passed"],
            "meets_policy": receipt == POLICY,
            "receipt": receipt,
        }
    base, changed = rows.values()
    return {
        "matrix": rows,
        "masked": (
            base["meets_policy"]
            and base["base_tests"]
            and not changed["base_tests"]
            and changed["candidate_tests"]
            and not changed["meets_policy"]
        ),
    }


def passes(receipt, fields):
    def test(probe):
        for field in fields:
            probe.expect(exact(field, POLICY[field]))

    trial = execute(receipt, test, set(fields))
    return trial["complete"] and trial["runner_passed"]


def effectiveness():
    """Execute every probe against four historical synthetic releases and their fixes."""
    tests = {
        "http": ("status",),
        "fee": ("fee",),
        "posted amount": ("charged",),
        "full receipt": tuple(POLICY),
    }
    builds = ["candidate", "duplicate", "response", "candidate"]
    outcomes = []
    for index, build in enumerate(builds, 1):
        faulty = process(AMOUNT, build)
        repair = process(AMOUNT, "base")
        caught, false_alarms = [], []
        for name, fields in tests.items():
            if not passes(repair, fields):
                false_alarms.append(name)
            elif faulty != POLICY and not passes(faulty, fields):
                caught.append(name)
        outcomes.append(
            {
                "release": f"R{index}",
                "injected": build,
                "caught": caught,
                "false_alarms": false_alarms,
            }
        )
    return {
        "releases": outcomes,
        "detections": {
            name: sum(name in r["caught"] for r in outcomes) for name in tests
        },
        "opportunities": len(outcomes),
    }


def checks() -> list[Check]:
    base = process(AMOUNT, "base")
    candidate = process(AMOUNT, "candidate")
    empty = execute(base, lambda p: p.expect(Rule("fee")))
    guard = execute(base, lambda p: payment_test(p, skip_on_success=True))
    good = execute(base, payment_test)
    relaxed = execute(candidate, lambda p: payment_test(p, allow_lower=True))
    strict = execute(candidate, payment_test)

    def rule(result, field):
        assertion = result["assertions"].get(field, {})
        return Rule(field, assertion.get("low"), assertion.get("high"))

    changes = {
        field: compare(rule(strict, field), rule(relaxed, field)) for field in POLICY
    }
    changed, preserved = cross_check(310), cross_check(311)
    vectors = [
        {
            "amount": n,
            "policy": accepted_fee(n),
            "candidate": process(n, "candidate")["fee"],
            "repair": process(n, "base")["fee"],
        }
        for n in (1, 18, 19, 200, 10000, AMOUNT, 99999)
    ]
    history = effectiveness()
    complete = good["complete"] and good["runner_passed"]
    return [
        check(
            "empty-test",
            "A test that proves nothing",
            "The runner accepted a fee check with no upper or lower bound.",
            "The strict test recorded three meaningful comparisons.",
            empty["runner_passed"] and set(empty["missing"]) == FIELDS,
            complete,
            original=empty,
            strict=good,
        ),
        check(
            "weakened",
            "Relaxed assertions",
            "Two widened intervals allowed a one-cent undercharge.",
            "Exact checks reject the undercharge and accept the correct receipt.",
            relaxed["runner_passed"]
            and changes
            == {"status": "unchanged", "fee": "weakened", "charged": "weakened"},
            not strict["runner_passed"] and complete,
            changes=changes,
            relaxed=relaxed,
            strict=strict,
        ),
        check(
            "masked-failure",
            "The expected value changed too",
            "The changed test accepted the defective processor. The original test rejected it.",
            "Keeping the independent fee rule exposes the mismatch.",
            changed["masked"] and not changed["matrix"]["base"]["candidate_tests"],
            not preserved["masked"]
            and not preserved["matrix"]["candidate"]["candidate_tests"]
            and complete,
            policy=POLICY.copy(),
            changed=changed,
            preserved=preserved,
        ),
        check(
            "silent-skip",
            "The successful response hid an early return",
            "The status check ran. Both money checks were skipped.",
            "Removing the guard restores the required comparisons.",
            guard["runner_passed"] and guard["missing"] == ["charged", "fee"],
            complete,
            guarded=guard,
            fixed=good,
        ),
        check(
            "independent-policy",
            "An independent fee calculation",
            "The candidate truncates fractional cents before posting.",
            "Integer half-up rounding agrees with the decimal policy on all seven inputs.",
            any(row["candidate"] != row["policy"] for row in vectors),
            all(row["repair"] == row["policy"] for row in vectors),
            vectors=vectors,
        ),
        check(
            "history",
            "Which checks caught each fault?",
            "The status probe missed three of four injected regressions.",
            "The full receipt test rejected all four faulty releases and accepted their repairs.",
            history["detections"]["http"] == 1,
            history["detections"]["full receipt"] == history["opportunities"]
            and all(not row["false_alarms"] for row in history["releases"]),
            **history,
        ),
    ]
