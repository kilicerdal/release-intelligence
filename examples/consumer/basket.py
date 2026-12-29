"""Synthetic store. All amounts are nonnegative whole cents."""


def tax(cents):
    """Charge 10 percent with half-cent ties rounded up."""
    return cents // 10 + int(cents % 10 >= 5)
