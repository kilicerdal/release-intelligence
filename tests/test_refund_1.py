"""Generated from synthetic refund case 1. Run with pytest."""

import os

from assurance.rollout import Order, serve


def test_refund_1():
    order = Order(1, 10000, (6000, 5000), True)
    responses, posted = serve(order, os.environ.get("RI_RELEASE", "repair"))
    assert all(type(value) is int for value in (*responses, *posted))
    assert list(responses) == [200, 409]
    assert list(posted) == [6000]
    assert sum(posted) <= order.original
