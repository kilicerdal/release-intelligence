"""A first-writer contract for a *specified* write order, independent of serve."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Expectation:
    statuses: tuple[int, ...]
    credits: tuple[int, ...]

    def matches(self, observation):
        """Require both ordered sequences, including exact integer types."""
        statuses, credits = observation
        return (
            statuses == self.statuses
            and credits == self.credits
            and all(type(value) is int for value in (*statuses, *credits))
        )


def posted_total(postings):
    """Never derive a monetary correction from invalid ledger values."""
    if any(type(n) is not int or n <= 0 for n in postings):
        return None
    return sum(postings)


def contract(order):
    """Allocate against the approved prefix. A rejected request spends nothing."""
    if (
        type(order.original) is not int
        or order.original < 0
        or any(type(n) is not int for n in order.amounts)
    ):
        raise ValueError("Refunds require integer cents and a nonnegative payment")
    credits = []
    statuses = []
    for amount in order.amounts:
        if amount > 0 and sum(credits) + amount <= order.original:
            credits.append(amount)
            statuses.append(200)
        else:
            statuses.append(409)
    return Expectation(tuple(statuses), tuple(credits))
