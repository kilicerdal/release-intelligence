"""Keep failures, repetitions and disconfirming evidence visible together."""

import re
from collections import defaultdict

from intelligence import investigate


def signature(test):
    if test.get("proof"):
        return (
            ", ".join(
                [a["field"] for a in test["assertions"] if not a["passed"]]
                + ([] if test["sequence"] else ["response sequence"])
            )
            or "No mismatch"
        )
    signal = investigate(test)["signal"]
    return re.sub(r"\b\d+\b", "#", signal)


def classify(attempts):
    groups = defaultdict(list)
    for t in attempts:
        groups[(t["name"], t["environment"], signature(t))].append(t["run"])
    failures = [t for t in attempts if t["status"] == "failure"]
    category = "Unknown"
    reason = "Collect the missing log or reproduce in the same environment."
    if (
        failures
        and len({(t["name"], t["environment"]) for t in attempts}) == 1
        and all(
            t.get("environment") and (t.get("raw") or t.get("proof")) for t in failures
        )
    ):
        if len(failures) != len(attempts):
            reason = "Conflicting outcomes. Preserve the failure and isolate timing, data and environment."
        elif len(groups) != 1:
            reason = "Multiple symptoms. Reproduce each failure in isolation."
        else:
            # Reuse the same proof validation as the individual failure view.
            causes = [investigate(t) for t in failures]
            if len({c["category"] for c in causes}) == 1:
                category = causes[0]["category"]
                reason = causes[0]["action"]
    return {
        "category": category,
        "reason": reason,
        "groups": [
            {"test": k[0], "environment": k[1], "signal": k[2], "runs": v}
            for k, v in groups.items()
        ],
    }


def delta(current, prior, older):
    def verified(row):
        return (
            row["covered"] and row.get("level") == "Direct" and bool(row.get("direct"))
        )

    def open_items(run):
        return {r["key"] for r in run["rows"] if not verified(r)} if run else set()

    if not current["valid"] or prior and not prior["valid"]:
        return {"Unverified": ["Evidence incomplete"]}
    now = open_items(current)
    previous = open_items(prior)
    historical = set().union(*(open_items(r) for r in older if r["valid"]))
    scope = {r["key"] for r in current["rows"]}
    dropped = {r["key"] for r in prior["rows"]} - scope if prior else set()
    return {
        "Resolved": sorted((previous & scope) - now),
        "Scope changed": sorted(dropped),
        "New": sorted(now - previous - historical),
        "Reopened": sorted((now - previous) & historical),
        "Unchanged": sorted(now & previous),
    }


def history(runs):
    """Preserve every comparable observation. A different revision cannot confirm flakiness."""
    observations = defaultdict(list)
    for run in runs:
        if not run["valid"]:
            continue
        for test in run["tests"]:
            env = run.get("collector") or ("GitHub" if "github" in run else "Local")
            observations[test["name"]].append(
                {
                    "run": run["id"],
                    "created": run["created"],
                    "status": test["status"],
                    "revision": run.get("github", {}).get("head", run["revision"]),
                    "environment": env + " / " + test["group"],
                    "origin": test.get("proof", {}).get("origin", "log"),
                    "artifacts": test.get("artifacts", []),
                    "signal": signature(test) if test["status"] == "failure" else "",
                }
            )
    output = []
    for name, events in sorted(observations.items()):
        if not any(e["status"] == "failure" for e in events):
            continue
        latest = events[0]
        key = (latest["revision"], latest["environment"])
        states = {
            e["status"] for e in events if (e["revision"], e["environment"]) == key
        }
        if latest["run"] != runs[0]["id"]:
            signal = "Current evidence unavailable"
        elif len(states) > 1:
            signal = "Conflicting results on the same revision"
        elif len({e["environment"] for e in events}) > 1:
            signal = "Environments differ"
        elif latest["status"] == "passed":
            signal = "Passing on this revision"
        elif any(e["status"] == "passed" for e in events):
            signal = "Regression candidate"
        else:
            signal = "No comparable pass"
        output.append({"name": name, "summary": signal, "events": events})
    return output
