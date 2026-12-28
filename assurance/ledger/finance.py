"""Independent statement, settlement date and exact-money controls for the lab."""

import csv
import re
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parents[2] / "evaluation/ledger"
SCALE = {"USD": 2, "JPY": 0, "KWD": 3}


def read_book(path):
    with path.open(newline="", encoding="utf-8") as handle:
        rows = []
        for entry in csv.DictReader(handle):
            day = date.fromisoformat(entry["day"])
            currency = entry["currency"]
            name = entry["transfer"]
            amount = int(entry["minor"])
            if currency not in SCALE or amount <= 0 or not name:
                raise ValueError("Invalid statement row")
            rows.append((day.isoformat(), name, currency, amount))
        return rows


def reconcile(book, statement, day):
    def ledger(rows):
        totals = Counter()
        posted = []
        for when, name, currency, minor in rows:
            if when == day:
                totals[currency] += minor
                posted.append((name, currency, minor))
        return totals, Counter(posted)

    def difference(delta):
        return [
            {"transfer": name, "currency": currency, "minor": minor, "count": count}
            for (name, currency, minor), count in sorted(delta.items())
        ]

    expected_total, expected = ledger(book)
    actual_total, actual = ledger(statement)
    return {
        "day": day,
        "book": dict(expected_total),
        "statement": dict(actual_total),
        "rows": expected.total(),
        "received": actual.total(),
        "totalsMatch": expected_total == actual_total,
        "matched": actual == expected,
        "missing": difference(expected - actual),
        "extra": difference(actual - expected),
    }


def statements():
    book = read_book(DATA / "book.csv")
    statement = read_book(DATA / "statement.csv")
    day = "2026-06-16"
    return {
        "break": reconcile(book, statement, day),
        "reordered": reconcile(book, reversed(book), day),
        "next": reconcile(book, statement, "2026-06-17"),
    }


NY = ZoneInfo("America/New_York")
CLOSURES = frozenset({date(2026, 7, 3), date(2026, 12, 25), date(2027, 1, 1)})


def settlement_day(stamp, *, zone=NY, cutoff=time(17), holidays=CLOSURES):
    """Use local business time. The cutoff is exclusive. Roll forward until open."""
    if stamp.utcoffset() is None:
        raise ValueError("Use an offset-aware instant")
    local = stamp.astimezone(zone)
    day = local.date() + timedelta(days=local.time() >= cutoff)
    while day.weekday() >= 5 or day in holidays:
        day += timedelta(days=1)
    return day


# Independent date expectations include boundary instants and both autumn folds.
DATES = (
    ("Before close", "2026-06-16T20:59:59Z", "2026-06-16"),
    ("At close", "2026-06-16T21:00:00Z", "2026-06-17"),
    ("Before midnight", "2026-06-17T03:59:59Z", "2026-06-17"),
    ("Midnight", "2026-06-17T04:00:00Z", "2026-06-17"),
    ("Friday close", "2026-06-19T21:00:00Z", "2026-06-22"),
    ("Holiday weekend", "2026-07-02T21:00:00Z", "2026-07-06"),
    ("Spring · before jump", "2026-03-08T06:59:59Z", "2026-03-09"),
    ("Spring · after jump", "2026-03-08T07:00:00Z", "2026-03-09"),
    ("Spring · Monday close", "2026-03-09T21:00:00Z", "2026-03-10"),
    ("Autumn · first 01:30", "2026-11-01T05:30:00Z", "2026-11-02"),
    ("Autumn · second 01:30", "2026-11-01T06:30:00Z", "2026-11-02"),
    ("Autumn · before close", "2026-11-02T21:59:59Z", "2026-11-02"),
    ("Autumn · at close", "2026-11-02T22:00:00Z", "2026-11-03"),
    ("Year end", "2026-12-31T22:00:00Z", "2027-01-04"),
)


def calendar():
    rows = []
    for name, stamp, expected in DATES:
        instant = datetime.fromisoformat(stamp)
        day = settlement_day(instant).isoformat()
        if day != expected:
            raise ValueError(f"{name} settled on {day}, expected {expected}")
        rows.append(
            {
                "name": name,
                "instant": stamp,
                "local": instant.astimezone(NY).isoformat(),
                "day": day,
                "fixed": settlement_day(instant, zone=UTC, cutoff=time(22)).isoformat(),
            }
        )
    return rows


def decimal_value(raw):
    if not isinstance(raw, str) or not re.fullmatch(
        r"[0-9]{1,15}(?:[.][0-9]{1,12})?", raw
    ):
        raise ValueError("Use a positive decimal string")
    value = Decimal(raw)
    if value <= 0:
        raise ValueError("Positive value required")
    return value


def convert(raw, source, target, rate):
    """Reject extra source precision. Round once, at the destination scale."""
    if source not in SCALE or target not in SCALE:
        raise ValueError("Unsupported currency")
    amount, fx = decimal_value(raw), decimal_value(rate)
    if -amount.as_tuple().exponent > SCALE[source]:
        raise ValueError("Excess source precision")
    if source == target and fx != 1:
        raise ValueError("Same-currency rate must be one")
    with localcontext() as ctx:
        ctx.prec = 60
        return str(
            (amount * fx).quantize(
                Decimal(1).scaleb(-SCALE[target]), rounding=ROUND_HALF_EVEN
            )
        )


VECTORS = (
    ("Even tie", "1.00", "USD", "JPY", "150.5", "150", "151"),
    ("Odd tie", "1.00", "USD", "JPY", "151.5", "152", "152"),
    ("Three decimals", "12.50", "USD", "KWD", "0.307", "3.838", "3.84"),
    ("Double rounding", "1.00", "USD", "JPY", "150.501", "151", "150"),
    ("Quote drift", "25.00", "USD", "JPY", "150", "3750", "3775"),
    ("Fractional yen", "100.5", "JPY", "USD", "0.007", None, "0.70"),
    ("Extra cent digit", "1.005", "USD", "KWD", "0.3", None, "0.302"),
    ("Fils to cents", "1.250", "KWD", "USD", "3.24", "4.05", "4.05"),
)


def conversions():
    rows = []
    for name, raw, source, target, rate, expected, receipt in VECTORS:
        try:
            value = convert(raw, source, target, rate)
        except ValueError:
            if expected is not None:
                raise
            value = None
        if value != expected:
            raise ValueError(f"Wrong result for {name}")
        rows.append(
            {
                "name": name,
                "input": raw,
                "source": source,
                "target": target,
                "rate": rate,
                "expected": value,
                "receipt": receipt,
                "passed": value == receipt,
            }
        )
    return rows
