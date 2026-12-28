"""Independent posting, refund, authorization and settlement checks. All money is synthetic."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from itertools import permutations
from threading import Barrier, Event, Lock

from .common import Check, cents, check


@dataclass(frozen=True)
class RefundCase:
    original: int = 10000
    requests: tuple[int, int] = (6000, 5000)
    first: int = 0

    def __post_init__(self):
        cents(self.original)
        if (
            type(self.first) is not int
            or self.first not in (0, 1)
            or len(self.requests) != 2
        ):
            raise ValueError("Schedule two requests with a known first writer")
        for request in self.requests:
            cents(request)


def legal_histories(case: RefundCase) -> list[dict]:
    """Compute the two sequential explanations independently of the concurrent code."""
    histories = []
    for order in permutations((0, 1)):
        remaining = case.original
        responses = [409, 409]
        for i in order:
            if remaining >= case.requests[i]:
                remaining -= case.requests[i]
                responses[i] = 200
        histories.append(
            {
                "order": list(order),
                "responses": responses,
                "refunded_cents": case.original - remaining,
            }
        )
    return histories


def refund(case: RefundCase, *, atomic: bool) -> dict:
    """Two real threads read concurrently. Gate writes to replay one precise schedule."""
    both_read = Barrier(2, timeout=5)
    first_done = Event()
    mutex = Lock()
    journal = []
    reads = [None, None]

    def attempt(i):
        request = case.requests[i]
        with mutex:
            observed = case.original - sum(journal)
            reads[i] = {
                "worker": i,
                "available_cents": observed,
                "requested_cents": request,
            }
        both_read.wait()
        if i != case.first and not first_done.wait(timeout=5):
            raise TimeoutError("First refund did not finish")
        with mutex:
            budget = case.original - sum(journal) if atomic else observed
            status = 409
            if request <= budget:
                journal.append(request)
                status = 200
            result = {
                "worker": i,
                "checked_cents": budget,
                "response": status,
                "posted_cents": sum(journal),
            }
        if i == case.first:
            first_done.set()
        return result

    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="refund") as pool:
        results = list(pool.map(attempt, (0, 1)))
    responses = [row["response"] for row in results]
    total = sum(journal)
    writes = [results[case.first], results[1 - case.first]]
    return {
        "responses": responses,
        "refunded_cents": total,
        "trace": {"parallel_reads": reads, "writes_in_order": writes},
        "serializable": any(
            h["responses"] == responses and h["refunded_cents"] == total
            for h in legal_histories(case)
        ),
    }


@dataclass(frozen=True)
class Instruction:
    movement: str
    payer: str
    payee: str
    currency: str
    amount: int

    def __post_init__(self):
        cents(self.amount)
        if self.payer == self.payee or not all(
            (self.payer, self.payee, self.movement, self.currency)
        ):
            raise ValueError(
                "Each payment needs an ID, currency and two distinct accounts"
            )


@dataclass(frozen=True)
class Entry:
    movement: str
    account: str
    currency: str
    delta: int

    def __post_init__(self):
        cents(abs(self.delta))
        if type(self.delta) is not int or not all(
            (self.account, self.movement, self.currency)
        ):
            raise ValueError("Use an identified account and a signed integer posting")


def audit_postings(instructions: list[Instruction], entries: list[Entry]) -> dict:
    """Reconcile each pair with its instruction, including absent and unsolicited movements."""
    source = {item.movement: item for item in instructions}
    if len(source) != len(instructions) or not source:
        raise ValueError("Require individually identified instructions")
    grouped = defaultdict(list)
    for row in entries:
        grouped[row.movement].append(row)
    errors = []
    for key in sorted(set(grouped) | set(source)):
        instruction = source.get(key)
        rows = grouped[key]
        reasons = []
        by_currency = Counter()
        for row in rows:
            by_currency[row.currency] += row.delta
        if len(rows) != 2 or any(by_currency.values()) or len(by_currency) != 1:
            reasons.append("unbalanced")
        if not instruction:
            reasons.append("unexpected-movement")
        else:
            expected = [
                Entry(
                    key, instruction.payer, instruction.currency, -instruction.amount
                ),
                Entry(key, instruction.payee, instruction.currency, instruction.amount),
            ]
            if expected[0] not in rows:
                reasons.append("wrong-or-missing-debit")
            if expected[1] not in rows:
                reasons.append("wrong-or-missing-credit")
        if reasons:
            errors.append({"movement": key, "reasons": reasons})
    return {
        "matched": not errors,
        "exceptions": errors,
        "entries": [asdict(e) for e in entries],
    }


def instant(raw: str) -> datetime:
    value = datetime.fromisoformat(raw)
    if value.utcoffset() is None:
        raise ValueError("Offset required for a business timestamp")
    return value


def capture(authorized: str, expires: str, at: str, *, strict: bool):
    start, end, attempted = map(instant, (authorized, expires, at))
    if start >= end:
        raise ValueError("Invalid authorization lifetime")
    accepted = attempted >= start and (attempted < end if strict else attempted <= end)
    return 200 if accepted else 409


@dataclass(frozen=True)
class Credit:
    reference: str
    source: str
    amount: int

    def __post_init__(self):
        cents(self.amount)
        if self.source not in ("refund", "chargeback") or not self.reference:
            raise ValueError("Invalid adjustment")


def credits(paid: int, commands: list[Credit], *, shared: bool) -> dict:
    """A provisional chargeback consumes the same cap as an ordinary refund."""
    cents(paid)
    seen = {}
    used = Counter()
    outcomes = []
    for item in commands:
        key = "shared" if shared else item.source
        if item.reference in seen:
            status = "replayed" if item == seen[item.reference] else "conflict"
        elif used[key] + item.amount > paid:
            status = "declined"
        else:
            status = "credited"
            seen[item.reference] = item
            used[key] += item.amount
        outcomes.append(
            {
                "reference": item.reference,
                "source": item.source,
                "amount": item.amount,
                "status": status,
            }
        )
    return {
        "credits": outcomes,
        "total": used.total(),
        "excess": max(0, used.total() - paid),
    }


def outstanding(
    opened: dict[str, str], settled: dict[str, str], as_of: str, hours: int = 24
):
    """As-of reconciliation. A later settlement can never clear an earlier snapshot."""
    if type(hours) is not int or hours <= 0 or not opened or set(settled) - set(opened):
        raise ValueError("Expected an existing payment and a positive deadline")
    now = instant(as_of)
    result = []
    for key, raw in sorted(opened.items()):
        start = instant(raw)
        paid = instant(settled[key]) if key in settled else None
        if paid and paid < start:
            raise ValueError("Settlement before initiation")
        if now < start:
            continue
        due = start + timedelta(hours=hours)
        if paid and paid <= now:
            status = "settled" if paid <= due else "settled-late"
        else:
            status = "overdue" if now >= due else "pending"
        result.append(
            {
                "id": key,
                "due": due.isoformat(),
                "status": status,
                "settled": paid.isoformat() if paid and paid <= now else None,
            }
        )
    return result


def checks(case: RefundCase, faulty: dict, protected: dict) -> list[Check]:
    exact_split = refund(RefundCase(requests=(6000, 4000)), atomic=True)
    instructions = [
        Instruction("P1", "merchant", "customer-A", "USD", 6000),
        Instruction("P2", "merchant", "customer-B", "USD", 6000),
    ]
    postings = [
        Entry("P1", "merchant", "USD", -6000),
        Entry("P1", "customer-A", "USD", 6000),
        Entry("P2", "merchant", "USD", -6000),
        Entry("P2", "customer-B", "USD", 6000),
    ]
    orphaned = audit_postings(instructions, [postings[0], postings[3]])
    swapped = audit_postings(
        instructions,
        [
            postings[0],
            Entry("P1", "customer-B", "USD", 6000),
            postings[2],
            Entry("P2", "customer-A", "USD", 6000),
        ],
    )
    paired = audit_postings(instructions, postings)
    start, end = "2026-01-19T09:00:00Z", "2026-01-19T09:15:00Z"
    captures = [
        {
            "at": stamp,
            "expected": expected,
            "candidate": capture(start, end, stamp, strict=False),
            "repair": capture(start, end, stamp, strict=True),
        }
        for stamp, expected in (
            ("2026-01-19T08:59:59Z", 409),
            (start, 200),
            ("2026-01-19T09:14:59.999999Z", 200),
            ("2026-01-19T04:15:00-05:00", 409),
            ("2026-01-19T09:15:00.000001Z", 409),
        )
    ]
    ref = Credit("R1", "refund", 6000)
    dispute = Credit("D1", "chargeback", 5000)
    orders = [
        credits(10000, [a, b, a], shared=shared)
        for shared in (False, True)
        for a, b in ((ref, dispute), (dispute, ref))
    ]
    within = credits(10000, [ref, Credit("D2", "chargeback", 4000)], shared=True)
    opened = {"P1": start, "P2": end}
    as_of = "2026-01-20T09:00:00Z"
    late = {"P1": "2026-01-20T09:01:00Z"}
    overdue = outstanding(opened, late, as_of)
    on_time = outstanding(opened, {"P1": as_of}, as_of)
    return [
        check(
            "refund-race",
            "Two refunds, one remaining balance",
            "Both workers approved against the same $100.00. They refunded $110.00.",
            "An atomic recheck accepts $60.00 and declines $50.00. A $60.00 and $40.00 split still succeeds.",
            faulty["refunded_cents"] > case.original and not faulty["serializable"],
            protected["serializable"]
            and protected["responses"] == [200, 409]
            and protected["refunded_cents"] == 6000
            and exact_split["responses"] == [200, 200]
            and exact_split["refunded_cents"] == 10000,
            original_cents=case.original,
            requested_cents=list(case.requests),
            refunded_cents=faulty["refunded_cents"],
            repaired_cents=protected["refunded_cents"],
            responses=faulty["responses"],
            repaired_responses=protected["responses"],
            trace=faulty["trace"],
            repaired_trace=protected["trace"],
            allowed=legal_histories(case),
            exact_split=exact_split,
        ),
        check(
            "double-entry",
            "A zero sum hid missing entries",
            "A debit from one transfer and a credit from another offset globally.",
            "Both movements reconcile when each has its own two postings.",
            sum(e["delta"] for e in orphaned["entries"]) == 0
            and len(orphaned["exceptions"]) == 2
            and all("unbalanced" in e["reasons"] for e in orphaned["exceptions"]),
            paired["matched"],
            candidate=orphaned,
            repair=paired,
        ),
        check(
            "beneficiary",
            "Two equal credits went to the wrong people",
            "Each transfer balanced. Neither credit matched its beneficiary.",
            "Match movement, currency, amount and account against the instruction.",
            len(swapped["exceptions"]) == 2
            and all(
                e["reasons"] == ["wrong-or-missing-credit"]
                for e in swapped["exceptions"]
            ),
            paired["matched"],
            instructions=[asdict(i) for i in instructions],
            candidate=swapped,
            repair=paired,
        ),
        check(
            "authorization",
            "Capture at expiry",
            "The processor accepted a capture exactly at the exclusive cutoff.",
            "The corrected interval includes authorization and excludes expiry.",
            any(row["candidate"] != row["expected"] for row in captures),
            all(row["repair"] == row["expected"] for row in captures),
            authorized=start,
            expires=end,
            attempts=captures,
        ),
        check(
            "chargeback",
            "A chargeback crossed a refund",
            "Two independent budgets allowed $110.00 of credits on a $100.00 purchase.",
            "A shared ceiling prevents excess in either order and accepts an exact split.",
            all(row["excess"] == 1000 for row in orders[:2]),
            all(
                [i["status"] for i in row["credits"]]
                == ["credited", "declined", "replayed"]
                for row in orders[2:]
            )
            and within["total"] == 10000,
            payment_cents=10000,
            candidate=orders[:2],
            repair=orders[2:],
            exact_split=within,
        ),
        check(
            "settlement",
            "A missed settlement deadline",
            "P1 was unresolved at 24 hours. A later posting hid the missed deadline.",
            "P1 settles at the deadline. P2 remains inside its window.",
            [item["status"] for item in overdue] == ["overdue", "pending"],
            [item["status"] for item in on_time] == ["settled", "pending"],
            opened=opened,
            as_of=as_of,
            candidate=overdue,
            repair=on_time,
            later=outstanding(opened, late, "2026-01-20T09:02:00Z"),
        ),
    ]
