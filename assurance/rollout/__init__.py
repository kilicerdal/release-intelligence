"""Paired local refund traffic, cumulative canaries and customer recovery.

The reference executes one request at a time. The candidate takes two snapshots
before writing. The repair checks again at write time. No shared bank state.
"""

from collections import Counter
from dataclasses import dataclass

from .oracle import contract, posted_total
from .policy import violation, wave_action

STAGES = (1, 5, 10, 25, 50, 100)
VERSIONS = ("stable", "candidate", "repair")
GRAPH = {
    "checkout": ["payments", "receipts"],
    "payments": ["refunds"],
    "refunds": ["ledger"],
    "receipts": ["ledger"],
    "ledger": [],
}


@dataclass(frozen=True)
class Order:
    number: int
    original: int
    amounts: tuple[int, ...]
    concurrent: bool

    @property
    def cohort(self):
        return "Concurrent partial refunds" if self.concurrent else "Sequential refunds"


def traffic():
    for i in range(1, 10001):
        if (i - 240) % 1000 == 0:
            yield Order(i, 10000, (6000, 5000), True)
        else:
            first = (i * 47) % 9900 + 1
            # Some requests are expected to be declined, in both versions.
            yield Order(i, 10000, (first, 10000 - first + i % 2), False)


def serve(order, version):
    if version not in VERSIONS:
        raise ValueError("Unknown release")
    remaining = order.original
    replies, postings = [], []
    for requested in order.amounts:
        visible = (
            order.original if version == "candidate" and order.concurrent else remaining
        )
        accepted = 0 < requested <= visible
        replies.append(200 if accepted else 409)
        if accepted:
            postings.append(requested)
            remaining -= requested
    return tuple(replies), tuple(postings)


def paths(graph, root, blocked):
    """Enumerate each impact path once, including cycles and unknown services."""
    if len(graph) > 100 or any(
        not isinstance(edges, list) or len(edges) > 100 for edges in graph.values()
    ):
        raise ValueError("Dependency graph too large")
    findings = []
    pending = [(root,)]
    budget = 2000
    while pending:
        path = pending.pop()
        budget -= 1
        if budget < 0:
            raise ValueError("Dependency traversal limit reached")
        name = path[-1]
        if name in path[:-1]:
            issue = "cycle"
        elif name not in graph:
            issue = "unknown"
        else:
            if name in blocked:
                findings.append({"issue": "blocked", "path": list(path)})
            pending.extend(
                path + (dep,) for dep in sorted(set(graph[name]), reverse=True)
            )
            continue
        findings.append({"issue": issue, "path": list(path)})
    return findings


def reconcile(accounts, journal):
    """Return residuals per order. Reject foreign or duplicate recovery postings."""
    if any(
        type(number) is not int or number < 1 or type(amount) is not int or amount < 0
        for number, amount in accounts.items()
    ):
        raise ValueError("Invalid recovery account")
    seen = set()
    totals = Counter()
    for item in journal:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            raise ValueError("Invalid recovery posting")
        key, number, amount = item
        if (
            type(key) is not str
            or not key
            or key != key.strip()
            or not key.isprintable()
            or key in seen
            or type(number) is not int
            or number not in accounts
            or type(amount) is not int
            or amount <= 0
        ):
            raise ValueError("Invalid recovery posting")
        seen.add(key)
        totals[number] += amount
    return {
        k: amount - totals[k] for k, amount in accounts.items() if amount != totals[k]
    }


def recover(accounts, journal):
    """Resume a partial remediation. Compensation is simulated, never sent."""
    result = list(journal)
    residual = reconcile(accounts, result)
    if any(n < 0 for n in residual.values()):
        raise ValueError("Over-correction needs review")
    used = {key for key, _, _ in result}
    for number, remaining in sorted(residual.items()):
        reference = f"restore-{number}"
        attempt = 1
        while reference in used:
            attempt += 1
            reference = f"restore-{number}-{attempt}"
        used.add(reference)
        result.append((reference, number, remaining))
    if reconcile(accounts, result):
        raise ValueError("Recovery incomplete")
    return result


