"""Qualify workshop output independently of the original scenario generator."""

from itertools import product

import pytest

from assurance.blind.drafts import qualify
from assurance.lab.drafts import drafts
from assurance.lab.scenarios import Scenario, corrected, execute, scenario


@pytest.mark.parametrize(
    "amount", [1, 2500, 50000, 50001, 99999, 100000, 100001, 200000]
)
def test_every_allowed_timeout_shape_at_money_boundaries(amount):
    for length in range(1, 7):
        for flags in product([False, True], repeat=length):
            case = Scenario(amount=amount, timeouts=list(flags))
            bundle = drafts(case)
            assert set(bundle) == {"pytest", "Playwright", "REST Assured"}
            compile(bundle["pytest"], "workshop.py", "exec")


@pytest.mark.parametrize(
    ("language", "literal", "changed"),
    [
        ("pytest", "97500", "97501"),
        ("pytest", "assert actual == ", "assert True or actual == "),
        ("Playwright", "Array(1)", "Array(0)"),
        ("Playwright", "[504, 200]", "[200, 504]"),
        ("Playwright", "/repaired/accounts", "/stable/accounts"),
        ("REST Assured", 'assertEquals("settled"', 'assertEquals("pending"'),
        ("REST Assured", "true, false", "false, true"),
        ("REST Assured", "assertEquals(payment,", "assertNotEquals(payment,"),
    ],
)
def test_reject_bad_assertion_wrong_target_or_dead_code(language, literal, changed):
    case = scenario("timeout")
    bundle = drafts(case)
    bundle[language] = bundle[language].replace(literal, changed)
    with pytest.raises(ValueError):
        qualify(case, bundle)


def test_bad_generator_expectation_stops_all_exports(monkeypatch):
    original = Scenario.expected
    monkeypatch.setattr(
        Scenario, "expected", lambda case: {**original(case), "balance": 100000}
    )
    with pytest.raises(ValueError, match="regression assertion"):
        drafts(scenario("timeout"))


@pytest.mark.parametrize(
    "name", ["timeout", "normal", "funds", "high", "repeat", "exact", "replay"]
)
def test_fixed_templates_match_fresh_repaired_account(name):
    from assurance.blind.drafts import contract

    case = scenario(name)
    drafts(case)
    assert execute(corrected, case)["actual"] == contract(case.amount, case.timeouts)
