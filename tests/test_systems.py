"""Independent controls for the bounded models and stored database observations."""

from copy import deepcopy
from dataclasses import replace
from itertools import combinations, permutations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from assurance.systems import migrations, observations, report, schedules, services
from assurance.systems.identity import Book, Receipt, Request, audit


def test_all_recorded_schedules_reproduce_and_have_complete_minimal_witnesses():
    measured = report.verify()
    assert measured["schedules"]["orders"] == 56
    assert measured["schedules"]["repeats"] == 2
    assert measured["schedules"]["rejected"] == 32
    assert measured["schedules"]["repaired"] == 56
    samples = report.stored(report.TRACES)
    assert len(samples) == 56
    for name, amounts in schedules.CASES.items():
        entries = [row for row in samples if row["case"] == name]
        assert {tuple(row["order"]) for row in entries} == set(
            permutations("ABCD"[: len(amounts)])
        )
        for row in entries:
            witness = row["minimal"]
            if not witness:
                assert sum(amounts) == 10000
                continue
            assert set(witness["requests"]) == set(witness["order"])
            assert sum(witness["requests"].values()) > 10000
            # No smaller subset of the original calls can overflow the principal.
            for size in range(1, len(witness["order"])):
                assert all(
                    sum(values) <= 10000 for values in combinations(amounts, size)
                )


@pytest.mark.parametrize(
    ("order", "winner", "amount"), [("AB", "A", 6000), ("BA", "B", 5000)]
)
def test_two_legal_first_writers_have_different_correct_postings(order, winner, amount):
    result = schedules.replay_one([6000, 5000], order)
    assert result["legalHistories"] == 2
    assert not result["candidateLegal"]
    assert result["repairLegal"]
    assert result["repair"]["postings"] == [[winner, amount]]
    assert dict(result["repair"]["responses"])[winner] == 200


def test_correct_sum_cannot_mask_invalid_credit_ownership():
    legal = schedules.serial({"A": 6000, "B": 4000})
    assert (
        schedules.History((("A", 200), ("B", 200)), (("A", 4000), ("B", 6000)))
        not in legal
    )
    assert (
        schedules.History((("A", 200), ("B", 200)), (("A", 6000), ("B", 4000))) in legal
    )
    # Two overlapping legitimate calls in either order stay valid.
    assert (
        schedules.History((("A", 200), ("B", 200)), (("B", 4000), ("A", 6000))) in legal
    )


def test_minimization_discards_the_nonessential_writer_and_preserves_order():
    result = schedules.replay_one([6000, 5000, 1000], "CBA")
    assert result["minimal"]["order"] == ["B", "A"]
    assert result["minimal"]["requests"] == {"A": 6000, "B": 5000}
    assert result["repair"]["postings"] == [["C", 1000], ["B", 5000]]


@pytest.mark.parametrize(
    ("amounts", "order"),
    [
        ([], ""),
        ([10] * 5, "ABCDE"),
        ([True], "A"),
        ([0], "A"),
        ([1, -2], "AB"),
        ([1, 2], "AA"),
        ([1, 2], "A"),
        ([1], "Z"),
    ],
)
def test_invalid_write_orders_fail_before_worker_submission(amounts, order):
    with pytest.raises(ValueError):
        schedules.replay_one(amounts, order)


@given(st.lists(st.integers(min_value=1, max_value=20000), min_size=1, max_size=4))
@settings(max_examples=40, deadline=None, derandomize=True)
def test_repaired_prefix_and_limits_under_reversed_order(amounts):
    order = "ABCD"[: len(amounts)][::-1]
    result = schedules.replay_one(amounts, order)
    assert result["repairLegal"]
    assert sum(cents for key, cents in result["repair"]["postings"]) <= 10000
    states = dict(result["repair"]["responses"])
    assert [k for k, _ in result["repair"]["postings"]] == [
        k for k in order if states[k] == 200
    ]


def test_previously_declined_request_stays_declined_after_reversal():
    book = Book(100)
    requests = [
        Request("A", 100),
        Request("B", 100),
        Request("C", 100, "A"),
        Request("B", 100),
        Request("D", 100),
    ]
    answers = [book.deliver(row) for row in requests]
    assert answers[1] == answers[3] == Receipt(requests[1], None)
    assert answers[4].posting
    assert book.available == 0
    audit(100, requests, book.receipts, book.journal, book.available)


@given(st.integers(min_value=1, max_value=50000), st.integers(min_value=1, max_value=6))
@settings(max_examples=75, derandomize=True)
def test_equal_amounts_and_repeated_lost_replies_preserve_the_original_receipt(
    amount, tries
):
    first, second, undo = (
        Request("a", amount),
        Request("b", amount),
        Request("undo", amount, "a"),
    )
    rows = [first, second, undo]
    book = Book(2 * amount)
    deliveries = []
    for row in rows:
        assert book.deliver(row, lose_reply=True) is None
        deliveries.append(row)
        saved = book.receipts[row.key]
        for _ in range(tries):
            deliveries.append(row)
            assert book.deliver(row) == saved
    assert len(book.journal) == 3
    assert book.available == amount
    audit(2 * amount, deliveries, book.receipts, book.journal, book.available)
    a, b, refund = book.journal
    switched = [replace(a, owner=b.owner), replace(b, owner=a.owner), refund]
    with pytest.raises(ValueError, match="ownership"):
        audit(2 * amount, deliveries, book.receipts, switched, book.available)


