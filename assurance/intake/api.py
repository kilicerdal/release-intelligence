"""Private intake endpoints. Parse bounded JSON without reflecting report contents."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import ValidationError

from access import Identity, authenticate
from analysis_engine import connect

from .evidence import Packet, assess, decode, inventory
from .integrity import controls
from .journal import Decision, amend, authorize, open_review, view

router = APIRouter(prefix="/intake")
basic = HTTPBasic(auto_error=False)


def identify(
    response: Response,
    credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)],
):
    actor = authenticate(credentials)
    authorize(actor)
    response.headers["Cache-Control"] = "private, no-store"
    return actor


Actor = Annotated[Identity, Depends(identify)]


async def bounded(request: Request):
    if (
        request.headers.get("content-type", "").split(";")[0].lower()
        != "application/json"
    ):
        raise HTTPException(415, "Send JSON data")
    content = bytearray()
    async for block in request.stream():
        if len(content) + len(block) > 800_000:
            raise HTTPException(413, "Use a smaller evidence bundle")
        content.extend(block)
    try:
        data = decode(content.decode())
        if not isinstance(data, dict):
            raise HTTPException(422, "Expected an object")
        return data
    except ValueError:
        raise HTTPException(422, "Expected a JSON object with unique keys") from None


Body = Annotated[dict, Depends(bounded)]


def checked(operation):
    try:
        return operation()
    except ValidationError as exc:
        error = exc.errors(include_input=False)[0]
        fields = {
            *Packet.model_fields,
            *Decision.model_fields,
            "requirements",
            "tests",
            "paths",
            "key",
            "repo",
            "title",
            "workflow",
            "severity",
            "dependencies",
        }
        field = ".".join(
            str(part)
            for part in error["loc"]
            if part in fields or isinstance(part, int)
        )
        message = error["msg"].removeprefix("Value error, ")
        raise HTTPException(422, f"{field or 'Input'} · {message}") from None
    except (UnicodeError, RecursionError):
        raise HTTPException(422, "Check the file encoding and nesting") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get("/integrity")
def integrity(actor: Actor):
    return controls()


@router.post("/inventory")
def inspect(actor: Actor, body: Body):
    if set(body) != {"report"} or not isinstance(body["report"], str):
        raise HTTPException(422, "Choose one JUnit report")
    return checked(lambda: inventory(body["report"]))


@router.post("/preview")
def preview(actor: Actor, body: Body):
    return checked(lambda: assess(Packet.model_validate(body)))


@router.post("/open", status_code=201)
def create(actor: Actor, body: Body):
    authorize(actor, write=True)
    evidence = preview(actor, body)
    with connect() as db:
        return open_review(db, actor, evidence)


@router.get("/{ticket:uuid}")
def read(
    ticket: UUID, actor: Actor, position: int | None = None, at: datetime | None = None
):
    with connect() as db:
        return checked(lambda: view(db, ticket, actor, position, at))


@router.post("/{ticket:uuid}", status_code=201)
def update(ticket: UUID, actor: Actor, body: Body):
    cmd = checked(lambda: Decision.model_validate(body))
    with connect() as db:
        return checked(lambda: amend(db, ticket, actor, cmd))


@router.post("/policy")
def check_policy(actor: Actor, body: Body):
    from .evidence import Policy

    if set(body) != {"text"} or not isinstance(body["text"], str):
        raise HTTPException(422, "Choose a JSON policy")
    return checked(lambda: Policy.model_validate(decode(body["text"])))
