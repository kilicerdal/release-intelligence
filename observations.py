"""Only normalized route templates and per-test resource numbers leave the observer."""

import io
import json
import re
import zipfile
from collections import defaultdict
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict, Field

SETTLE = "POST /accounts/{id}/payments/{payment}/settle"
ACCOUNT = "GET /accounts/{id}"
PAY = "POST /accounts/{id}/payments"
ROUTES = {SETTLE, ACCOUNT, PAY, "POST /accounts"}


def evidence_object(raw):
    """One interpretation of run metadata and every observed request."""

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Ambiguous evidence field")
        return result

    def invalid(_):
        raise ValueError("Non-finite evidence number")

    try:
        data = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Malformed evidence object") from None
    if not isinstance(data, dict) or not data:
        raise ValueError("Expected an evidence object")
    return data


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    route: str
    status: int = Field(ge=100, le=599)
    target: int = Field(ge=1)
    timeout: bool
    lines: list[int]


def observation(targets, method, url, status, headers):
    parsed = urlsplit(str(url))
    path = parsed.path.removeprefix("/api/bank")
    route = method + " " + re.sub(r"/accounts/[^/]+", "/accounts/{id}", path)
    route = re.sub(r"/payments/[^/]+", "/payments/{payment}", route)
    if route not in ROUTES:
        raise ValueError("Unrecognized test route")
    return Call(
        route=route,
        status=status,
        target=targets.setdefault(path, len(targets) + 1),
        timeout=parse_qs(parsed.query).get("timeout") == ["true"],
        lines=[int(i) for i in headers.get("x-ri-lines", "").split(",") if i],
    ).model_dump()


def network(blob):
    targets = {}
    calls = []
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for file in archive.namelist():
            if not file.endswith(".network"):
                continue
            for line in archive.read(file).splitlines():
                item = evidence_object(line)["snapshot"]
                req, res = item["request"], item["response"]
                if (
                    not urlsplit(req["url"]).path.startswith("/api/bank/accounts")
                    or not res["status"]
                ):
                    continue
                headers = {h["name"].lower(): h["value"] for h in res["headers"]}
                calls.append(
                    observation(
                        targets, req["method"], req["url"], res["status"], headers
                    )
                )
    return calls


def matches(key, calls):
    if key == "SET-102":
        return any(c["status"] == 409 for c in calls)
    if key == "SET-101":
        return any(c["status"] == 200 and not c["timeout"] for c in calls)
    if key in {"SET-104", "SET-103"}:
        # Successful replays and retries after a lost confirmation are different sequences.
        history = defaultdict(list)
        for c in calls:
            events = history[c["target"]]
            if (c["status"], c["timeout"]) == (200, False) and (
                (504, True) if key == "SET-104" else (200, False)
            ) in events:
                return True
            events.append((c["status"], c["timeout"]))
        return False
    return bool(calls)
