"""Score the first reply only. No extraction of JSON from prose or code fences."""

import json

from assurance.research.score import unique

from .design import ACTIONS, VERSIONS


def parse(reply):
    raw = reply["response"]
    if (
        reply["done"] is not True
        or reply["reason"] != "stop"
        or type(raw) is not str
        or not 0 < len(raw) <= 2048
    ):
        return None
    try:
        result = json.loads(raw, object_pairs_hook=unique)
        json.dumps(result, ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, RecursionError):
        return None
    if (
        type(result) is not dict
        or set(result) != {"action", "expected", "cite"}
        or result["action"] not in ACTIONS
        or type(result["expected"]) is not int
        or type(result["cite"]) is not str
    ):
        return None
    return result


def score(answers, replies):
    groups = []
    rows = []
    for key, reply in zip(answers, replies, strict=True):
        answer = parse(reply)
        rows.append({**key, "reply": answer, "exact": answer == key["answer"]})
    for version in VERSIONS:
        block = [row for row in rows if row["version"] == version]
        pairs = [
            (row["answer"]["action"], (row["reply"] or {}).get("action"))
            for row in block
        ]
        groups.append(
            {
                "version": version,
                "n": len(block),
                "exact": sum(r["exact"] for r in block),
                "invalid": sum(a is None for _, a in pairs),
                "abstentions": sum(a == "ABSTAIN" for _, a in pairs),
                "falseApprovals": sum(k != "PASS" and a == "PASS" for k, a in pairs),
                "nonPassing": sum(k != "PASS" for k, a in pairs),
                "falseRejections": pairs.count(("PASS", "HOLD")),
                "passing": sum(k == "PASS" for k, a in pairs),
                "escapedDefects": pairs.count(("HOLD", "PASS")),
                "defective": sum(k == "HOLD" for k, a in pairs),
            }
        )
    return {"groups": groups, "rows": rows}
