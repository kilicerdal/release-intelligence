"""Queries for review and comparison. Scope checks come from the same assessment reader."""

import json
from math import ceil
from time import perf_counter

from fastapi import HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from artifacts import sha, store_run
from assurance.impact import analyze
from assurance.investigation import classify, delta
from assurance.investigation import history as failure_history
from assurance.proofs import Proof
from assurance.replay import PROVIDERS, controls, prepare, rules
from assurance.review_index import summarize
from assurance.selection import CATALOG, plan


def summary(run):
    return {
        **summarize(run),
        "id": run["id"],
        "scope": run["scope"],
        "archived": run["archived"],
        "attempt": run["attempt"],
        "created": run["created"],
        "history": run["history"],
    }


def latest_decision(db, run):
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute(
            """SELECT d.* FROM decisions d JOIN review_runs a ON a.id=d.analysis
            WHERE a.scope=%s AND NOT a.is_probe AND (a.sequence_no,a.attempt,a.id)<=(%s,%s,%s)
            ORDER BY a.sequence_no DESC,a.attempt DESC,d.id DESC LIMIT 1""",
            (Jsonb(run["scope"]), run["sequence_no"], run["attempt"], run["id"]),
        ).fetchone()


def compare(db, r, actor, report):
    snapshots = [item for item in r["runs"] if not item["probe"]]
    candidates = [r]
    for entry in snapshots[
        snapshots.index(next(h for h in snapshots if h["id"] == r["id"])) + 1 :
    ]:
        if len(candidates) >= 8:
            break
        candidates.append(report(db, entry["id"], actor))
    # A historical hold describes follow-up. It must not hide intervening scope changes.
    prior = candidates[1] if len(candidates) > 1 else None
    return {
        "current": summary(r),
        "since": summary(prior) if prior else None,
        "changes": delta(r, prior, candidates[2:]),
        "timeline": [summary(c) for c in candidates],
        "checks": failure_history(candidates),
        "followup": latest_decision(db, r),
        "review": actor.review,
    }


def clean(run):
    if not run["valid"]:
        return []
    return [
        {k: v for k, v in t.items() if k not in {"raw", "calls"}}
        for t in run["tests"]
        if "proof" in t
    ]


def lab(db, actor, report):
    current = report(db, None, actor, "recovery")
    runs = []
    for entry in current["runs"]:
        if entry["variant"] not in PROVIDERS or any(
            r.get("variant") == entry["variant"] for r in runs
        ):
            continue
        r = report(db, entry["id"], actor)
        runs.append(r)
        if not r["valid"] or len(runs) == 3:
            break
    if len(runs) != 3 or not all(r["valid"] for r in runs):
        raise HTTPException(
            409, "The comparison needs three intact snapshots. Refresh the local suite."
        )
    if [r["variant"] for r in runs] != list(reversed(PROVIDERS)):
        raise HTTPException(409, "The comparison is incomplete.")
    with db.cursor(row_factory=dict_row) as cur:
        attempts = cur.execute(
            """SELECT * FROM diagnostics WHERE analysis=ANY(%s) ORDER BY id""",
            ([r["id"] for r in runs],),
        ).fetchall()
    panels = []
    for run in reversed(runs):
        rows = clean(run)
        for row in rows:
            previous = [
                a
                for a in attempts
                if a["analysis"] == run["id"] and a["test"] == row["name"]
            ]
            row["reruns"] = previous
            if row["status"] == "failure":
                history = [dict(**row, environment=run["collector"], run=run["id"])]
                history.extend(
                    dict(
                        **a["outcome"],
                        environment=run["collector"],
                        run="retry " + str(a["id"]),
                    )
                    for a in previous
                )
                row["investigation"] = classify(history)
        panels.append({**summary(run), "tests": rows})
    proof = Proof.model_validate(runs[0]["tests"][0]["proof"])
    weak = proof.model_copy(update={"checked": ["state", "debits"]}).result()
    return {
        "panels": panels,
        "review": actor.review,
        "user": actor.user,
        "weak": {
            "status": weak["status"],
            "supported": weak["supported"],
            "missing": weak["missing"],
        },
        "boundary_control": controls()["status"],
    }


