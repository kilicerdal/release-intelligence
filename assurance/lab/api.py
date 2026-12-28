"""Scoped routes. No model egress, arbitrary commands or deployment operations."""

import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import Field

from access import Identity, authenticate
from assurance.lab import review
from assurance.lab.archive import (
    FILES,
    STUDY,
    SUPPLEMENT_FILES,
    archive,
    verified_supplement,
)
from assurance.lab.contracts import contract
from assurance.lab.drafts import drafts
from assurance.lab.packets import Submission, packet, unique_keys
from assurance.lab.scenarios import Critique, Scenario, critique, proof
from assurance.lab.shadow import Policy, rollout, simulate
from assurance.proofs import Strict

basic = HTTPBasic(auto_error=False)


def access(credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
    actor = authenticate(credentials)
    if not actor.permits("northstar"):
        raise HTTPException(403, "Northstar scope required")
    return actor


Actor = Annotated[Identity, Depends(access)]
router = APIRouter(prefix="/lab", dependencies=[Depends(access)])
router.add_api_route("/contracts/{version}/{example}", contract, methods=["GET"])


class Begin(Strict):
    case: Literal[4, 5, 8, 16]
    mode: Literal["study", "pilot", "practice"] = "study"


class Ticket(Strict):
    token: str = Field(min_length=24, max_length=64)


class Advice(Ticket):
    answer: Submission


class Vote(Ticket):
    pick: str = Field(max_length=12)


class Claim(Ticket):
    raw: str = Field(min_length=1, max_length=4096)


class Run(Strict):
    case: Literal[4, 5, 8, 16]
    scenario: Scenario


def verified():
    try:
        return archive()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(
            409, "Lab evidence changed. Restore the verified archive."
        ) from exc


@router.get("/viewer")
def viewer(actor: Actor, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    return {"name": actor.user, "review": actor.review}


@router.get("/archive")
def data():
    return verified()


@router.get("/supplement/{name}")
def supplement(name: str):
    if name not in SUPPLEMENT_FILES:
        raise HTTPException(404, "Unknown artifact")
    try:
        files = verified_supplement()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(409, "Replay evidence changed.") from exc
    return Response(
        files[name],
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="v4.1-{name}"'},
    )


@router.get("/artifacts/{name}")
def artifact(name: str):
    if name not in FILES:
        raise HTTPException(404, "Unknown artifact")
    contents = (STUDY / name).read_bytes()
    from artifacts import sha

    if sha(contents) != verified()["manifest"][name]:
        raise HTTPException(409, "Artifact changed")
    return Response(
        contents,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.post("/begin")
def begin(body: Begin, actor: Actor):
    verified()
    return review.create(body.case, body.mode, actor)


@router.post("/discard")
def discard(body: Ticket, actor: Actor):
    with review.guard:
        review.get(body.token, actor)
        del review.sessions[body.token]
    return {"discarded": True}


@router.post("/submit")
def submit(body: Advice, actor: Actor):
    with review.guard:
        try:
            return review.get(body.token, actor).add(body.answer)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


@router.post("/seal")
def seal(body: Ticket, actor: Actor):
    with review.guard:
        return review.get(body.token, actor).seal()


@router.post("/choose")
def choose(body: Vote, actor: Actor):
    with review.guard:
        try:
            return review.get(body.token, actor).result(body.pick)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


@router.post("/critique")
def counterexample(body: Claim, actor: Actor):
    with review.guard:
        r = review.get(body.token, actor)
        if not r.reveal:
            raise HTTPException(409, "Complete the first comparison before critique")
        try:
            claim = Critique.model_validate(
                json.loads(body.raw, object_pairs_hook=unique_keys)
            )
            return critique(r.case, packet(r.case)["payload"]["revision"], claim)
        except (ValueError, RecursionError) as exc:
            raise HTTPException(
                422, "Check the revision, scenario and assertion fields."
            ) from exc


@router.post("/execute")
def run(body: Run):
    result = proof(body.case, body.scenario)
    result["drafts"] = drafts(body.scenario) if result["reproduced"] else {}
    return result


@router.post("/policy")
def policy(body: Policy):
    return simulate(verified()["study"], body)


@router.post("/rollout")
def traffic():
    return rollout()


class ReviewReceipt(Run):
    artifact: str = Field(pattern="^[0-9a-f]{64}$")
    reviewer: str = Field(default="", max_length=60)
    rationale: str = Field(min_length=12, max_length=500)
    decision: Literal[
        "Hold candidate", "Accept repair for tested scenario", "Request evidence"
    ]


@router.post("/receipt")
def receipt(body: ReviewReceipt, actor: Actor):
    from datetime import UTC, datetime

    from artifacts import sha
    from assurance.replay import encoded

    if not actor.review:
        raise HTTPException(403, "Reviewer access required")
    if (not actor.user and len(body.reviewer.strip()) < 2) or len(
        body.rationale.strip()
    ) < 12:
        raise HTTPException(422, "Enter a reviewer and a reason")
    rerun = proof(body.case, body.scenario)
    if rerun["artifact"] != body.artifact:
        raise HTTPException(409, "Evidence changed. Run the scenario again.")
    if body.decision == "Accept repair for tested scenario" and not rerun["reproduced"]:
        raise HTTPException(
            409, "Reproduce the failure and verify the repair before accepting it"
        )
    record = {
        "scope": "Synthetic practice only",
        "head": packet(body.case)["payload"]["head"],
        "reviewer": actor.user or body.reviewer.strip(),
        "rationale": body.rationale.strip(),
        "at": datetime.now(UTC).isoformat(),
        "decision": body.decision,
        "evidence": rerun,
    }
    return {"receipt": sha(encoded(record)), **record}
