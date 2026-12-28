"""The payment service and the reference can agree on the same wrong answer."""

import json
from itertools import islice

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from assurance import rollout
from assurance.rollout import cli, policy, selection
from assurance.rollout.oracle import contract


def test_shared_missing_credits_block_both_builds_probes_and_verification(
    monkeypatch, capsys
):
    real = rollout.serve
    assert not rollout.report()["repair"]["incidents"]

    def omit_second(order, version):
        statuses, postings = real(order, version)
        return statuses, postings[:1]

    monkeypatch.setattr(rollout, "serve", omit_second)
    rows = list(rollout.traffic())
    assert (
        sum(real(row, "repair") != omit_second(row, "repair") for row in rows) == 4990
    )
    run = rollout.replay("repair")
    assert len(run["incidents"]) == 4990
    assert run["waves"][-1]["action"] == "Pause"
    assert run["firstDivergence"] == 2
    assert run["rollbackRemaining"] == 0
    assert not run["corrections"]
    assert selection.execute(rows, "repair", selection.PROBES) == ["serial"]
    assert len(rollout.replay("candidate")["incidents"]) == 5000
    with pytest.raises(SystemExit) as error:
        cli.main(["analyze", "--base", "main", "--head", "repair", "--enforce"])
    assert error.value.code == 1
    review = json.loads(capsys.readouterr().out)
    assert review["reference_failures"] == review["release_failures"] == 4990
    assert review["decision"] == "BLOCK" and review["excess_cents"] == 0
    assert review["shortfall_cents"] == 25327410
    assert "exceeded" not in review["findings"][0]["message"]
    with pytest.raises(SystemExit) as error:
        cli.main(["verify", "--repair", "PAYMENT-482"])
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert "Repair verification failed" in captured.err and not captured.out


@pytest.mark.parametrize("faulty", [{"stable"}, {"repair"}, {"stable", "repair"}])
@pytest.mark.parametrize(
    ("statuses", "credits"),
    [
        ((200, 200), ()),
        ((200, 200), (95, 95)),
        ((200, 200), (95, 9905, 9905)),
        ((200, 200), (9905, 95)),
        ((200, 200), (94, 9906)),
        ((200, 200), (95.0, 9905)),
        ((200.0, 200), (95, 9905)),
        ((409, 200), (95, 9905)),
    ],
)
def test_bad_receipts_and_journals_on_either_side(
    monkeypatch, faulty, statuses, credits
):
    real = rollout.serve

    def fault(order, version):
        if order.number == 2 and version in faulty:
            return statuses, credits
        return real(order, version)

    monkeypatch.setattr(rollout, "serve", fault)
    run = rollout.replay("repair")
    [incident] = run["incidents"]
    assert incident["id"] == 2
    assert incident.get("referenceCorrect", True) == ("stable" not in faulty)
    assert incident.get("releaseCorrect", False) == ("repair" not in faulty)
    assert selection.execute(islice(rollout.traffic(), 2), "repair", ["serial"]) == [
        "serial"
    ]


def test_incomplete_or_duplicate_workload_cannot_clear(monkeypatch):
    rows = list(rollout.traffic())
    for corrupted in [
        [],
        rows[:100],
        [*rows[:1], *rows],
        [rows[1], rows[0], *rows[2:]],
    ]:
        monkeypatch.setattr(rollout, "traffic", lambda data=corrupted: iter(data))
        with pytest.raises(ValueError, match="rollout"):
            rollout.replay("repair")


@pytest.mark.parametrize("bad", [True, 1.0, "1", None])
def test_contract_rejects_ambiguous_cents(bad):
    with pytest.raises(ValueError, match="integer cents"):
        contract(rollout.Order(1, bad, (1,), True))
    with pytest.raises(ValueError, match="integer cents"):
        contract(rollout.Order(1, 10, (bad,), True))


@settings(max_examples=400, derandomize=True, deadline=None)
@given(
    st.integers(0, 100000),
    st.lists(st.integers(-5000, 100001), min_size=1, max_size=16),
    st.booleans(),
)
def test_only_approved_requests_spend_principal(cap, amounts, concurrent):
    row = rollout.Order(1, cap, tuple(amounts), concurrent)
    proof = contract(row)
    assert proof.matches(rollout.serve(row, "stable"))
    assert proof.matches(rollout.serve(row, "repair"))
    assert sum(proof.credits) <= cap
    assert (
        tuple(
            amount
            for amount, status in zip(amounts, proof.statuses, strict=True)
            if status == 200
        )
        == proof.credits
    )
    for prefix, (requested, status) in enumerate(
        zip(amounts, proof.statuses, strict=True)
    ):
        posted = sum(proof.credits[: proof.statuses[:prefix].count(200)])
        assert status == (200 if 0 < requested <= cap - posted else 409)


@settings(max_examples=200, derandomize=True, deadline=None)
@given(
    st.lists(
        st.tuples(st.booleans(), st.booleans(), st.booleans()), min_size=1, max_size=64
    )
)
def test_no_clean_prefix_or_cohort_can_erase_a_mismatch(rows):
    cohorts = set()
    discrepancies = 0
    paused = False
    for reference_ok, release_ok, cohort in rows:
        cohorts.add(cohort)
        discrepancies += policy.violation(reference_ok, release_ok)
        paused |= (reference_ok, release_ok) != (True, True)
        action = policy.wave_action(discrepancies, len(cohorts))
        assert action == (
            "Pause" if paused else "Continue" if len(cohorts) == 2 else "Observe"
        )
        verdict = policy.decision(bool(discrepancies), len(cohorts) < 2, simulated=True)
        assert policy.enforcement_code(verdict) == (
            1 if paused else 0 if action == "Continue" else 3
        )


def test_repair_verification_rejects_a_different_defect_on_the_same_orders(
    monkeypatch, capsys
):
    real = rollout.serve

    def substitute(order, version):
        if version == "candidate" and order.concurrent:
            return (200, 200), (6000, 5001)
        return real(order, version)

    monkeypatch.setattr(rollout, "serve", substitute)
    with pytest.raises(SystemExit) as error:
        cli.main(["verify", "--repair", "PAYMENT-482"])
    assert error.value.code == 2
    assert "Repair verification failed" in capsys.readouterr().err


def test_invalid_credits_cannot_create_monetary_corrections(monkeypatch, capsys):
    real = rollout.serve

    def malformed(order, version):
        if version == "repair" and order.number == 2:
            return (200, 200), (95, "9905")
        return real(order, version)

    monkeypatch.setattr(rollout, "serve", malformed)
    run = rollout.replay("repair")
    assert run["incidents"][0]["shortfallCents"] is None
    assert not run["corrections"]
    with pytest.raises(SystemExit) as error:
        cli.main(["analyze", "--base", "main", "--head", "repair", "--enforce"])
    assert error.value.code == 1
    assert json.loads(capsys.readouterr().out)["unpriced_orders"] == 1
    assert selection.execute(
        islice(rollout.traffic(), 2), "repair", ["serial", "conservation"]
    ) == ["conservation", "serial"]
