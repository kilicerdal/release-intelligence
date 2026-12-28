"""Run 18 paired experiments in an isolated synthetic payment lab."""

from . import payments, quality, reproduction
from .common import Check
from .reproduction import Scenario


def report() -> dict[str, list[Check]]:
    scenario = Scenario()
    case = scenario.refund_case
    original = payments.refund(case, atomic=False)
    protected = payments.refund(case, atomic=True)
    return {
        "tests": quality.checks(),
        "reproduction": reproduction.checks(scenario, original, protected),
        "payments": payments.checks(case, original, protected),
    }


def bundle() -> bytes:
    """Create a deterministic ZIP of the local lab with an isolated replay command."""
    from .archive import pack

    return pack(report())
