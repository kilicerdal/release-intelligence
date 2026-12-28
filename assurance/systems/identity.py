"""Immutable request identity, successful posting ownership and reversal accounting."""

from dataclasses import asdict, dataclass, replace


@dataclass(frozen=True)
class Request:
    key: str
    cents: int
    reverses: str | None = None

    def __post_init__(self):
        if (
            type(self.key) is not str
            or not self.key.strip()
            or type(self.cents) is not int
            or self.cents <= 0
            or (
                self.reverses is not None
                and (
                    type(self.reverses) is not str
                    or not self.reverses.strip()
                    or self.reverses == self.key
                )
            )
        ):
            raise ValueError("Invalid request identity or amount")


@dataclass(frozen=True)
class Posting:
    posting: str
    owner: str
    cents: int


@dataclass(frozen=True)
class Receipt:
    request: Request
    posting: str | None


class Book:
    def __init__(self, principal):
        if type(principal) is not int or principal < 0:
            raise ValueError("Invalid principal")
        self.principal = principal
        self.available = principal
        self.receipts = {}
        self.journal = []
        self.reversed = set()

    def deliver(self, request, *, lose_reply=False):
        if request.key in self.receipts:
            receipt = self.receipts[request.key]
            if receipt.request != request:
                raise ValueError("Request key reused with a different payload")
        else:
            delta = request.cents
            allowed = delta <= self.available
            if original := request.reverses:
                previous = self.receipts.get(original)
                allowed = bool(
                    previous
                    and previous.posting
                    and previous.request.reverses is None
                    and previous.request.cents == delta
                    and original not in self.reversed
                )
                if allowed:
                    self.reversed.add(original)
                delta = -delta
            posting = None
            if allowed:
                posting = f"entry-{len(self.journal) + 1}"
                self.journal.append(Posting(posting, request.key, delta))
                self.available -= delta
            receipt = Receipt(request, posting)
            self.receipts[request.key] = receipt
        return None if lose_reply else receipt


def audit(principal, requests, receipts, journal, remaining):
    """Independently reconstruct permitted outcomes from delivery order."""
    if type(principal) is not int or principal < 0 or type(remaining) is not int:
        raise ValueError("Invalid balance")
    seen = {}
    active = {}
    expected = []
    keys = set()
    for row in requests:
        if row.key in seen:
            if seen[row.key] != row:
                raise ValueError("Conflicting delivery")
            continue
        seen[row.key] = row
        receipt = receipts.get(row.key)
        if not receipt or receipt.request != row:
            raise ValueError("Missing or altered receipt")
        if row.reverses is None:
            approve = sum(active.values()) + row.cents <= principal
            if approve:
                active[row.key] = row.cents
        else:
            approve = active.get(row.reverses) == row.cents
            if approve:
                del active[row.reverses]
        if not approve:
            if receipt.posting is not None:
                raise ValueError("Declined request received a posting")
            continue
        if (
            type(receipt.posting) is not str
            or not receipt.posting.strip()
            or receipt.posting in keys
        ):
            raise ValueError("Missing or reused posting ID")
        keys.add(receipt.posting)
        expected.append(
            Posting(
                receipt.posting,
                row.key,
                row.cents if row.reverses is None else -row.cents,
            )
        )
    if set(seen) != set(receipts):
        raise ValueError("Unexpected receipt")
    journal = list(journal)
    if journal != expected or any(type(p.cents) is not int for p in journal):
        raise ValueError("Incorrect posting ownership, order or amount")
    if remaining != principal - sum(active.values()):
        raise ValueError("Incorrect remaining balance")


def exercise():
    principal = 5000
    first = Request("r-1", 2500)
    second = Request("r-2", 2500)
    reverse = Request("undo-1", 2500, "r-1")
    again = Request("undo-2", 2500, "r-1")
    rows = [first, first, second, second, reverse, reverse, again]
    book = Book(principal)
    first_try = book.deliver(first, lose_reply=True)
    original = book.receipts[first.key]
    answers = [book.deliver(row) for row in rows[1:]]
    if (
        first_try is not None
        or answers[0] != original
        or answers[1] != answers[2]
        or answers[3] != answers[4]
        or answers[5].posting is not None
    ):
        raise ValueError("Incorrect retry or reversal")

    def check(items):
        audit(principal, rows, book.receipts, items, book.available)

    check(book.journal)
    a, b, undo = book.journal
    scenarios = [
        {
            "name": "Equal credits",
            "status": "Accepted",
            "detail": "Two $25 refunds have distinct request and posting IDs.",
        },
        {
            "name": "Lost response",
            "status": "Accepted",
            "detail": "Retry returned the first receipt without a new posting.",
        },
        {
            "name": "Reversal retry",
            "status": "Accepted",
            "detail": "One reversal restored $25. A second reversal ID was declined.",
        },
    ]
    mutations = {
        "Equal amounts, swapped owners": [
            replace(a, owner=b.owner),
            replace(b, owner=a.owner),
            undo,
        ],
        "Missing accepted posting": [b, undo],
        "Duplicate posting": [a, a, b, undo],
        "Duplicate ID": [a, replace(b, posting=a.posting), undo],
        "Wrong reversal": [a, b, replace(undo, cents=-2501)],
    }
    for name, bad in mutations.items():
        try:
            check(bad)
        except ValueError as fault:
            scenarios.append({"name": name, "status": "Rejected", "detail": str(fault)})
        else:
            raise ValueError(f"Identity mutation survived: {name}")
    try:
        book.deliver(Request(first.key, 2400))
    except ValueError as fault:
        scenarios.append(
            {"name": "Conflicting retry", "status": "Rejected", "detail": str(fault)}
        )
    else:
        raise ValueError("Accepted inconsistent retry")
    check(book.journal)
    return {
        "scenarios": scenarios,
        "journal": [asdict(item) for item in book.journal],
        "remainingCents": book.available,
        "deliveries": len(rows),
        "receipts": [asdict(item) for item in book.receipts.values()],
    }
