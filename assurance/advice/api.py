"""Bounded Northstar practice exercises. No browser study records or AI calls."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from assurance.lab.api import access
from assurance.proofs import Strict

from .audit import claims, regression
from .protocol import CASES, schedule
from .results import report

router = APIRouter(prefix="/advice", dependencies=[Depends(access)])


class Exercise(Strict):
    task: Literal["claim", "duplicate", "rejection"]
    case: int = Field(default=0, ge=0, lt=len(CASES))
    arm: Literal["original", "changed", "cosmetic"] = "original"
    raw: str = Field(min_length=1, max_length=2048)


@router.get("/report")
def audit():
    try:
        return report()
    except (KeyError, ValueError, TypeError, OSError) as error:
        raise HTTPException(
            503, "The frozen model evidence could not be verified."
        ) from error


@router.post("/practice")
def practice(body: Exercise):
    try:
        if body.task == "claim":
            cards = [q for q in schedule() if q["arm"] == body.arm]
            return claims(body.raw, cards[body.case]["evidence"])
        return regression(body.raw, body.task)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
