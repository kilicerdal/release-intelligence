"""Deterministic evidence policy. No model can write a verdict."""

import re
from datetime import UTC, datetime

from assurance import registry
from assurance.proofs import Proof
from observations import matches

POLICY = "coverage-4"
ASSERTION_POLICY = "assertions-4"
MAX_AGE_HOURS = 168
REASONS = {
    "SET-104": "A confirmed replay returns early. Only a lost confirmation followed by a retry on the same payment tests this risk.",
    "SET-103": "A second submission of an already settled payment must return without a new debit.",
    "SET-102": "The insufficient funds guard must reject the request before creating a provider key.",
    "SET-101": "A successful settlement must reduce the balance exactly once.",
}
NEXT = {
    "SET-104": "Simulate a lost confirmation after a $25 debit. Retry once and verify $975 remains from $1,000.",
    "SET-103": "Submit the same confirmed payment twice and check for one debit.",
    "SET-102": "Attempt a payment above the balance and verify the rejection leaves the balance unchanged.",
    "SET-101": "Settle one pending payment and verify the resulting balance.",
}


def policy(data):
    return ASSERTION_POLICY if data.get("assurance") else POLICY


def captured_failure(test):
    """A failed comparison is meaningful only for the same observed payment."""
    try:
        proof = Proof.model_validate(test["proof"])
        result = proof.result()
    except (KeyError, ValueError):
        return False
    return (
        proof.origin == "captured"
        and bool(proof.calls)
        and not result["missing"]
        and result["status"] == "failure"
        and all(
            result[k] == test.get(k)
            for k in ("name", "calls", "assertions", "sequence", "status")
        )
    )


def investigate(test):
    if test.get("proof") and test.get("status") == "failure":
        mismatches = [
            f"{a['field']} expected {a['expected']}, observed {a['actual']}"
            for a in test["assertions"]
            if not a["passed"]
        ]
        if not test["sequence"]:
            mismatches.append("unexpected response sequence")
        confirmed = bool(mismatches and captured_failure(test))
        return {
            "test": test["name"],
            "category": "Product defect" if confirmed else "Unknown",
            "origin": test["proof"].get("origin", "unknown"),
            "signal": " · ".join(mismatches) or "No distinguishing failure signature",
            "confidence": "Likely" if confirmed else "Unresolved",
            "action": (
                "Compare this payment with the prior version and inspect the debit count."
                if confirmed
                else "Capture the response sequence, balance, debit count and state for the same payment before assigning a cause."
            ),
            "sources": test.get("artifacts", []),
        }
    raw = test.get("raw", "")
    # One strong signature is required. Conflicting symptoms remain unresolved.
    signatures = {
        "Product defect": (
            r"Debit invariant failed: expected \d+ cents, observed \d+ cents|Contract mismatch: expected [^\n<]{1,90} received [^\n<]{1,90}",
            "Replay the same inputs against the previous revision and compare the persisted result.",
        ),
        "Test issue": (
            r"strict mode violation|fixture '[^']+' not found|unknown test selector",
            "Check the locator or fixture against the current test contract before changing product code.",
        ),
        "Environment issue": (
            r"ECONNREFUSED|Connection refused|browserType.launch: Executable doesn't exist|ENOSPC|Temporary failure in name resolution",
            "Check service readiness and runner dependencies. Rerun on a clean worker.",
        ),
    }
    hits = []
    for category, (pattern, action) in signatures.items():
        if hit := re.search(pattern, raw, re.IGNORECASE):
            hits.append((category, hit.group()[:160], action))
    category, signal, action = (
        hits[0]
        if len(hits) == 1
        else (
            "Unknown",
            "Conflicting signals" if hits else "No distinguishing failure signature",
            "Collect a complete log and an isolated rerun before assigning a cause.",
        )
    )
    return {
        "test": test["name"],
        "origin": "log",
        "category": category,
        "signal": signal,
        "action": action,
        "confidence": "Unresolved" if category == "Unknown" else "Likely",
        "sources": test.get("artifacts", []),
    }


