"""Regression checks for the independent automated rollout review."""

import runpy

import pytest

from assurance import rollout
from assurance.intake.evidence import Packet
from assurance.rollout import selection
from assurance.rollout.cli import impact


@pytest.mark.parametrize(
    "credits", [(), (6000,), (4000, 6000), (6000, 3999), (5999, 4001), (6000.0, 4000)]
)
def test_both_oracles_reject_wrong_postings_even_under_the_cap(
    monkeypatch, tmp_path, credits
):
    monkeypatch.setattr(rollout, "serve", lambda *_: ((200, 200), credits))
    case = rollout.blind_cases()[1]
    assert case["expected"] == case["statuses"] == [200, 200]
    assert case["posted"] <= case["original"]
    assert case["expectedPostings"] == [6000, 4000]
    assert not case["correct"]
    # Modifying the result should never teach the promoted test to accept that result.
    case["expectedPostings"] = list(credits)
    source = tmp_path / "test_refund_2.py"
    source.write_text(selection.regression(case))
    with pytest.raises(AssertionError):
        runpy.run_path(str(source))["test_refund_2"]()


def test_fixed_expectations_allow_the_exact_split_and_reject_an_unknown_case(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("RI_RELEASE", "candidate")
    case = rollout.blind_cases()[1]
    assert case["correct"] and case["postings"] == [6000, 4000]
    source = tmp_path / "test_refund_2.py"
    source.write_text(selection.regression(case))
    runpy.run_path(str(source))["test_refund_2"]()
    for item in (False, 0, 9, "1"):
        with pytest.raises(ValueError, match="Unknown"):
            selection.regression({"id": item})


def test_readers_cannot_edit_later_reviews():
    first = rollout.report()
    first["candidate"]["incidents"].clear()
    first["challenge"][1]["expectedPostings"][0] = 1
    again = rollout.report()
    assert len(again["candidate"]["incidents"]) == 10
    assert again["candidate"]["incidents"][0]["id"] == 240
    assert again["challenge"][1]["expectedPostings"] == [6000, 4000]


@pytest.mark.parametrize("result", ["failure", "skipped", "error"])
def test_unassigned_check_remains_visible_without_inventing_a_location(result):
    packet = Packet.model_validate(
        {
            "revision": "demo",
            "changed": ["checkout.py"],
            "policy": {
                "repo": "example/payments",
                "workflow": ".github/workflows/ci.yml",
                "dependencies": [],
                "requirements": [
                    {
                        "key": "PAY-1",
                        "title": "Check the amount",
                        "severity": "High",
                        "paths": ["checkout.py"],
                        "tests": ["A::main"],
                    }
                ],
            },
            "report": (
                '<testsuite tests="3"><testcase classname="A" name="main"/>'
                '<testcase classname="B" name="success"/>'
                f'<testcase classname="B" name="other"><{result}/></testcase></testsuite>'
            ),
        }
    )
    outcome = impact(packet, {"checkout.py": 92})
    assert outcome["decision"] == "BLOCK"
    [item] = outcome["findings"]
    assert item["requirement"] == "UNASSIGNED"
    assert item["path"] is item["line"] is None
    assert item["tests"] == ["B::other"] and item["severity"] == "error"
    packet.report = packet.report.replace(f"<{result}/>", "")
    assert not impact(packet, {})["findings"]


@pytest.mark.parametrize(
    "bad",
    [
        ("", 1, 1000),
        (None, 1, 1000),
        (" ", 1, 1000),
        (" a", 1, 1000),
        ("r", True, 1000),
        ("r", 1.0, 1000),
        ("r", 1, True),
        ("r", 1, 10.0),
        ("r", 1, 0),
        ("r", 2, 1000),
        None,
    ],
)
def test_journal_requires_real_references_ids_and_cents(bad):
    with pytest.raises(ValueError, match="Invalid recovery posting"):
        rollout.reconcile({1: 1000}, [bad])


def test_invalid_recovery_accounts_and_duplicates_are_rejected():
    for accounts in ({True: 1000}, {1: True}, {1: -1}, {1: 10.0}):
        with pytest.raises(ValueError, match="Invalid recovery account"):
            rollout.reconcile(accounts, [])
    with pytest.raises(ValueError, match="Invalid recovery posting"):
        rollout.reconcile({1: 1000}, [("r", 1, 500)] * 2)


def test_partial_recovery_resumes_once_even_if_generated_references_are_taken():
    accounts = {1: 1000}
    prior = [("restore-1", 1, 400), ("restore-1-2", 1, 100)]
    result = rollout.recover(accounts, iter(prior))
    assert result == [*prior, ("restore-1-3", 1, 500)]
    assert not rollout.reconcile(accounts, result)
    assert rollout.recover(accounts, iter(result)) == result
    assert rollout.recover(accounts, prior) == result
    assert rollout.recover({1: 1000}, [prior[0]])[-1] == ("restore-1-2", 1, 600)
    with pytest.raises(ValueError, match="Over-correction"):
        rollout.recover(accounts, [("large", 1, 1001)])


def test_individual_probe_also_exercises_second_request(monkeypatch):
    case = rollout.Order(1, 10000, (6000, 5000), True)
    seen = []

    def fail_second(order, version):
        seen.append(order.amounts)
        if order.amounts == (5000,):
            return (409,), ()
        return rollout.serve(order, version)

    monkeypatch.setattr(selection, "serve", fail_second)
    assert selection.execute([case], "candidate", ["individual"]) == ["individual"]
    assert seen == [(6000,), (5000,)]
