"""Restricted to the built-in synthetic workload. No file paths or arbitrary tests."""

from threading import BoundedSemaphore

from fastapi import APIRouter, Depends, HTTPException, Response

from assurance import forensics
from assurance.lab.api import access

from .selection import measure

router = APIRouter(prefix="/incident", dependencies=[Depends(access)])
capacity = BoundedSemaphore(2)


def available():
    if not capacity.acquire(blocking=False):
        raise HTTPException(
            429, "Two replays are already running. Please retry shortly."
        )
    try:
        yield
    finally:
        capacity.release()


@router.get("/replay.zip", dependencies=[Depends(available)])
def download():
    return Response(
        forensics.bundle(),
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="ri-replay.zip"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/shadow", dependencies=[Depends(available)])
def shadow():
    return measure(["receipt", "individual", "serial"])
