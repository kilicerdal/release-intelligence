"""Reproduce the offline report and challenge each independent release gate."""

from datetime import UTC, date, datetime, time

import pytest

from assurance.ledger.finance import (
    calendar,
    conversions,
    convert,
    read_book,
    reconcile,
    settlement_day,
    statements,
)
from assurance.ledger.incident import incident
from assurance.ledger.postgres import ensure_local
from assurance.ledger.report import stored, verify
from assurance.ledger.rollout import (
    combinations,
    encode,
    read,
    release_gate,
    send,
    token,
)


def test_report_replays_offline_and_rejects_drift_in_live_observations():
    report = stored()
    verify(report)
    report["database"]["protected"]["waiting"] = 3
    with pytest.raises(ValueError, match="concurrency"):
        verify(report)


def test_report_rejects_drift_in_calculated_evidence_and_source_fingerprint():
    for key in ("sourceSha256", "incident", "calendar", "conversions", "builds"):
        report = stored()
        report[key] = None
        with pytest.raises(ValueError, match="recorded data"):
            verify(report)


@pytest.mark.parametrize(
    "target",
    [
        "host=example.invalid",
        "host=/tmp,example.invalid",
        "host=/tmp hostaddr=127.0.0.1",
    ],
)
def test_local_drill_refuses_network_targets_before_opening_a_socket(
    monkeypatch, target
):
    monkeypatch.setenv("RI_DATABASE_URL", target + " dbname=postgres user=reviewer")
    with pytest.raises(ValueError, match="Unix socket"):
        ensure_local()


def test_two_green_changes_interact_only_with_both_flags_enabled_and_a_lost_reply():
    rows = release_gate()
    assert len({(r["build"], r["retry"], r["scoped"]) for r in rows}) == 16
    failures = [r for r in rows if not r["observation"]["passed"]]
    assert [(r["build"], r["retry"], r["scoped"]) for r in failures] == [
        ("Combined", True, True)
    ]
    assert failures[0]["observation"]["balance"] == 95000
    assert send(True, "v2", lost_reply=False)["balance"] == 97500
    repaired = send(True, "v2", lost_reply=True, stable=True)
    assert [t["result"] for t in repaired["trace"]] == ["posted", "replayed"]
    with pytest.raises(ValueError, match="version"):
        token("P17", "v9", 2)


def test_control_would_approve_the_request_during_the_six_minute_gap():
    case = incident(combinations())
    decline = case["events"][3]
    assert decline["actual"] < case["hold"] <= decline["safe"]
    assert [e["gap"] for e in case["events"]] == [0, 0, 2500, 2500, 0, 0]
    assert case["culprit"] == "R732"
    assert case["seconds"] == 360
    assert case["start"] < case["releases"][-1]["time"] < decline["time"]
    assert case["closingMatch"] and case["declined"]


def test_clean_incident_has_no_culprit():
    matrix = combinations()
    combined = next(r for r in matrix if r["scoped"] and r["retry"])
    combined["timeout"] = combined["repair"]
    with pytest.raises(ValueError, match="No divergent posting"):
        incident(matrix)


def test_reader_compatibility_rejects_contradictory_dual_writes():
    row = encode("dual")
    assert read(row, "v1") == read(row, "v2") == 2500
    row["amount"]["minor"] = 2501
    assert read(row, "v2") is None
    assert read(encode("nested"), "v1") is None
    assert read(encode("legacy"), "v2") == 2500
    assert read({**encode("dual"), "currency": "JPY"}, "v2") is None
    assert read({**encode("legacy"), "cents": True}, "v1") is None
    with pytest.raises(ValueError, match="reader"):
        read(row, "unknown")


def test_equal_totals_cannot_mask_repeated_or_missing_rows():
    cases = statements()
    broken = cases["break"]
    assert broken["totalsMatch"] and not broken["matched"]
    assert broken["rows"] == broken["received"] == 4
    assert broken["missing"] == [
        {"transfer": "P18", "currency": "USD", "minor": 2500, "count": 1}
    ]
    assert broken["extra"] == [
        {"transfer": "P17", "currency": "USD", "minor": 2500, "count": 1}
    ]
    assert cases["reordered"]["matched"] and cases["next"]["matched"]


