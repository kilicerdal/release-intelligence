"""Exercise paired accounting and concurrency controls outside the curated presentation."""

from dataclasses import replace

import pytest

from assurance.forensics.payments import (
    Credit,
    Entry,
    Instruction,
    RefundCase,
    audit_postings,
    capture,
    credits,
    legal_histories,
    outstanding,
    refund,
)


@pytest.mark.parametrize(
    ("first", "responses", "total"),
    [
        (0, [200, 409], 6000),
        (1, [409, 200], 5000),
    ],
)
def test_refunds_reproduce_both_real_thread_schedules(first, responses, total):
    case = RefundCase(first=first)
    faulty = refund(case, atomic=False)
    repaired = refund(case, atomic=True)
    assert faulty["responses"] == [200, 200]
    assert faulty["refunded_cents"] == 11000 and not faulty["serializable"]
    assert repaired["responses"] == responses
    assert repaired["refunded_cents"] == total and repaired["serializable"]
    for result in (faulty, repaired):
        trace = result["trace"]
        assert [r["available_cents"] for r in trace["parallel_reads"]] == [10000, 10000]
        assert [r["worker"] for r in trace["writes_in_order"]] == [first, 1 - first]
    assert faulty["trace"]["writes_in_order"][1]["checked_cents"] == 10000
    assert repaired["trace"]["writes_in_order"][1]["checked_cents"] == 10000 - total
    for _ in range(10):
        assert refund(case, atomic=False) == faulty
        assert refund(case, atomic=True) == repaired


@pytest.mark.parametrize(
    ("amounts", "statuses", "budget"),
    [
        ((6000, 4000), [200, 200], 10000),
        ((10001, 10000), [409, 200], 10000),
        ((10001, 10001), [409, 409], 0),
        ((6000, 3999), [200, 200], 9999),
    ],
)
def test_atomic_guard_allows_legitimate_and_rejects_invalid_refunds(
    amounts, statuses, budget
):
    for first in (0, 1):
        case = RefundCase(requests=amounts, first=first)
        result = refund(case, atomic=True)
        assert result["responses"] == statuses
        assert result["refunded_cents"] == budget
        assert result["serializable"]
        assert len(legal_histories(case)) == 2


@pytest.mark.parametrize("n", [True, 0, -1, 1.01, 10**12 + 1])
def test_bad_money_cannot_enter_the_journal(n):
    with pytest.raises(ValueError):
        RefundCase(requests=(6000, n))
    with pytest.raises(ValueError):
        Credit("A", "refund", n)
    with pytest.raises(ValueError):
        Instruction("P", "a", "b", "USD", n)


def test_individual_movements_must_match_source_including_account_and_currency():
    payments = [Instruction("P", "merchant", "customer", "USD", 6000)]
    debit = Entry("P", "merchant", "USD", -6000)
    credit = Entry("P", "customer", "USD", 6000)
    assert audit_postings(payments, [credit, debit])["matched"]
    assert not audit_postings(payments, [])["matched"]
    for field, value in (
        ("movement", "Q"),
        ("account", "wrong"),
        ("currency", "JPY"),
        ("delta", 5999),
    ):
        changed = replace(credit, **{field: value})
        assert not audit_postings(payments, [debit, changed])["matched"]
    assert not audit_postings(payments, [debit, credit] * 2)["matched"]
    assert not audit_postings(
        payments, [debit, credit, replace(credit, movement="unknown")]
    )["matched"]
    with pytest.raises(ValueError):
        audit_postings(payments * 2, [debit, credit])
    with pytest.raises(ValueError):
        Entry("P", "merchant", "USD", True)


def test_independent_pair_checks_catch_global_cancellation_and_equal_credit_swaps():
    source = [
        Instruction(key, "M", payee, "USD", 1000)
        for key, payee in [("A", "x"), ("B", "y")]
    ]
    debits = [Entry(key, "M", "USD", -1000) for key in ("A", "B")]
    credits = [Entry("A", "y", "USD", 1000), Entry("B", "x", "USD", 1000)]
    swapped = audit_postings(source, debits + credits)
    assert [e["reasons"] for e in swapped["exceptions"]] == [
        ["wrong-or-missing-credit"]
    ] * 2
    missing = audit_postings(source, [debits[0], credits[1]])
    assert all("unbalanced" in e["reasons"] for e in missing["exceptions"])


def test_exclusive_authorization_boundary_compares_instants():
    args = ("2026-06-01T01:00:00Z", "2026-06-01T01:05:00Z")
    assert capture(*args, args[0], strict=True) == 200
    assert capture(*args, "2026-06-01T03:04:59.999999+02:00", strict=True) == 200
    assert capture(*args, "2026-05-31T21:05:00-04:00", strict=True) == 409
    assert capture(*args, "2026-05-31T21:05:00-04:00", strict=False) == 200
    assert capture(*args, "2026-06-01T00:59:59Z", strict=True) == 409
    with pytest.raises(ValueError):
        capture(*args, "2026-06-01T01:05:00", strict=True)
    with pytest.raises(ValueError):
        capture(*args[::-1], args[0], strict=True)


def test_shared_adjustment_budget_checks_duplicate_and_conflicting_references():
    ref = Credit("R", "refund", 6000)
    dispute = Credit("D", "chargeback", 5000)
    assert credits(10000, [ref, dispute], shared=False)["excess"] == 1000
    for a, b in ((ref, dispute), (dispute, ref)):
        result = credits(10000, [a, b, a, replace(a, amount=1)], shared=True)
        assert result["total"] == a.amount and result["excess"] == 0
        assert [r["status"] for r in result["credits"]] == [
            "credited",
            "declined",
            "replayed",
            "conflict",
        ]
    assert (
        credits(10000, [ref, replace(dispute, amount=4000)], shared=True)["total"]
        == 10000
    )


def test_deadline_does_not_leak_a_later_settlement_into_history():
    start = {"A": "2026-03-07T06:00:00-05:00"}
    late = {"A": "2026-03-08T07:00:01-04:00"}
    at = "2026-03-08T07:00:00-04:00"
    assert (
        outstanding(start, late, "2026-03-08T06:59:59-04:00")[0]["status"] == "pending"
    )
    missed = outstanding(start, late, at)
    assert missed == outstanding(start, {}, at)
    assert missed[0]["status"] == "overdue" and missed[0]["settled"] is None
    assert outstanding(start, late, late["A"])[0]["status"] == "settled-late"
    assert outstanding(start, {"A": at}, at)[0]["status"] == "settled"
    assert outstanding(start, {}, "2026-01-01T00:00:00Z") == []
    with pytest.raises(ValueError):
        outstanding(start, {"A": "2026-01-01T00:00:00Z"}, at)
    with pytest.raises(ValueError):
        outstanding(start, {"B": at}, at)
