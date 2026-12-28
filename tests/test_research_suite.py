"""A reduced plan must reproduce detections, not just an inventory of IDs."""

from copy import deepcopy
from itertools import combinations

import pytest

from assurance.research.archive import verify
from assurance.research.plans import replay
from assurance.research.suite import PROBES, coverage, execute, minimize, validate_plan


@pytest.fixture(scope="module")
def report():
    return verify()


def test_assertion_exposure_redundancy_and_identity_gap(report):
    cases = {row["id"]: row for row in report["suite"]["tests"]}
    weak = cases["T01"]
    assert weak["observed"]["F1"]["statuses"] == weak["expected"]["statuses"]
    assert weak["observed"]["F1"]["balance"] == 18
    assert weak["expected"]["balance"] == 59
    assert weak["found"] == [] and weak["additional"]["balance"] == ["F1", "F7"]
    assert cases["T04"]["same"] == ["T12"]
    assert cases["T07"]["exclusive"] == ["F3"]
    assert cases["T06"]["mismatches"]["F10"] == ["ids"]
    assert cases["T06"]["uniqueChecks"]["count"] == ["F9"]


def test_active_plans_are_minimal_and_survivor_is_covered_by_identity(report):
    matrix = report["suite"]
    tests = matrix["tests"]
    assert sum(t["calls"] for t in tests) == 23
    best = minimize(tests)
    assert len(best) == 5 and matrix["baseline"]["calls"] == 8
    assert all(coverage(group) != coverage(tests) for group in combinations(tests, 4))
    assert [t["id"] for t in best] == matrix["baseline"]["selected"]
    assert matrix["baseline"]["survivors"] == ["F10"]
    assert matrix["strengthened"]["survivors"] == []
    for row in tests:
        active = [other for other in tests if other != row]
        result = validate_plan(active)
        assert coverage(active) == set(result["detected"])
        assert set(result["survivors"]) == {"F10", *row["exclusive"]}


def test_real_execution_rejects_a_fabricated_detection(report):
    forged = deepcopy(report["suite"]["tests"])
    for row in forged:
        row["found"].append("F10")
    with pytest.raises(ValueError, match="did not reproduce"):
        validate_plan(forged)
    with pytest.raises(ValueError, match="Unknown fault"):
        execute(PROBES[0], "unknown")


def test_optimization_prefers_fewer_tests_then_fewer_calls_then_id():
    probes = [
        {"id": "Z", "calls": 2, "found": ["F1", "F2"]},
        {"id": "B", "calls": 2, "found": ["F1", "F2"]},
        {"id": "A", "calls": 3, "found": ["F1", "F2"]},
        {"id": "D", "calls": 1, "found": ["F2"]},
        {"id": "C", "calls": 1, "found": ["F1"]},
    ]
    assert minimize(probes) == [probes[1]]
    assert minimize([]) == [] and minimize([{"found": [], "id": "X"}]) == []


@pytest.fixture
def export(report):
    disabled = {
        "id": "T07",
        "owner": "Team",
        "reason": "Fixture check",
        "created": "2026-12-26",
        "expires": "2027-01-02",
    }
    active = [r for r in report["suite"]["tests"] if r["id"] != disabled["id"]]
    return {
        "suite": report["suiteHash"],
        "asOf": "2026-12-26",
        "strengthened": False,
        "quarantines": [disabled],
        "plan": validate_plan(active),
    }


def test_temporary_exception_recomputes_risk_and_expires_exactly(export, report):
    assert replay(export, report)["survivors"] == ["F3", "F10"]
    export["asOf"] = "2027-01-02"
    with pytest.raises(ValueError, match="executed minimum"):
        replay(export, report)
    export["plan"] = report["suite"]["baseline"]
    assert replay(export, report)["survivors"] == ["F10"]
    export.update(strengthened=True, plan=report["suite"]["strengthened"])
    assert replay(export, report)["survivors"] == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("owner", " "),
        ("reason", ""),
        ("owner", "\n"),
        ("id", "T99"),
        ("created", "2026-12-32"),
        ("expires", "2026-12-26"),
        ("expires", "2027-02-02"),
    ],
)
def test_reject_ambiguous_or_invalid_exceptions(export, report, field, value):
    export["quarantines"][0][field] = value
    with pytest.raises(ValueError):
        replay(export, report)


def test_reject_forged_plan_and_duplicate_exception(export, report):
    export["plan"]["calls"] = 0
    with pytest.raises(ValueError, match="executed minimum"):
        replay(export, report)
    export["quarantines"] *= 2
    with pytest.raises(ValueError, match="duplicate"):
        replay(export, report)
    export["suite"] = "x"
    with pytest.raises(ValueError, match="matching suite"):
        replay(export, report)
