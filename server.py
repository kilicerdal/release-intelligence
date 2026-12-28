from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from access import Identity, authenticate
from analysis_engine import assess, connect, digest
from artifacts import TYPES, check_snapshot, sha
from assurance import review_index, workspace
from assurance.advice.api import router as advice_router
from assurance.arena_api import router as arena_router
from assurance.field.api import router as field_router
from assurance.intake.api import router as intake_router
from assurance.lab.api import router as lab_router
from assurance.rollout.api import router as incident_router
from assurance.showcase_api import router as showcase_router
from bank.api import api, create_bank
from bank.repaired import settle as repaired

app = FastAPI(title="Release Intelligence")
app.include_router(field_router)
app.include_router(lab_router)
app.include_router(advice_router)
app.include_router(incident_router)
app.include_router(arena_router)
app.include_router(showcase_router)
app.include_router(intake_router)
app.mount("/bank", api)
app.mount("/repaired", create_bank(repaired))


loaded_revision = digest()
LOCAL = Identity()
basic = HTTPBasic(auto_error=False)


def identify(credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
    return authenticate(credentials)


Actor = Annotated[Identity, Depends(identify)]


@app.get("/revision")
def revision():
    return loaded_revision


class Decision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    analysis: int
    accept_risk: bool = False
    followup: str = Field(default="", max_length=300)
    owner: str = Field(default="", max_length=80)
    due: date | None = None
    requirement: str = Field(default="", max_length=80)
    previous: int
    reviewer: str = Field(min_length=2, max_length=80)
    outcome: Literal["Hold", "Approve"]
    rationale: str = Field(min_length=10, max_length=1200)


def checked_assessment(cur, run, archived):
    """Verify bytes and policy inputs before serving an original or current verdict."""
    data = run.pop("snapshot")
    if not isinstance(data, dict):
        data = {}
        problem = "Incomplete snapshot metadata. Recollect the evidence."
    elif run["expired"]:
        problem = "Artifacts retired under the retention policy."
    else:
        cur.execute(
            "SELECT name, encode(sha256(content),'hex') AS actual, sha256 AS stored FROM artifacts WHERE analysis=%s",
            (run["id"],),
        )
        found = {
            a["name"]: a["actual"] for a in cur.fetchall() if a["actual"] == a["stored"]
        }
        problem = check_snapshot(run, data, found)
        if not problem and run["invalidated"]:
            problem = (
                "Stored evidence was edited after collection. Collect fresh evidence."
            )

    if problem:
        # Malformed observations must never reach the evaluator or a reviewer.
        # Keep the run identity and decision history for inspection.
        data = {
            "issues": [problem],
            "integrity": "legacy" if problem.startswith("Legacy") else "unverified",
            "complete": False,
            "revision": str(data.get("revision", "")),
            "tests": [],
            "requirements": [],
            "diff": [],
            "file": "",
            "artifacts": [],
            "probe": run["is_probe"],
        }
        if run["scope"][1] != "demo":
            data["custom"] = {
                "title": "Unverified review",
                "repo": run["scope"][2],
                "number": run["scope"][3],
                "branch": "Unavailable",
            }
    elif not archived:
        if data["runtime"] != loaded_revision or data["runtime"] != digest():
            data["complete"] = False
            data.setdefault("issues", []).append(
                "Local inputs changed. Collect a fresh suite."
            )
        if (
            data.get("provenance", {}).get("suite_revision")
            and data["provenance"]["suite_revision"]
            != review_index.current_java_suite()
        ):
            data["complete"] = False
            data.setdefault("issues", []).append(
                "Java suite changed. Collect fresh evidence."
            )
    if not archived and (gh := data.get("github")):
        target = cur.execute(
            "SELECT * FROM review_targets WHERE repo=%s AND number=%s",
            (gh["repo"], gh["number"]),
        ).fetchone()
        if target and (
            not target["active"]
            or (target["head"], target["base"]) != (gh["head"], gh.get("base_sha"))
        ):
            data["complete"] = False
            data.setdefault("issues", []).append(
                "PR changed since collection. Import the current workflow."
            )
        data["observed"] = target["observed"] if target else None
    local = run["scope"][1] == "demo" and run["project"] == "northstar"
    current = data["revision"] if archived or not local else loaded_revision
    if archived and data.get("initial"):
        verdict = data["initial"]
    else:
        verdict = assess(data, current, archived=archived)
    if problem:
        verdict["policy"] = "Legacy" if data["integrity"] == "legacy" else "Unverified"
        verdict["issues"] = [problem]
        verdict["findings"] = [
            item for item in verdict["findings"] if item["detail"] == problem
        ]
    return {**data, **verdict}


def report(db, run_id=None, actor=LOCAL, project=None):
    with db.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT DISTINCT project FROM analyses ORDER BY project")
        projects = [
            row["project"] for row in cur.fetchall() if actor.permits(row["project"])
        ]
        if run_id is not None:
            cur.execute("SELECT * FROM review_runs WHERE id=%s", (run_id,))
        else:
            desired = project or (
                "northstar" if "northstar" in projects else next(iter(projects), None)
            )
            cur.execute(
                """SELECT * FROM review_runs WHERE project=%s
               ORDER BY is_probe, (scope->>1='demo') DESC,
               (project='recovery' AND scope->>3='185') DESC, sequence_no DESC,attempt DESC,id DESC LIMIT 1""",
                (desired,),
            )
        run = cur.fetchone()
        if (
            not run
            or run["project"] not in projects
            or project
            and run["project"] != project
        ):
            raise HTTPException(404, "Run not found")
        cur.execute(
            """SELECT id,created,expired,is_probe AS probe,snapshot->>'variant' AS variant,
               snapshot->'github'->>'head' AS head, snapshot->>'revision' AS revision
               FROM review_runs WHERE scope=%s ORDER BY sequence_no DESC,attempt DESC,id DESC""",
            (Jsonb(run["scope"]),),
        )
        runs = cur.fetchall()
        latest = next((r["id"] for r in runs if not r["probe"]), None)
        cur.execute(
            "SELECT * FROM decisions WHERE analysis=%s ORDER BY id DESC", (run["id"],)
        )
        history = cur.fetchall()
        cur.execute(
            "SELECT payload FROM recommendations WHERE analysis=%s ORDER BY id DESC LIMIT 1",
            (run["id"],),
        )
        suggestion = cur.fetchone()
        archived = run["id"] != latest
        assessment = checked_assessment(cur, run, archived)
        return {
            **run,
            **assessment,
            "projects": projects,
            "viewer": {"name": actor.user, "review": actor.review},
            "history": history,
            "suggestion": suggestion["payload"]
            if suggestion and assessment["valid"]
            else None,
            "runs": runs,
            "current_run": latest,
            "archived": archived,
        }


@app.get("/assessment")
def assessment(
    run: int | None = None, actor: Actor = LOCAL, project: str | None = None
):
    with connect() as db:
        return report(db, run, actor, project)


@app.post("/decisions", status_code=201)
def record(d: Decision, actor: Actor = LOCAL):
    if not actor.review or actor.user and actor.user != d.reviewer:
        raise HTTPException(403, "Reviewer permission required")
    with connect() as db:
        db.execute("LOCK TABLE analyses, decisions IN SHARE ROW EXCLUSIVE MODE")
        db.execute("LOCK TABLE artifacts,review_targets,review_cards IN SHARE MODE")
        r = report(db, d.analysis, actor)
        latest = r["history"][0]["id"] if r["history"] else 0
        if (
            r["archived"]
            or not r["valid"]
            or r["id"] != d.analysis
            or latest != d.previous
        ):
            raise HTTPException(
                409, "Evidence or review changed. Refresh before deciding."
            )
        override = d.outcome == "Approve" and r["status"] != "Ready"
        if override and (not d.accept_risk or len(d.followup) < 10):
            raise HTTPException(
                422, "Acknowledge outstanding risks and document a follow-up."
            )
        if d.requirement and d.requirement not in [row["key"] for row in r["rows"]]:
            raise HTTPException(422, "Unknown requirement")
        if (
            r.get("assurance")
            and (d.outcome == "Hold" or override)
            and not (d.requirement and d.owner and d.due and len(d.followup) >= 10)
        ):
            raise HTTPException(
                422, "Name a requirement, owner, target date and requested proof."
            )
        context = {
            "scope": r["scope"],
            "requirement": d.requirement,
            "owner": d.owner,
            "due": d.due.isoformat() if d.due else None,
            "tested": r.get("github", {}).get("tested", r["revision"]),
            "base": r.get("github", {}).get("base_sha", r.get("base")),
            "evidence": [[a["name"], a["sha256"]] for a in r.get("artifacts", [])],
            "revision": r["revision"],
            "previous": latest,
            "policy": r["policy"],
            "override": override,
            "followup": d.followup,
            "verified_user": actor.user is not None,
            "findings": [f["subject"] for f in r["findings"]],
            "manifest": next(
                (
                    a["sha256"]
                    for a in r.get("artifacts", [])
                    if a["name"] == "manifest.json"
                ),
                None,
            ),
        }
        db.execute(
            "INSERT INTO decisions(analysis,reviewer,outcome,rationale,assessment,context) VALUES(%s,%s,%s,%s,%s,%s)",
            (
                d.analysis,
                d.reviewer,
                d.outcome,
                d.rationale,
                r["status"],
                Jsonb(context),
            ),
        )
        return report(db, d.analysis, actor)


@app.get("/runs/{run}/artifacts/{name}")
def download(run: int, name: str, actor: Actor = LOCAL):
    with connect() as db:
        row = db.execute(
            "SELECT content,sha256,project FROM artifacts JOIN analyses ON analyses.id=analysis WHERE analysis=%s AND name=%s",
            (run, name),
        ).fetchone()
    if not row or not actor.permits(row[2]):
        raise HTTPException(404, "Artifact not found")
    body, expected = row[:2]
    if sha(body) != expected:
        raise HTTPException(409, "Artifact integrity check failed")
    kind = name.split(".")[-1]
    mode = "attachment" if kind == "zip" else "inline"
    return Response(
        content=body,
        media_type=TYPES[kind],
        headers={
            "Content-Disposition": f'{mode}; filename="run-{run}-{name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "X-Evidence-SHA256": expected,
        },
    )


@app.get("/reviews")
def reviews(
    actor: Actor,
    page: Annotated[int | None, Query(ge=1, le=1000000)] = None,
    size: Annotated[int, Query(ge=1, le=50)] = 10,
    q: Annotated[str, Query(max_length=160, pattern=r"^[^\x00]*$")] = "",
    filter: Literal[
        "All", "Critical", "On hold", "Pending", "Stale or incomplete"
    ] = "All",
    practice: bool = False,
):
    with connect() as db:
        result = review_index.queue(
            db,
            actor,
            loaded_revision if digest() == loaded_revision else None,
            page=page or 1,
            size=size,
            term=q,
            status=filter,
            practice=practice,
        )
        return result if page is not None else result["items"]


@app.get("/reviews/{run}")
def review_details(run: int, actor: Actor):
    with connect() as db:
        r = report(db, run, actor)
        if r.get("probe"):
            raise HTTPException(409, "Select the candidate run")
        return workspace.compare(db, r, actor, report)


@app.get("/reviews/{run}/export")
def export_decision(run: int, actor: Actor):
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import JSONResponse

    with connect() as db:
        r = report(db, run, actor)
        return JSONResponse(
            jsonable_encoder(
                {
                    **workspace.summary(r),
                    "findings": r["findings"],
                    "manifest": r.get("artifacts", []),
                }
            ),
            headers={
                "Cache-Control": "private, no-store",
                "Content-Disposition": f'attachment; filename="private-review-{run}.json"',
            },
        )


@app.get("/comparison")
def comparison(actor: Actor, download: bool = False):
    with connect() as db:
        result = workspace.lab(db, actor, report)
    if download:
        return Response(
            workspace.public_export(result["panels"]),
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="settlement-evidence.json"'
            },
        )
    return result