def test_statement_multiplicity_currency_day_and_amount_are_independent():
    day = "2026-06-16"
    row = (day, "P", "USD", 2500)
    wrong = [
        (day, "P", "JPY", 2500),
        (day, "P", "USD", 2501),
        ("2026-06-17", "P", "USD", 2500),
    ]
    for substitute in wrong:
        result = reconcile([row], [substitute], day)
        assert not result["matched"] and not result["totalsMatch"]
    assert reconcile([row], [row] * 4, day)["extra"][0]["count"] == 3


def test_invalid_book_row_is_not_silently_dropped(tmp_path):
    path = tmp_path / "book.csv"
    path.write_text("day,transfer,currency,minor\n2026-01-01,P17,USD,-100\n")
    with pytest.raises(ValueError, match="Invalid statement"):
        read_book(path)


def test_local_cutoff_is_exclusive_with_configurable_holiday_calendar():
    before = datetime(2026, 7, 2, 20, 59, 59, 999999, tzinfo=UTC)
    at_close = datetime(2026, 7, 2, 21, tzinfo=UTC)
    assert settlement_day(before) == date(2026, 7, 2)
    assert settlement_day(at_close) == date(2026, 7, 6)
    assert settlement_day(at_close, holidays=set()) == date(2026, 7, 3)
    assert settlement_day(at_close, zone=UTC, cutoff=time(22)) == date(2026, 7, 2)
    with pytest.raises(ValueError, match="offset-aware"):
        settlement_day(datetime(2026, 7, 3))


def test_spring_gap_and_two_folds_are_distinct_absolute_instants():
    rows = calendar()
    jump = [r["local"] for r in rows if r["instant"].startswith("2026-03-08")]
    assert jump == ["2026-03-08T01:59:59-05:00", "2026-03-08T03:00:00-04:00"]
    repeat = [r for r in rows if r["instant"].startswith("2026-11-01")]
    assert len(repeat) == 2
    assert repeat[0]["local"][:-6] == repeat[1]["local"][:-6]
    assert repeat[0]["local"] != repeat[1]["local"]
    assert repeat[0]["day"] == repeat[1]["day"] == "2026-11-02"
    assert {r["name"] for r in rows if r["day"] != r["fixed"]} == {
        "At close",
        "Friday close",
        "Holiday weekend",
        "Spring · Monday close",
    }


@pytest.mark.parametrize(
    "amount,source,target,rate",
    [
        ("1.001", "USD", "JPY", "1"),
        ("10.0", "JPY", "USD", "1"),
        ("1.0000", "KWD", "USD", "1"),
        ("10", "XYZ", "USD", "1"),
        ("10", "USD", "USD", "2"),
        ("-10", "USD", "JPY", "1"),
        ("NaN", "USD", "JPY", "1"),
        ("1e3", "USD", "JPY", "1"),
        (0.1, "USD", "JPY", "1"),
        ("1", "USD", "JPY", "0"),
    ],
)
def test_money_fails_closed_for_invalid_source_precision_or_rate(
    amount, source, target, rate
):
    with pytest.raises(ValueError):
        convert(amount, source, target, rate)


def test_fx_rounds_once_at_the_destination_and_preserves_original_quote():
    assert convert("1.00", "USD", "JPY", "150.5") == "150"
    assert convert("1.00", "USD", "JPY", "151.5") == "152"
    assert convert("1.00", "USD", "JPY", "150.501") == "151"
    assert convert("12.50", "USD", "KWD", "0.307") == "3.838"
    assert convert("1", "USD", "USD", "1") == "1.00"
    case = next(row for row in conversions() if row["name"] == "Quote drift")
    assert case["expected"] == "3750" and case["receipt"] == "3775"
    assert not case["passed"]
