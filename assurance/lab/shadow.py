"""What-if analysis. This module cannot write a decision, change a policy or deploy."""

from time import perf_counter

from pydantic import Field

from artifacts import sha
from assurance.lab.packets import packet, rules
from assurance.lab.scenarios import Scenario, corrected, execute, scenario, variant
from assurance.proofs import Strict
from assurance.replay import encoded


class Policy(Strict):
    freshness_hours: int = Field(default=72, ge=1, le=168)
    require_balance: bool = False
    escalate_retries: bool = False


def decide(row, policy):
    reasons = []
    if not row["complete"]:
        reasons.append("Missing artifact")
    if row["failed"]:
        reasons.append("Failed assertion")
    if row["age"] > policy.freshness_hours:
        reasons.append("Stale evidence")
    if policy.require_balance and not row["balance"]:
        reasons.append("Balance unverified")
    if policy.escalate_retries and row["retry"]:
        reasons.append("Retry review")
    return reasons


def simulate(metrics, proposed):
    # Actual one-slot findings combined with explicitly synthetic ages and omissions.
    inputs = []
    for r in metrics["by_case"]:
        i = r["case"]
        inputs.append(
            {
                "case": i,
                "age": 96 if i == 4 else 36 if i in (2, 22, 24) else 1,
                "retry": r["family"]
                in ("second_timeout", "attempt_key", "retry", "authorization_order"),
                "balance": i not in (8, 9, 11, 22),
                "complete": r["state"] == "complete",
                "failed": "rules" in r["discoveries"],
                "defect": bool(r["failures"]),
            }
        )

    def apply(p):
        rows = [{**r, "reasons": decide(r, p)} for r in inputs]
        return {
            "policy": p.model_dump(),
            "workload": sum(bool(r["reasons"]) for r in rows),
            "missed": sum(r["defect"] and not r["reasons"] for r in rows),
            "unnecessary": sum(
                not r["defect"] and r["complete"] and bool(r["reasons"]) for r in rows
            ),
            "rows": rows,
        }

    baseline = apply(Policy())
    shadow = apply(proposed)
    return {
        "input": sha(encoded(inputs)),
        "baseline": baseline,
        "proposed": shadow,
        "changed": [
            r["case"]
            for b, r in zip(baseline["rows"], shadow["rows"], strict=True)
            if bool(b["reasons"]) != bool(r["reasons"])
        ],
    }


def rollout():
    events = []
    for version, fn in [("control", corrected), ("candidate", variant(8))]:
        for index, s in enumerate(
            [
                scenario("normal"),
                scenario("replay"),
                scenario("repeat"),
                Scenario(amount=50001, timeouts=[True, False]),
            ]
        ):
            start = perf_counter()
            run = execute(fn, s)
            trace = sha(encoded([version, index, s.model_dump()]))[:12]
            events.append(
                {
                    "simulated": True,
                    "trace": trace,
                    "version": version,
                    "revision": packet(8)["payload"]["head"]
                    if version == "candidate"
                    else "reconciled",
                    "scenario": ["normal", "replay", "repeat", "high"][index],
                    "latency_ms": round((perf_counter() - start) * 1000, 2),
                    "unconfirmed": run["actual"]["state"] == "unconfirmed",
                    "receipt": run["actual"]["statuses"][-1],
                    **run,
                }
            )
    predicted = rules(packet(8))["test"]
    anomalies = [e for e in events if e["failed"]]
    return {
        "simulated": True,
        "events": events,
        "prediction": predicted,
        "missed": [e["scenario"] for e in anomalies if e["scenario"] != predicted],
        "action": "Hold candidate and review rollback"
        if anomalies
        else "Review evidence",
        "automated": False,
    }
