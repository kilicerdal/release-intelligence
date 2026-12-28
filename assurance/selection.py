"""Transparent test selection. Priorities are advisory and cannot waive checks."""

import re
from collections import Counter

CATALOG = {
    "timeout": (
        "Lost confirmation",
        "SET-104",
        ("attempt", "key", "idempotency", "timeout"),
    ),
    "high": (
        "High-value retry",
        "SET-104",
        ("balance", "authorization", "reconcile", "remaining"),
    ),
    "exact": (
        "Exact balance",
        "SET-105",
        ("boundary", "inclusive", "balance", "equality"),
    ),
    "funds": (
        "Insufficient funds",
        "SET-102",
        ("limit", "funds", "overdraft", "reject"),
    ),
    "replay": ("Completed replay", "SET-103", ("settled", "replay", "finalized")),
    "normal": ("Confirmed debit", "SET-101", ("fee", "amount", "rounding")),
    "repeat": ("Two lost responses", "SET-104", ("repeat", "second", "third")),
}
CRITICAL = {"SET-104", "SET-105"}
ORDER = list(CATALOG)


def terms(name, lines):
    words = set(re.findall(r"[a-z]+", " ".join(lines).lower()))
    return sorted(words.intersection(CATALOG[name][2]))


def plan(lines, costs, budget_ms, slots, completed=(), required=None, available=None):
    available = set(CATALOG if available is None else available)
    required = set(CATALOG if required is None else required)
    remaining = budget_ms
    output = []
    chosen = []
    coverage = Counter(CATALOG[n][1] for n in completed)
    pending = required - set(completed)
    while pending:

        def priority(name):
            _, key, _ = CATALOG[name]
            return (
                -len(terms(name, lines)),
                key not in CRITICAL,
                coverage[key],
                costs.get(name, 10**9),
                name,
            )

        name = min(pending, key=priority)
        pending.remove(name)
        title, key, _ = CATALOG[name]
        hits = terms(name, lines)
        cost = costs.get(name)
        reason = "Changed " + ", ".join(hits) if hits else "No matching change term"
        reason += " · critical" if key in CRITICAL else " · high"
        if coverage[key]:
            reason += " · related assertion covered"
        if name not in available:
            status = "Unavailable"
        elif cost is None:
            status = "Runtime unknown"
        elif len(chosen) >= slots:
            status = "Slot limit"
        elif cost > remaining:
            status = "Over budget"
        else:
            status = "Selected"
            remaining -= cost
            chosen.append(name)
            coverage[key] += 1
        output.append(
            {
                "id": name,
                "title": title,
                "requirement": key,
                "reason": reason,
                "cost": cost,
                "status": status,
            }
        )
    return {
        "selected": chosen,
        "spent": budget_ms - remaining,
        "options": output,
        "completed": sorted(completed),
        "open_critical": [
            item["id"]
            for item in output
            if item["status"] != "Selected" and item["requirement"] in CRITICAL
        ],
    }