def replay(version="candidate"):
    totals = Counter()
    affected = Counter()
    incidents = []
    waves = []
    differences = 0
    for index, order in enumerate(traffic(), 1):
        if type(order.number) is not int or order.number != index or index > 10000:
            raise ValueError("Unexpected rollout order identity")
        expected = contract(order)
        base = serve(order, "stable")
        result = serve(order, version)
        totals[order.cohort] += 1
        total = posted_total(result[1])
        excess = max(total - order.original, 0) if total is not None else 0
        # A shared implementation fault must never become its own reference.
        reference_ok = expected.matches(base)
        release_ok = expected.matches(result)
        if violation(reference_ok, release_ok):
            differences += 1
            affected[order.cohort] += 1
            incident = {
                "id": order.number,
                "centDelta": excess,
                "baseline": list(base[0]),
                "actual": list(result[0]),
                "postings": list(result[1]),
            }
            # Preserve the archived cap-breach evidence. Describe other failures
            # explicitly so an undercredit cannot be read as a zero-loss success.
            if not (
                reference_ok and excess and order.concurrent and version == "candidate"
            ):
                incident.update(
                    referenceCorrect=reference_ok,
                    releaseCorrect=release_ok,
                    referencePostings=list(base[1]),
                    expectedStatuses=list(expected.statuses),
                    expectedPostings=list(expected.credits),
                    shortfallCents=max(0, sum(expected.credits) - total)
                    if total is not None
                    else None,
                )
            incidents.append(incident)
        if order.number % 100 == 0 and order.number // 100 in STAGES:
            waves.append(
                {
                    "percent": order.number // 100,
                    "exposed": order.number,
                    "differences": differences,
                    "delta": sum(r["centDelta"] for r in incidents),
                    "action": wave_action(differences, len(totals)),
                    "cohorts": [
                        {"name": c, "exposed": totals[c], "divergent": affected[c]}
                        for c in ["Sequential refunds", "Concurrent partial refunds"]
                    ],
                }
            )
    if sum(totals.values()) != 10000 or len(totals) != 2:
        raise ValueError("Incomplete rollout workload")
    residual = {r["id"]: r["centDelta"] for r in incidents if r["centDelta"]}
    journal = recover(residual, [])
    return {
        "version": version,
        "waves": waves,
        "incidents": incidents,
        "firstDivergence": incidents[0]["id"] if incidents else None,
        "firstAggregateAlarm": next(
            (w["percent"] for w in waves if w["differences"] / w["exposed"] >= 0.01),
            None,
        ),
        "rollbackRemaining": sum(residual.values()),
        "corrections": [list(row) for row in journal],
        "afterRecovery": sum(reconcile(residual, journal).values()),
        "repeatedPosts": len(recover(residual, journal)) - len(journal),
    }


@dataclass(frozen=True)
class Challenge:
    original: int
    requests: tuple[int, int]
    version: str
    expected: tuple[int, int]

    @property
    def credits(self):
        return [
            amount
            for amount, status in zip(self.requests, self.expected, strict=True)
            if status == 200
        ]


# Lock the expected decisions outside serve(). Only approved amounts may post.
CHALLENGES = (
    Challenge(10000, (6000, 5000), "candidate", (200, 409)),
    Challenge(10000, (6000, 4000), "candidate", (200, 200)),
    Challenge(10000, (6000, 4001), "repair", (200, 409)),
    Challenge(2500, (1251, 1250), "candidate", (200, 409)),
    Challenge(9900, (5000, 4900), "repair", (200, 200)),
    Challenge(8000, (2000, 7000), "candidate", (200, 409)),
    Challenge(3000, (1000, 1999), "candidate", (200, 200)),
    Challenge(12000, (9000, 5000), "repair", (200, 409)),
)


def blind_cases():
    cases = []
    for number, trial in enumerate(CHALLENGES, 1):
        order = Order(number, trial.original, trial.requests, True)
        statuses, posts = serve(order, trial.version)
        cases.append(
            {
                "id": number,
                "original": trial.original,
                "requests": list(trial.requests),
                "statuses": list(statuses),
                "posted": sum(posts),
                "postings": list(posts),
                "expected": list(trial.expected),
                "expectedPostings": trial.credits,
                "correct": tuple(statuses) == trial.expected
                and list(posts) == trial.credits
                and all(type(value) is int for value in (*posts, *statuses))
                and sum(posts) <= trial.original,
            }
        )
    return cases


def report():
    """Every review uses fresh observations, including after a service change."""
    return {
        "candidate": replay(),
        "repair": replay("repair"),
        "dependencies": paths(GRAPH, "checkout", {"ledger"}),
        "cycle": paths({**GRAPH, "ledger": ["payments"]}, "checkout", set()),
        "challenge": blind_cases(),
    }