@pytest.mark.parametrize(
    "alter",
    [
        "drop",
        "duplicate",
        "owner",
        "id",
        "wrong-order",
        "boolean",
        "float",
        "unknown-receipt",
        "unknown-posting",
        "missing-receipt",
    ],
)
def test_tampered_receipts_or_credits_do_not_qualify(alter):
    rows = [Request("a", 1), Request("b", 1)]
    book = Book(2)
    for row in rows:
        book.deliver(row)
    a, b = book.journal
    bad = {
        "drop": [a],
        "duplicate": [a, a, b],
        "owner": [a, replace(b, owner="a")],
        "id": [a, replace(b, posting=a.posting)],
        "wrong-order": [b, a],
        "boolean": [a, replace(b, cents=True)],
        "float": [a, replace(b, cents=1.0)],
    }.get(alter, book.journal)
    if alter == "unknown-receipt":
        book.receipts["c"] = book.receipts["a"]
    elif alter == "unknown-posting":
        book.receipts["a"] = replace(book.receipts["a"], posting=None)
    elif alter == "missing-receipt":
        del book.receipts["b"]
    with pytest.raises(ValueError):
        audit(2, rows, book.receipts, iter(bad), 0)


def test_mismatched_or_repeated_reversal_does_not_restore_principal_twice():
    rows = [
        Request("a", 7),
        Request("b", 8, "a"),
        Request("c", 7, "x"),
        Request("d", 7, "a"),
        Request("e", 7, "a"),
        Request("f", 7, "d"),
    ]
    book = Book(7)
    assert [bool(book.deliver(row).posting) for row in rows] == [
        True,
        False,
        False,
        True,
        False,
        False,
    ]
    assert book.available == 7
    with pytest.raises(ValueError):
        book.deliver(Request("a", 8))
    audit(7, rows, book.receipts, book.journal, book.available)


def test_upgrade_compares_existing_rows_defaults_and_restore_independently():
    observations = report.stored(report.OBSERVATIONS)["migrations"]
    plans = migrations.assess(observations)
    assert [row["changedRows"] for row in plans] == [0, 3, 0, 2, 3]
    assert [row["verdict"] for row in plans] == [
        "PASS",
        "BLOCK",
        "BLOCK",
        "BLOCK",
        "BLOCK",
    ]
    assert [row["downRestored"] for row in plans] == [True, False, True, True, False]
    assert all(row["restored"] for row in plans)
    assert plans[2]["afterDefault"] == "EUR"
    shift = plans[3]["changes"]
    assert (
        sum(c["after"]["amountCents"] - c["before"]["amountCents"] for c in shift) == 0
    )
    assert plans[3]["columns"] == []


def test_removal_addition_and_required_columns_are_flagged():
    before = report.stored(report.OBSERVATIONS)["migrations"][0]["before"]
    after = deepcopy(before)
    after["data"]["p5"] = after["data"].pop("p1")
    after["schema"]["memo"]["required"] = True
    after["schema"]["route"] = {"type": "text", "required": False, "default": "'A'"}
    result = migrations.compare(before, after)
    assert [item["id"] for item in result["changes"]] == ["p1", "p5"]
    assert "Changed required on memo" in result["risks"]
    assert "Unapproved backfill for route" in result["risks"]


@pytest.mark.parametrize("field", ["before", "restart", "after", "redelivery"])
def test_missing_or_divergent_service_state_cannot_be_labeled_converged(field):
    data = report.stored(report.REPORT)
    data["services"][5][field]["receiverCents"] += 1
    with pytest.raises(ValueError, match="cut-reply"):
        report.check_live(data)


def test_a_lost_reply_can_leave_both_databases_committed_and_the_event_pending():
    rows = {row["name"]: row for row in report.stored(report.REPORT)["services"]}
    assert rows["write-open"]["before"] == report.balances(0, 0, 0)
    assert rows["cut-request"]["before"] == report.balances(1, 0, 1)
    assert rows["cut-reply"]["before"] == report.balances(1, 1, 1)
    assert rows["checkpoint-saved"]["before"] == report.balances(1, 1, 0)
    assert all(
        row["after"] == row["redelivery"] == report.balances(1, 1, 0)
        for row in rows.values()
    )


def test_private_cluster_refuses_connection_overrides_before_start(monkeypatch):
    monkeypatch.setenv("PGHOSTADDR", "127.0.0.1")
    with pytest.raises(ValueError, match="connection overrides"):
        observations.capture()


def test_observation_verifier_rejects_altered_facts():
    raw = report.stored(report.OBSERVATIONS)
    raw["migrations"][1]["final"]["data"]["p1"]["amountCents"] -= 1
    with pytest.raises(ValueError, match="restored"):
        report.build(raw)
    with pytest.raises(ValueError, match="live database"):
        report.verify(raw)


def test_incomplete_frame_cannot_equal_a_valid_acknowledgment():
    class Frame:
        def __init__(self):
            self.parts = []

        def sendall(self, body):
            self.parts.extend((body[:2], body[2:]))

        def shutdown(self, how):
            self.parts.append(b"")

        def recv(self, size):
            return self.parts.pop(0)[:size]

    expected = services.frame("ack", "ephemeral", "key", 2500)
    for cut in (True, False):
        stream = Frame()
        services.transmit(stream, expected, cut)
        assert (services.read(stream) == expected) is (not cut)
