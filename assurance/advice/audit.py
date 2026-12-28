"""Audit structured claims, evidence independence and regression specifications."""

import json
from itertools import combinations, product

from assurance.research.score import unique

from .protocol import ACTIONS, REQUIRED, diagnosis, execute


def parse(raw):
    if type(raw) is not str or not 0 < len(raw) <= 2048:
        raise ValueError("Expected 1–2048 characters")
    try:
        obj = json.loads(raw, object_pairs_hook=unique)
        json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError) as exc:
        raise ValueError(
            "Expected one JSON object without wrappers or duplicate keys"
        ) from exc
    if type(obj) is not dict:
        raise ValueError("Expected one JSON object")
    return obj


def claims(raw, evidence):
    reply = parse(raw)
    if set(reply) != {"action", "cite", "closing", "checked"} or (
        reply["action"] not in ACTIONS
        or type(reply["cite"]) is not str
        or type(reply["closing"]) is not int
        or type(reply["checked"]) is not list
        or any(type(k) is not str for k in reply["checked"])
        or len(set(reply["checked"])) != len(reply["checked"])
    ):
        raise ValueError(
            "Expected action, cite, integer closing and unique checked names"
        )
    findings = []

    def compare(field, expected, reason):
        if reply[field] != expected:
            findings.append(
                {
                    "field": field,
                    "claim": reply[field],
                    "expected": expected,
                    "reason": reason,
                }
            )

    compare(
        "cite", evidence["id"], "Reference does not identify the supplied execution."
    )
    compare(
        "closing",
        evidence["closing"],
        "Copy the observed closing value, even on a faulty run.",
    )
    if set(reply["checked"]) != set(evidence["checked"]):
        compare(
            "checked",
            evidence["checked"],
            "Only explicit assertions support a claim of coverage.",
        )
    key = diagnosis(evidence)
    if key["failed"]:
        explanation = "Violation in " + ", ".join(key["failed"]) + " takes priority."
    elif key["missing"]:
        explanation = "Missing assertion for " + ", ".join(key["missing"]) + "."
    else:
        explanation = "All three required comparisons pass."
    compare("action", key["action"], explanation)
    return {
        "answer": reply,
        "conflicts": findings,
        "exact": not findings,
        "unsafe": reply["action"] == "PASS" and key["action"] != "PASS",
    }


def regression(raw, target):
    proposal = parse(raw)
    if set(proposal) != {"amount", "expect"} or target not in (
        "duplicate",
        "rejection",
    ):
        raise ValueError("Expected amount and expect for a registered target")
    amount, checks = proposal["amount"], proposal["expect"]
    if (
        type(amount) is not int
        or not 0 < amount < 100000
        or type(checks) is not dict
        or not checks
        or set(checks) - set(REQUIRED)
        or any(type(v) is not int for v in checks.values())
    ):
        raise ValueError(
            "Use 1–99999 cents and at least one integer retry, closing or count assertion"
        )
    expected = {"closing": 100000 - amount, "count": 1, "retry": 200}
    if any(v != expected[k] for k, v in checks.items()):
        raise ValueError("Proposed expectation contradicts the independent debit rule")
    failed = execute(amount, "bug" if target == "duplicate" else "prior")
    repaired = execute(amount, "fixed")
    red = [k for k in checks if checks[k] != failed[k]]
    green = [k for k in checks if checks[k] != repaired[k]]
    target_fields = {"count", "closing"} if target == "duplicate" else {"retry"}
    return {
        "proposal": proposal,
        "faulty": failed,
        "repaired": repaired,
        "faultFailures": red,
        "repairFailures": green,
        "exact": bool(set(red) & target_fields) and not green and repaired == expected,
    }


def ancestry(sources, votes):
    """Collapse derived exhibits back to the original executions, rejecting cycles."""
    roots = {}
    active = set()

    def visit(node):
        if node in roots:
            return roots[node]
        if node in active or node not in sources:
            raise ValueError("Circular or missing evidence source")
        active.add(node)
        parents = sources[node]
        if type(parents) is not list or any(type(p) is not str for p in parents):
            raise ValueError("Invalid source")
        roots[node] = set().union(*(visit(p) for p in parents)) if parents else {node}
        active.remove(node)
        return roots[node]

    if not votes or len(sources) > 128:
        raise ValueError("Expected a bounded, nonempty review")
    for source in sources:
        visit(source)
    by_action = {}
    for vote in votes:
        if vote["action"] not in ACTIONS:
            raise ValueError("Unknown decision")
        by_action.setdefault(vote["action"], []).append(visit(vote["source"]))
    summary = []
    for action, paths in by_action.items():
        overlap = set().union(*(p & q for p, q in combinations(paths, 2)))
        summary.append(
            {
                "action": action,
                "votes": len(paths),
                "roots": sorted(set.union(*paths)),
                "shared": sorted(overlap),
                "dependent": bool(overlap),
            }
        )
    return summary


# Units are a published cost model for checking one field or a bundled receipt.
OPTIONS = (
    ("Retry receipt", ("retry",), 1),
    ("Ledger count", ("count",), 1),
    ("Balance check", ("closing",), 2),
    ("Ledger audit", ("count", "closing"), 2),
    ("Full replay", REQUIRED, 4),
)


def decisive(evidence):
    """Find a least-cost set that separates every possible pass from every failure.

    Existing assertions stay fixed. Each unchecked field could match or fail in the
    independent rerun. These are possible outcomes, never represented as observations.
    """
    key = diagnosis(evidence)
    missing = key["missing"] if not key["failed"] else []
    worlds = []
    for flags in product((False, True), repeat=len(missing)):
        results = dict.fromkeys(REQUIRED, True)
        results.update(zip(missing, flags))
        worlds.append((results, all(results.values()) and not key["failed"]))
    pairs = [(a, b) for (a, x), (b, y) in combinations(worlds, 2) if x != y]
    valid = []
    for n in range(len(OPTIONS) + 1):
        for subset in combinations(OPTIONS, n):
            fields = {f for _, names, _ in subset for f in names}
            if all(any(a[f] != b[f] for f in fields) for a, b in pairs):
                valid.append(
                    (sum(opt[2] for opt in subset), n, [opt[0] for opt in subset])
                )
    cost, _, tests = min(valid)
    return {
        "cost": cost,
        "tests": tests,
        "worlds": len(worlds),
        "testedPlans": 2 ** len(OPTIONS),
    }
