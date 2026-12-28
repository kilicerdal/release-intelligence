"""Interpret the original collector's sealed records without making new calls."""

import json

from assurance.lab.models import MODELS
from assurance.lab.packets import packet, unique_keys
from assurance.study import Pick


def attempts(record):
    # infer skips I/O when no digest is available. Its elapsed time still exists.
    # Each item in attempts records a failed request before the final request.
    return 1 + len(record["attempts"]) if record.get("digest") else 0


def usage(rows, method):
    direct = method in MODELS
    if method == "rules":
        records = []
    else:
        records = [
            row[method if direct else MODELS[1]]
            for row in rows
            if (method != "selective" or row["asked"])
        ]
    sent = [r for r in records if attempts(r)]
    return {
        "trials": len(rows),
        "requests": sum(map(attempts, sent)) if direct else 0,
        "retries": sum(attempts(r) - 1 for r in sent) if direct else 0,
        "reused": sum("raw" in r for r in records) if not direct else 0,
        "timed_trials": len(sent) if direct else 0,
    }


def grade(row, name, failures):
    """Separate citation eligibility from the outcome of the catalog replay.

    Call only on read_seal output. A rejected test is never promoted. Its
    outcome is looked up only for a valid in-catalog selection on this packet.
    """
    record = row[name]
    state = record["state"]
    test = record.get("test")
    line = record.get("line")
    if state in {"Weak citation", "Unsupported test"}:
        pick = Pick.model_validate(
            json.loads(record["raw"], object_pairs_hook=unique_keys)
        )
        payload = packet(row["id"])["payload"]
        if pick.revision != payload["revision"] or (
            pick.test in payload["available"]
        ) != (state == "Weak citation"):
            raise ValueError("Unverified suggestion")
        test, line = pick.test, pick.line
    eligible = state == "Accepted"
    if eligible:
        citation = "Supported" if line else "Priority only"
    elif state == "Weak citation":
        citation = "Rejected"
    else:
        citation = "Unscored"
    return {
        "method": name,
        "selection": test,
        "line": line,
        "citation": citation,
        "state": state,
        "failed_fields": failures.get(test, [])
        if eligible or state == "Weak citation"
        else None,
        "credited": eligible and test in failures,
    }
