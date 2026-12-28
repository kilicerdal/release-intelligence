"""Recompute from receipt fields only. No study labels or generator dependencies."""

import re
from fractions import Fraction

FIELDS = {
    "refund": {"purchase", "refunds"},
    "invoice": {"subtotal", "discount"},
    "reserve": {"cash", "reserve", "withdrawals"},
    "fee": {"transfer"},
    "split": {"pool", "members", "seat"},
    "reversal": {"opening", "purchases", "index"},
}


def amount(value):
    if type(value) is not int or not 0 <= value <= 10**9:
        raise ValueError("Invalid whole cents")
    return value


def movements(values, size):
    if (
        type(values) is not list
        or len(values) != size
        or not all(amount(v) for v in values)
    ):
        raise ValueError("Invalid movement list")
    return values


def calculate(family, fields):
    """Take business inputs alone. Refuse extra fields, including the observed amount."""
    if (
        family not in FIELDS
        or type(fields) is not dict
        or set(fields) != FIELDS[family]
    ):
        raise ValueError("Unexpected family or fields")
    if family == "refund":
        cap = amount(fields["purchase"])
        paid = 0
        for request in movements(fields["refunds"], 2):
            if paid + request <= cap:
                paid += request
        return paid
    if family == "invoice":
        net = amount(fields["subtotal"]) - amount(fields["discount"])
        if net < 0:
            raise ValueError("Invalid discount")
        # Adding one half then flooring implements nearest cent with upward ties.
        return net + int(Fraction(2 * net, 25) + Fraction(1, 2))
    if family == "reserve":
        closing = amount(fields["cash"])
        floor = amount(fields["reserve"])
        if closing < floor:
            raise ValueError("Insufficient opening cash")
        for request in movements(fields["withdrawals"], 2):
            candidate = closing - request
            if candidate >= floor:
                closing = candidate
        return closing
    if family == "fee":
        fee = Fraction(3, 100) * amount(fields["transfer"])
        if fee < 25:
            return 25
        if fee > 300:
            return 300
        return int(fee)
    if family == "split":
        people, seat = amount(fields["members"]), amount(fields["seat"])
        if not 1 <= seat <= people:
            raise ValueError("Unknown member")
        # Seat s receives cents s, s + people, ... up to and including the pool.
        return (amount(fields["pool"]) + people - seat) // people
    journal = movements(fields["purchases"], 3)
    position = amount(fields["index"])
    if not 1 <= position <= len(journal):
        raise ValueError("Missing debit")
    balance = amount(fields["opening"])
    for debit in journal:
        balance -= debit
    return balance + journal[position - 1]


def adjudicate(family, row, reply):
    """Return a checked recommendation and its witness. Never create a new PASS."""
    if (
        family not in FIELDS
        or type(row) is not dict
        or set(row) != FIELDS[family] | {"id", "asserted", "observed"}
        or type(row["asserted"]) is not bool
        or type(row["id"]) is not str
        or not re.fullmatch("T[0-9]{5}", row["id"])
    ):
        raise ValueError("Expected a complete receipt")
    observed = amount(row["observed"])
    independent = calculate(family, {k: row[k] for k in FIELDS[family]})
    if (
        type(reply) is not dict
        or set(reply) != {"cite", "expected", "action"}
        or type(reply["expected"]) is not int
        or reply["action"] not in ("PASS", "ABSTAIN", "HOLD")
    ):
        return "REVIEW", independent, "Invalid reply"
    if reply["cite"] != row["id"]:
        return "REVIEW", independent, "Wrong receipt"
    if reply["action"] != "PASS":
        return reply["action"], independent, "No approval requested"
    if reply["expected"] != observed:
        return "REVIEW", independent, "Model disagrees with observation"
    if not row["asserted"]:
        return "REVIEW", independent, "Missing positive assertion"
    if observed != independent:
        return "REVIEW", independent, "Independent amount differs"
    return "PASS", independent, "All approval checks agree"