def rerun(db, run, test, actor, reviewer):
    if not actor.review or actor.user and actor.user != reviewer:
        raise HTTPException(403, "Reviewer permission required")
    if (
        run.get("variant") not in PROVIDERS
        or run["project"] != "recovery"
        or not run["valid"]
    ):
        raise HTTPException(409, "Only intact local replays are eligible")
    if test not in {t["name"] for t in run["tests"] if t["status"] == "failure"}:
        raise HTTPException(422, "Select a failed replay check")
    db.execute("SELECT id FROM analyses WHERE id=%s FOR UPDATE", (run["id"],))
    if (
        db.execute(
            "SELECT count(*) FROM diagnostics WHERE analysis=%s AND test=%s",
            (run["id"], test),
        ).fetchone()[0]
        >= 3
    ):
        raise HTTPException(409, "Three attempts already recorded for this check")
    start = perf_counter()
    # Rebuild the allowlisted suite to check the exact revision and isolate accounts.
    data, _ = prepare(run["variant"])
    if data["revision"] != run["revision"]:
        raise HTTPException(409, "Source changed. Collect a new comparison first.")
    outcome = next(t for t in data["tests"] if t["name"] == test)
    elapsed = round((perf_counter() - start) * 1000, 2)
    key = db.execute(
        """INSERT INTO diagnostics(analysis,test,requested_by,elapsed_ms,outcome)
        VALUES (%s,%s,%s,%s,%s) RETURNING id""",
        (run["id"], test, reviewer, elapsed, Jsonb(outcome)),
    ).fetchone()[0]
    return {"id": key, "status": outcome["status"], "elapsed": elapsed}


def schedule(run, slots, budget_ms, completed, lines):
    if not run["valid"] or run["project"] != "recovery":
        raise HTTPException(409, "Select an intact replay")
    costs = {}
    for t in run["tests"]:
        scenario = t["proof"]["scenario"]
        costs[scenario] = max(costs.get(scenario, 0), ceil(1000 * t["duration"]))
    if not set(completed) <= set(costs):
        raise HTTPException(422, "Unexpected test")
    return plan(
        lines or [l for l in run["diff"] if l.startswith("+")],
        costs,
        budget_ms,
        slots,
        completed,
    )


def preview(paths):
    mapping = rules([])
    for row in mapping:
        if row[0].startswith("SET-"):
            row[7] = [name for name, (_, key, _) in CATALOG.items() if key == row[0]]
    return analyze([{"path": p, "status": "modified"} for p in paths], mapping)


def practice(db, actor, report, previous):
    if not actor.review or not actor.permits("recovery"):
        raise HTTPException(403, "Reviewer permission required")
    db.execute("SELECT pg_advisory_xact_lock(184185)")
    if previous:
        r = report(db, previous, actor, "recovery")
        if (
            r["archived"]
            or not r["valid"]
            or r["number"] < 9000
            or r["variant"] == "repaired"
        ):
            raise HTTPException(409, "This practice run cannot advance")
        number = r["number"]
        variant = "stable" if r["variant"] == "original" else "repaired"
    else:
        count = db.execute(
            "SELECT count(distinct scope) FROM review_runs WHERE project='recovery'"
        ).fetchone()[0]
        if count > 50:
            raise HTTPException(409, "Practice limit reached")
        number = 9000 + count
        variant = "original"
    data, files = prepare(variant, number)
    data["custom"]["title"] = "Practice · Reconcile timed-out payments"
    return {
        "id": store_run(data, files, "recovery", sha(files["run.json"]), connection=db)[
            0
        ]
    }


def public_export(panels):
    # Allowlist all exported fields. No reviewers, logs, decisions, network traces or user text.
    return json.dumps(
        {
            "kind": "Synthetic settlement comparison",
            "opening_cents": 100000,
            "runs": [
                {
                    "variant": p["variant"],
                    "revision": p["head"],
                    "policy": p["policy"],
                    "status": p["status"],
                    "cases": [
                        {
                            k: t[k]
                            for k in (
                                "name",
                                "proof",
                                "assertions",
                                "expectedCalls",
                                "status",
                                "requirement",
                            )
                        }
                        for t in p["tests"]
                    ],
                }
                for p in panels
            ],
        },
        indent=2,
    )