class Repeat(BaseModel):
    reviewer: str = Field(min_length=2, max_length=80, pattern=r"\S")
    test: str = Field(min_length=1, max_length=80)


@app.post("/reviews/{run}/rerun", status_code=201)
def diagnostic(run: int, d: Repeat, actor: Actor):
    with connect() as db:
        return workspace.rerun(
            db, report(db, run, actor), d.test, actor, d.reviewer.strip()
        )


class Budget(BaseModel):
    completed: list[str] = Field(default_factory=list, max_length=7)
    lines: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list, max_length=10
    )
    slots: int = Field(ge=1, le=7)
    budget_ms: int = Field(ge=0, le=60000)


@app.post("/reviews/{run}/plan")
def allocate(run: int, d: Budget, actor: Actor):
    with connect() as db:
        return workspace.schedule(
            report(db, run, actor), d.slots, d.budget_ms, d.completed, d.lines
        )


class Paths(BaseModel):
    paths: list[Annotated[str, Field(max_length=200)]] = Field(
        min_length=1, max_length=50
    )


@app.post("/impact")
def preview(d: Paths, actor: Actor):
    if not actor.permits("recovery"):
        raise HTTPException(403, "Project access required")
    try:
        return workspace.preview(d.paths)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class Practice(BaseModel):
    previous: int = Field(default=0, ge=0)


@app.post("/practice", status_code=201)
def start_case(d: Practice, actor: Actor):
    with connect() as db:
        return workspace.practice(db, actor, report, d.previous)
