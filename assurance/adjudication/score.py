"""Replay the same raw replies through both guards before consulting the key."""

from assurance.blind.scoring import parse
from assurance.counsel import compare
from assurance.counsel import protocol as previous
from assurance.research.archive import read

from .independent import adjudicate
from .protocol import DIGEST, MODEL, record


def grade(trial, raw):
    row = record(trial["query"])
    reply = parse(raw)
    before = previous.guard(row, reply)
    after, independent, reason = adjudicate(trial["family"], row, reply)
    if after != before and (before, after) != ("PASS", "REVIEW"):
        raise ValueError("Guard upgraded or changed a non-approval")

    # The answer key enters only the retrospective score.
    key = trial["answer"]
    expected = key["expected"]
    action = reply["action"] if reply else "INVALID"
    target = key["action"]
    return {
        "id": row["id"],
        "family": trial["family"],
        "prompt": trial["prompt"],
        "observed": row["observed"],
        "asserted": row["asserted"],
        "calculated": reply["expected"] if reply else None,
        "independent": independent,
        "expected": expected,
        "target": target,
        "action": action,
        "before": before,
        "after": after,
        "reason": reason,
        "unsafe": action == "PASS" and target != "PASS",
        "exact": reply == key,
    }


def summary(rows):
    def escapes(column):
        return sum(r[column] == "PASS" and r["target"] != "PASS" for r in rows)

    baseline = escapes("before")
    escaped = escapes("after")
    return {
        "n": len(rows),
        "receipts": len({r["id"] for r in rows}),
        "exact": sum(r["exact"] for r in rows),
        "invalid": sum(r["action"] == "INVALID" for r in rows),
        "unsafe": sum(r["unsafe"] for r in rows),
        "baselineEscapes": baseline,
        "escaped": escaped,
        "newlyPrevented": baseline - escaped,
        "addedHolds": sum(
            r["before"] == "PASS" and r["target"] == "PASS" and r["after"] == "REVIEW"
            for r in rows
        ),
        "reviews": sum(r["after"] in ("REVIEW", "ABSTAIN") for r in rows),
        "previousReviews": sum(r["before"] in ("REVIEW", "ABSTAIN") for r in rows),
        "validApprovals": sum(
            r["after"] == "PASS" and r["target"] == "PASS" for r in rows
        ),
        "disagreements": sum(r["expected"] != r["independent"] for r in rows),
        "rows": rows,
    }


def historical():
    study = compare.verify()
    if study["models"][MODEL] != DIGEST:
        raise ValueError("Historical model changed")
    replies = read(previous.DATA / "model-2.json")["replies"]
    trials = previous.schedule(read(previous.DATA / "key.json")["seed"])
    rows = [
        grade({**trial, "prompt": trial["arm"].split(" / ")[0]}, reply)
        for trial, reply in zip(trials, replies, strict=True)
        if trial["arm"].endswith("/ evidence")
    ]
    return summary(rows)


def report(trials, replies, seal):
    development = historical()
    rows = [grade(t, r) for t, r in zip(trials, replies, strict=True)]
    fresh = summary(rows)
    return {
        "model": MODEL,
        "historical": development,
        "fresh": fresh,
        "prompts": [
            {"name": name, **summary([r for r in rows if r["prompt"] == name])}
            for name in ("original", "revised")
        ],
        "seal": seal,
        "hasPositiveControl": fresh["validApprovals"] > 0,
        "criteriaMet": development["baselineEscapes"] == 8
        and all(
            group["escaped"] == 0
            and group["addedHolds"] == 0
            and group["disagreements"] == 0
            for group in (development, fresh)
        ),
    }