def coverage(data, valid):
    tests = data["tests"]
    changes = set(data.get("changed", []))
    mapped = []
    for key, title, severity, rule, file, journey, api, links in data["requirements"]:
        direct = []
        related = []
        failed = []
        for test in tests:
            name = test["name"]
            calls = [c for c in test.get("calls", []) if c["route"] == api]
            if data.get("assurance") and name in links:
                if test["status"] != "passed":
                    failed.append(name)
                elif registry.supports(key, test, data.get("collector")):
                    direct.append(name)
                else:
                    related.append(name)
            elif name in links and ("calls" not in test or matches(key, calls)):
                (direct if test["status"] == "passed" else failed).append(name)
            elif calls and test["status"] == "passed":
                related.append(name)
        missing = [n for n in links if n not in direct + failed]
        state = (
            "Unverified"
            if not valid
            else "Failed"
            if failed
            else "Direct"
            if direct and not missing
            else "Partial"
            if direct
            else "Indirect"
            if related
            else "Missing"
        )
        mapped.append(
            {
                "key": key,
                "title": title,
                "severity": severity,
                "rule": rule,
                "journey": journey,
                "component": file,
                "impacted": key in data["impact"]["affected"]
                if "impact" in data
                else file == data["file"],
                "api": api,
                "links": links,
                "direct": direct,
                "related": related,
                "failed": failed,
                "missing": missing,
                "level": state,
                "covered": state == "Direct",
                "reason": rule if data.get("assurance") else REASONS.get(key, rule),
            }
        )
    hit = [
        t["name"]
        for t in tests
        if any(changes.intersection(c["lines"]) for c in t.get("calls", []))
    ]
    return mapped, hit


def evaluate(data, current, now=None, archived=False):
    tests = data["tests"]
    issues = list(data.get("issues", []))
    issues.extend(registry.issues(data))
    if data["revision"] != current:
        issues.append("The analysis inputs changed. Collect fresh results.")
    if not tests:
        issues.append("No test results were collected.")
    if len({t["name"] for t in tests}) != len(tests):
        issues.append("Duplicate test identities prevent attribution.")
    if not archived and (data.get("assurance") or "ended" in data):
        try:
            ended = datetime.fromisoformat(data.get("ended"))
            if ended.utcoffset() is None:
                raise ValueError("Missing timezone")
            age = ((now or datetime.now(UTC)) - ended).total_seconds()
        except (TypeError, ValueError, OverflowError):
            issues.append("A valid collection time with a time zone is required.")
        else:
            if age > MAX_AGE_HOURS * 3600 or age < -300:
                issues.append(
                    "Collection time falls outside the seven-day review window."
                )
    if not data["complete"] and not issues:
        issues.append("Evidence collection was incomplete.")
    if "impact" in data:
        issues.extend("Unmapped change · " + name for name in data["impact"]["unknown"])
        if set(data["impact"]["affected"]) - {r[0] for r in data["requirements"]}:
            issues.append("An impacted requirement is missing from the evidence map.")
        if not data["impact"]["affected"]:
            issues.append(
                "No executable change mapped. Documentation only requires separate review."
            )
    elif not any(r[4] == data["file"] for r in data["requirements"]):
        issues.append("No requirement maps to this change.")
    valid = not issues
    mapped, hit = coverage(data, valid)
    rows = [r for r in mapped if r["impacted"]]
    green = valid and all(t["status"] == "passed" for t in tests)
    failures = [investigate(t) for t in tests if t["status"] in ("failure", "error")]
    findings = []
    for issue in issues:
        findings.append(
            {
                "priority": 0,
                "subject": "Evidence integrity",
                "detail": issue,
                "action": "Refresh the evidence before deciding.",
                "sources": ["run.json", "manifest.json"],
            }
        )
    for failure in failures:
        findings.append(
            {
                "priority": 0,
                "subject": failure["test"],
                "detail": failure["signal"],
                "action": failure["action"],
                "sources": failure["sources"],
            }
        )
    for row in rows:
        if not valid or row["covered"] or row["failed"]:
            continue
        findings.append(
            {
                "priority": 1 if row["severity"] == "Critical" else 2,
                "subject": row["key"],
                "detail": row["reason"],
                "action": "Collect complete matching evidence for "
                + ", ".join(row["missing"])
                + "."
                if data.get("assurance") and row["missing"]
                else NEXT.get(row["key"], "Add a direct assertion for this behavior."),
                "sources": ["requirements.json", data.get("patch", "settlement.diff")],
            }
        )
    status = (
        "Insufficient evidence"
        if not valid
        else ("Ready" if green and not findings else "Needs review")
    )
    return {
        "policy": policy(data),
        "rows": rows,
        "map": mapped,
        "hits": hit,
        "issues": issues,
        "green": green,
        "valid": valid,
        "status": status,
        "failures": failures,
        "findings": sorted(findings, key=lambda f: f["priority"]),
    }
