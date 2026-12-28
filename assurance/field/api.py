"""Only bounded experiments are exposed. Project snapshots stay in the browser."""

import os
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field, field_validator

from assurance.counsel.assistant import answer
from assurance.lab.api import Actor, access
from assurance.proofs import Strict
from assurance.rollout.api import available

from . import archive, lab, race14, refunds

router = APIRouter(prefix="/field", dependencies=[Depends(access), Depends(available)])


class Replay(Strict):
    domain: Literal["payments", "reservations", "claims", "library", "fulfillment"]
    index: int = Field(ge=0, lt=80)


class RefundTrial(Strict):
    """No client-selected SQL, amounts, isolation settings or connection details."""


class Question(Replay):
    question: str = Field(min_length=2, max_length=320)
    model: bool = False

    @field_validator("question")
    @classmethod
    def clean(cls, value):
        if not value.strip() or not value.isprintable():
            raise ValueError("Use a single line")
        return value


@router.get("/options")
def options():
    return {
        "model": bool(os.environ.get("RI_ASSISTANT_PORT")),
        "domains": list(lab.TRIALS),
    }


@router.post("/run")
def run(body: Replay):
    try:
        return archive.show(body.domain, body.index)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "The measured benchmark changed.") from exc


@router.post("/refunds")
def refund_trial(body: RefundTrial, actor: Actor, response: Response):
    if not actor.review:
        raise HTTPException(403, "Reviewer access required for database trials.")
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return refunds.run()
    except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
        raise HTTPException(
            503, "The local database could not verify all twelve trials."
        ) from exc


@router.post("/race")
def race(body: race14.Schedule, actor: Actor, response: Response):
    if not actor.review:
        raise HTTPException(403, "Reviewer access required for database trials.")
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return race14.run(body)
    except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
        raise HTTPException(
            503, "PostgreSQL could not verify the selected schedule."
        ) from exc


@router.post("/ask")
def ask(body: Question):
    try:
        return answer(body.domain, body.index, body.question, body.model)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Current evidence failed verification.") from exc


@router.get("/bundle.zip")
def bundle():
    try:
        content = archive.package()
    except (OSError, ValueError) as exc:
        raise HTTPException(503, "Current evidence failed verification.") from exc
    return Response(
        content,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="release-investigation.zip"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/regression.zip")
def regression_bundle():
    """Serve the checked Java example. This endpoint never executes a build."""
    from scripts.regression129 import package

    try:
        content = package()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        raise HTTPException(503, "Java evidence could not be verified.") from exc
    return Response(
        content,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="LOAN-14-investigation.zip"',
            "Cache-Control": "no-store",
        },
    )
