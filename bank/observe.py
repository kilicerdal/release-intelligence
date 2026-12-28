"""Capture executed settlement lines only for explicitly instrumented test calls."""

import sys

from fastapi import HTTPException

from .settlement import settle


def observed_settle(wallet, transfer, timeout, response):
    if sys.gettrace() is not None:
        raise RuntimeError("Line capture cannot run alongside another Python tracer")
    hits = set()

    def record(frame, event, _):
        if frame.f_code is settle.__code__:
            if event == "line":
                hits.add(frame.f_lineno)
            return record
        return None

    headers = response.headers
    sys.settrace(record)
    try:
        return settle(wallet, transfer, timeout)
    except HTTPException as exc:
        exc.headers = dict(exc.headers or {})
        headers = exc.headers
        raise
    finally:
        sys.settrace(None)
        headers["x-ri-lines"] = ",".join(map(str, sorted(hits)))
