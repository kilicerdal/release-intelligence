"""Aggregate comparable reruns, isolate failure signatures and score review needs."""

import itertools
from collections import defaultdict

METRICS = (
    ("Repeated failures", 15, 45, "failures"),
    ("Breaking changes", 10, 30, "contract"),
    ("Intermittent tests", 10, 10, "stability"),
    ("Incomplete checks", 15, 15, "stability"),
)


def classify(outcomes):
    """Count transitions only across consecutive conclusive attempts."""
    if any(v not in ("pass", "fail", "skip", "error") for v in outcomes):
        raise ValueError("Unknown outcome")
    passed = outcomes.count("pass")
    failed = outcomes.count("fail")
    missing = len(outcomes) - passed - failed
    if passed and failed:
        label = "Intermittent"
    elif passed + failed < 2 or missing:
        label = "Insufficient"
    elif failed:
        label = "Failed"
    else:
        label = "Passed"
    flips = sum({a, b} == {"pass", "fail"} for a, b in itertools.pairwise(outcomes))
    return {
        "label": label,
        "passes": passed,
        "failures": failed,
        "missing": missing,
        "switches": flips,
    }


def stability(rows):
    """Never merge reruns across commits, environments, or parametrized tests."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Supply a nonempty list of attempts")
    grouped = defaultdict(dict)
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "revision",
            "environment",
            "test",
            "attempt",
            "outcome",
        }:
            raise ValueError(
                "Each attempt needs revision, environment, test, attempt and outcome"
            )
        identity = (row["revision"], row["environment"], row["test"])
        if not all(isinstance(k, str) and k.strip() for k in identity):
            raise ValueError("Each identity field must be a nonempty string")
        n = row["attempt"]
        if type(n) is not int or n < 1 or n in grouped[identity]:
            raise ValueError("Attempts must be unique positive integers in each group")
        grouped[identity][n] = row["outcome"]
    output = []
    for (revision, environment, test), group in sorted(grouped.items()):
        if max(group) != len(group):
            raise ValueError("Attempts must start at one and be contiguous")
        outcomes = [group[k] for k in sorted(group)]
        output.append(
            {
                "revision": revision,
                "environment": environment,
                "test": test,
                "outcomes": outcomes,
                **classify(outcomes),
            }
        )
    return output


def risk(rows, changes):
    """A capped prioritization index anchored to a pinned reference contract."""
    counts = [
        sum(t["label"] == "Failed" for t in rows),
        sum(c["kind"] == "Breaking" for c in changes),
        sum(t["label"] == "Intermittent" for t in rows),
        sum(t["label"] == "Insufficient" or bool(t["missing"]) for t in rows)
        + sum(c["kind"] == "Review" for c in changes)
        + int(not rows),
    ]
    factors = [
        {
            "name": name,
            "count": count,
            "weight": weight,
            "limit": cap,
            "points": min(cap, count * weight),
            "view": view,
        }
        for (name, weight, cap, view), count in zip(METRICS, counts, strict=True)
    ]
    return {"total": sum(f["points"] for f in factors), "factors": factors}


def symptom(run):
    actual = run["actual"]
    expected = run["expected"]
    fields = sorted(
        name
        for name, expected_value in expected.items()
        if actual.get(name) != expected_value
    )
    if not fields:
        return None
    # Group only identical assertion sets with the same direction of effect.
    if (
        fields == ["balance", "debits"]
        and actual["debits"] > expected["debits"]
        and actual["balance"] < expected["balance"]
    ):
        kind = "duplicate"
    elif (
        fields == ["state", "statuses"]
        and actual["statuses"][-1] == 409
        and expected["statuses"][-1] == 200
    ):
        kind = "rejected"
    elif fields == ["visible"] and not actual["visible"]:
        kind = "late"
    else:
        kind = "other"
    return kind, tuple(fields)


ADVICE = {
    "duplicate": (
        "Repeated debit",
        "An attempt-specific key could post an existing payment again.",
        "Compare posting keys after a lost confirmation. Retry with a stable payment ID and assert both count and balance.",
    ),
    "rejected": (
        "Valid retry refused",
        "The funds check may precede the lookup for an existing debit.",
        "Retry $500.01 after the debit posts. Check for HTTP 200 with one debit before and after moving the lookup.",
    ),
    "late": (
        "Receipt not yet visible",
        "The read deadline may expire before the receipt arrives.",
        "Compare the same arrival schedule at 40 ms and 80 ms. Check the receipt independently of settlement.",
    ),
    "other": (
        "Assertion mismatch",
        "This signature has no dedicated explanation.",
        "Inspect the first divergence and repeat the failing assertion in isolation.",
    ),
}


def clusters(tests):
    groups = defaultdict(list)
    for row in tests:
        for i, run in enumerate(row["runs"], 1):
            key = symptom(run)
            if key:
                groups[key].append({"test": row["id"], "attempt": i})
    result = []
    for (kind, fields), members in groups.items():
        title, hypothesis, action = ADVICE[kind]
        result.append(
            {
                "signature": kind + "-" + "-".join(fields),
                "name": title,
                "fields": list(fields),
                "hypothesis": hypothesis,
                "experiment": action,
                "members": members,
                "tests": list(dict.fromkeys(x["test"] for x in members)),
            }
        )
    return sorted(result, key=lambda g: (-len(g["members"]), g["signature"]))
