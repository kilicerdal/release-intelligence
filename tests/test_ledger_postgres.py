"""Live transaction boundary checks using a disposable schema on the private DB."""

import pytest
from psycopg.errors import CheckViolation

from analysis_engine import connect
from assurance.ledger.postgres import Request, fixture, post, seed, session, snapshot


def test_ledger_writes_are_atomic_when_the_receipt_is_rejected():
    with fixture() as (_, db):
        seed(db, "wallet")
        db.execute("ALTER TABLE debits ADD CHECK (minor<2000)")
        # The account UPDATE precedes the INSERT. This failed INSERT must undo both.
        with pytest.raises(CheckViolation):
            post(db, Request("wallet", amount=2500))
        assert snapshot(db, "wallet") == {"tokens": [], "balance": 100000}
        assert post(db, Request("wallet", amount=1900)) == "posted"
        assert snapshot(db, "wallet") == {"tokens": ["P17"], "balance": 98100}


def test_stable_key_is_scoped_to_the_account_and_binds_the_amount():
    with fixture() as (namespace, db):
        for name in ("first", "second"):
            seed(db, name)
            assert post(db, Request(name, amount=100000)) == "posted"
        with session(namespace) as independent:
            assert (
                post(independent, Request("first", attempt=4, amount=100000))
                == "replayed"
            )
            assert post(independent, Request("first", amount=99999)) == "conflict"
            assert post(independent, Request("first", transfer="P18")) == "declined"
            assert post(independent, Request("missing")) == "invalid"
            assert snapshot(independent, "first") == {"tokens": ["P17"], "balance": 0}
            assert snapshot(independent, "second") == {"tokens": ["P17"], "balance": 0}


def test_schema_is_dropped_after_errors_and_commit_boundary_is_enforced():
    with (
        pytest.raises(ValueError, match="top-level transaction"),
        fixture() as (namespace, db),
        db.transaction(),
    ):
        post(db, Request("wallet"))
    with connect() as db:
        assert db.execute("SELECT to_regnamespace(%s)", (namespace,)).fetchone() == (
            None,
        )
