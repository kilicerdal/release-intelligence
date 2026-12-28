"""Read-only evidence across studies and an ephemeral manual comparison."""

import json
from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field

from artifacts import sha
from assurance.arena import STORE, STRATEGIES, generate, packet
from assurance.lab.accounting import usage
from assurance.lab.api import access
from assurance.lab.models import MODELS
from assurance.lab.packets import SOURCES, Submission, unique_keys, validate
from assurance.lab.packets import packet as original
from assurance.selection import CATALOG, terms

router = APIRouter(prefix="/arena", dependencies=[Depends(access)])
# Pin a snapshot of all evidence used to prepare the comparison, including timings.
MANIFEST = "f7d1d26177e7ea054020485957977c515ea56c2e429abfaef91b81e0ce5d480a"


def archive():
    manifest = (STORE / "manifest.json").read_bytes()
    if sha(manifest) != MANIFEST:
        raise ValueError("Manifest mismatch")
    evidence = {}
    for path, digest in json.loads(manifest).items():
        data = (STORE.parent / f"{path}.json").read_bytes()
        if sha(data) != digest:
            raise ValueError("Archive drift")
        evidence[path] = json.loads(data)
    return evidence


def describe(grade, payload):
    test = grade["selection"]
    line = payload["numbered_change"].get(str(grade["line"]))
    matches = terms(test, [line]) if line and test in CATALOG else []
    return {**grade, "matches": matches}


def comparison(i, item, failures, grades, risk=None):
    payload = item["payload"]
    return {
        "id": i,
        "prompt": item["prompt"],
        "revision": payload["revision"],
        "lines": list(payload["numbered_change"].values()),
        "available": payload["available"],
        "failures": failures,
        "risk": risk,
        "grades": [describe(g, payload) for g in grades],
    }


def earliest(evidence):
    """Split the v2 rejection bucket without changing any archived credit."""
    samples = []
    for rec in evidence["v2/predictions"]:
        payload = {
            "revision": rec["revision"],
            "available": rec["available"],
            "numbered_change": {str(n): text for n, text in enumerate(rec["lines"], 1)},
        }
        decision = validate(rec["raw"], {"payload": payload})
        status = decision["state"]
        category = status if status in ("Accepted", "Abstained") else "Rejected"
        if category != rec["state"] or decision.get("test") != rec["ai"]:
            raise ValueError("Historical validation drift")
        failures = evidence["v2/oracle"][str(rec["id"])]
        samples.append(
            {
                "failures": failures,
                "grades": [
                    {
                        "method": "rules",
                        "state": "Accepted" if rec["ranked"] else "Abstained",
                        "credited": rec["ranked"] in failures,
                    },
                    {
                        "method": MODELS[0],
                        "state": status,
                        "credited": rec["ai"] in failures,
                    },
                ],
            }
        )
    return samples


def counts(version, rows, method, records=None):
    grades = [next(g for g in row["grades"] if g["method"] == method) for row in rows]
    states = Counter(g["state"] for g in grades)
    credited = sum(g["credited"] for g in grades)
    faults = sum(bool(row["failures"]) for row in rows)
    return {
        "version": version,
        "method": method,
        "trials": len(rows),
        "faults": faults,
        "credited": credited,
        "missed": faults - credited,
        "accepted": states["Accepted"],
        "weak": states["Weak citation"] + states["Invalid citation"],
        "unsupported": states["Unsupported test"],
        "abstained": states["Abstained"],
        "states": states,
        "requests": usage(records, method)["requests"] if records else None,
    }


def report():
    evidence = archive()
    draw = evidence["arena/draw"]
    result = evidence["arena/result"]
    v4 = []
    for record, signed in zip(
        evidence["v4.1/replay"]["original_grades"],
        evidence["v4/protocol"]["input"],
        strict=True,
    ):
        i = record["case"]
        item = original(i)
        if signed != {"id": i, "fingerprint": item["fingerprint"]}:
            raise ValueError("Original study input drift")
        v4.append(
            comparison(
                i, item, evidence["v4/oracle"][str(i)]["failures"], record["grades"]
            )
        )
    fresh = []
    for case, row in zip(generate(draw["seed"]), result["cases"], strict=True):
        item = packet(case)
        if item["payload"]["revision"] != row["revision"]:
            raise ValueError("Case revision mismatch")
        fresh.append(
            comparison(row["id"], item, row["failures"], row["grades"], row["risk"])
        )
    v2 = earliest(evidence)
    history = [counts("v2", v2, method) for method in STRATEGIES[:2]]
    for name, rows, records in [
        ("v4", v4, evidence["v4/predictions"]),
        ("4.2-A", fresh, evidence["arena/answers"]),
    ]:
        history.extend(counts(name, rows, m, records) for m in STRATEGIES)
    return {
        "batches": {"v4": v4, "4.2-A": fresh},
        "timing": result["timing"],
        "history": history,
        "products": SOURCES,
        "protocol": {
            "fingerprint": draw["registered"],
            "registered": evidence["arena/protocol"]["registered_utc"],
            "drawn": draw["drawn_utc"],
            "sealed": evidence["arena/seal"]["sealed_utc"],
            "scored": result["started_utc"],
            "models": draw["digests"],
        },
    }


@router.get("")
def read_report(response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return report()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(409, "Recorded evidence failed verification.") from exc


class Entry(Submission):
    batch: Literal["v4", "4.2-A"]
    case: int = Field(ge=1, le=28)


@router.post("/compare")
async def compare(request: Request, response: Response):
    """Do not persist, echo or pass untrusted text to a model or the test runner."""
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 16384:
            raise HTTPException(413, "Response exceeds the import limit.")
        data.extend(chunk)
    try:
        entry = Entry.model_validate(json.loads(data, object_pairs_hook=unique_keys))
    except (ValueError, RecursionError) as exc:
        raise HTTPException(
            422, "Check the product, case and response format."
        ) from exc
    cases = read_report(response)["batches"][entry.batch]
    if entry.case > len(cases):
        raise HTTPException(422, "Unknown case in this batch.")
    row = cases[entry.case - 1]
    payload = {
        "revision": row["revision"],
        "available": row["available"],
        "numbered_change": {str(n): line for n, line in enumerate(row["lines"], 1)},
    }
    checked = validate(entry.raw, {"payload": payload})
    if checked["state"] not in {"Accepted", "Abstained"}:
        raise HTTPException(422, checked["state"])
    selection = checked.get("test")
    failed = row["failures"].get(selection, []) if selection else None
    return describe(
        {
            "method": entry.product,
            "selection": selection,
            "state": checked["state"],
            "line": checked.get("line"),
            "failed_fields": failed,
            "credited": bool(failed),
        },
        payload,
    )
