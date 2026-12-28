"""Reconstruct the first harmful posting and distinguish it from the later symptom."""

from datetime import datetime

from .rollout import AMOUNT, OPENING, TRANSFER

CUSTOMER_HOLD = 96_000
RELEASES = (
    ("R731", "08:42:00", "PR 201 · Retry after timeout"),
    ("R732", "09:04:00", "PR 202 · New debit key"),
    ("R733", "09:06:00", "PR 203 · Receipt layout"),
)


def seconds(at):
    stamp = datetime.strptime(at, "%H:%M:%S")
    return stamp.hour * 3600 + stamp.minute * 60 + stamp.second


def incident(matrix):
    combined = next(row for row in matrix if row["retry"] and row["scoped"])
    observed = combined["timeout"]["trace"]
    corrected = combined["repair"]["trace"]
    if len(observed) != 2 or len(corrected) != 2:
        raise ValueError("The timed-out payment requires two deliveries")

    actual = safe = OPENING
    events = []

    def record(at, label, detail):
        events.append(
            {
                "time": at,
                "name": label,
                "detail": detail,
                "actual": actual,
                "safe": safe,
                "gap": safe - actual,
            }
        )

    record("09:05:00", "Opening balance", "No outstanding holds.")
    for n, (delivery, control) in enumerate(zip(observed, corrected, strict=True)):
        actual -= AMOUNT if delivery["result"] == "posted" else 0
        safe -= AMOUNT if control["result"] == "posted" else 0
        if n == 0:
            record(
                "09:05:02",
                "First debit",
                f"{delivery['token']} posted. The client did not receive confirmation.",
            )
        else:
            record(
                "09:05:12",
                "Automatic retry",
                f"{delivery['token']} {delivery['result']} for the same transfer, {TRANSFER}.",
            )
    blocked = actual < CUSTOMER_HOLD <= safe
    record(
        "09:06:34",
        "Card authorization",
        "Declined for insufficient funds. The control approves the same request."
        if blocked
        else "No difference in the authorization decision.",
    )
    # This is a decision probe. No separate card settlement is booked on either path.
    actual += max(0, safe - actual)
    record("09:11:12", "Reversal", "A compensating credit removes the extra debit.")
    record("17:00:00", "Close", "Both balances match the statement.")
    divergence = next((e for e in events if e["gap"]), None)
    if divergence is None:
        raise ValueError("No divergent posting to attribute")
    release = max(
        (row for row in RELEASES if row[1] <= divergence["time"]),
        key=lambda row: row[1],
    )
    restored = next(
        e for e in events if e["time"] > divergence["time"] and e["gap"] == 0
    )
    return {
        "date": "2026-06-16",
        "zone": "America/New_York",
        "releases": [{"build": b, "time": t, "change": c} for b, t, c in RELEASES],
        "events": events,
        "culprit": release[0],
        "start": divergence["time"],
        "seconds": seconds(restored["time"]) - seconds(divergence["time"]),
        "hold": CUSTOMER_HOLD,
        "declined": blocked,
        "closingMatch": actual == safe,
    }
