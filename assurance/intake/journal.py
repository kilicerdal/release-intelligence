"""Append one policy-checked event per transaction. Rebuild decisions at event time."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from access import Identity as Actor

from .evidence import Identity, Name, Packet, Strict, assess, canonical

ROLES = ["QA", "Engineering"]


class Decision(Strict):
    previous: int = Field(ge=1)
    role: Literal["QA", "Engineering"]
    reviewer: Identity
    reason: Name
    kind: Literal["Dependency", "Risk", "Approve", "Hold", "Evidence"]
    subject: str = Field(default="", max_length=75)
    available: bool | None = None
    reference: str | None = Field(default=None, pattern=r"^[a-f0-9-]{36}$")
    owner: Identity | None = None
    hours: int | None = Field(default=None, ge=1, le=72)
    report: str | None = Field(default=None, min_length=1, max_length=256_000)


def authorize(actor: Actor, *, write=False):
    if not actor.permits("intake") or (write and not actor.review):
        raise HTTPException(403, "Intake project permission required")


def roles(actor: Actor):
    return [
        role
        for role in ROLES
        if actor.review and actor.permits("intake-" + role.lower())
    ]


def project(events, now):
    """Replay only the prefix visible at this instant. Expiry is exclusive."""
    approvals, risks, upstream = {}, {}, {}
    evidence = hold = None
    for _, stamp, body in events:
        if stamp > now:
            break
        kind = body["kind"]
        if kind in ("Open", "Evidence"):
            evidence = body["evidence"]
            upstream, risks, approvals, hold = {}, {}, {}, None
        elif kind == "Dependency":
            upstream[body["subject"]] = body
            approvals.clear()
        elif kind == "Risk":
            risks[body["subject"]] = body
            approvals.clear()
        elif kind == "Hold":
            approvals.clear()
            hold = body
        elif kind == "Approve":
            if hold and body["role"] == hold["role"]:
                hold = None
            approvals[body["role"]] = body
        else:
            raise ValueError("Unrecognized journal entry")
    if not evidence:
        raise HTTPException(404, "No evidence existed at that time")
    pending = [
        key
        for key in evidence["policy"]["dependencies"]
        if not upstream.get(key, {}).get("available")
    ]
    open_risks = [
        key
        for key in evidence["risks"]
        if key not in risks or datetime.fromisoformat(risks[key]["until"]) <= now
    ]
    blocks = [
        *evidence["hard"],
        *[f"Confirm {key}" for key in pending],
        *[
            f"{key} acceptance expired" if key in risks else f"Resolve risk on {key}"
            for key in open_risks
        ],
    ]
    complete = all(role in approvals for role in ROLES)
    distinct = len({a["reviewer"].casefold() for a in approvals.values()}) == 2
    if blocks:
        approvals.clear()
    return {
        "evidence": evidence,
        "upstream": upstream,
        "risks": risks,
        "approvals": approvals,
        "hold": hold,
        "blocks": blocks,
        "state": "Blocked"
        if blocks or hold
        else "Cleared"
        if complete and distinct
        else "Waiting",
    }


def decision(actor: Actor, state, cmd: Decision, now: datetime):
    authorize(actor, write=True)
    if cmd.role not in roles(actor) or actor.user and actor.user != cmd.reviewer:
        raise HTTPException(403, "Use your own provisioned review role and identity")
    if len(cmd.reason.strip()) < 10:
        raise ValueError("Document the reason in at least ten characters")
    entry = cmd.model_dump(exclude={"previous", "report"}, exclude_none=True)
    entry["authenticated"] = bool(actor.user)
    data = state["evidence"]
    if (
        (cmd.kind == "Dependency") != (cmd.available is not None)
        or (cmd.reference is not None and cmd.kind != "Dependency")
        or (cmd.kind == "Risk") != (cmd.owner is not None)
        or (cmd.kind == "Risk") != (cmd.hours is not None)
        or (cmd.kind in ("Dependency", "Risk")) != bool(cmd.subject)
        or (cmd.kind == "Evidence") != (cmd.report is not None)
    ):
        raise ValueError("The supplied details do not match the action")
    if cmd.kind == "Dependency":
        if (
            cmd.role != "Engineering"
            or cmd.subject not in data["policy"]["dependencies"]
        ):
            raise ValueError("Engineering must confirm a declared upstream version")
    elif cmd.kind == "Risk":
        if cmd.role != "QA" or cmd.subject not in data["risks"]:
            raise ValueError("Only QA can accept an advisory skip")
        entry["until"] = (now + timedelta(hours=cmd.hours)).isoformat()
    elif cmd.kind == "Approve":
        if state["blocks"]:
            raise ValueError("Resolve outstanding blocks before approving")
        if cmd.role in state["approvals"]:
            raise ValueError("This role already approved the current evidence")
        if any(
            a["reviewer"].casefold() == cmd.reviewer.casefold()
            for a in state["approvals"].values()
        ):
            raise ValueError("Two distinct reviewers are required")
    elif cmd.kind == "Evidence":
        if data["github"]:
            raise ValueError("Start a new GitHub import for a new workflow run")
        packet = Packet(
            policy=data["policy"],
            changed=data["changed"],
            revision=data["revision"],
            report=cmd.report,
        )
        entry["evidence"] = assess(packet)
        if entry["evidence"]["reportDigest"] == data["reportDigest"]:
            raise ValueError("Choose a different report for this revision")
    return entry


def event_body(ticket, events, now, entry):
    previous = events[-1][2]["seal"] if events else None
    signature = canonical(
        [str(ticket), len(events) + 1, now.isoformat(), previous, entry]
    )
    return {**entry, "seal": signature}


def _load(db, ticket):
    rows = db.execute(
        "SELECT position, stamp, body FROM intake_events WHERE ticket=%s ORDER BY position",
        (ticket,),
    ).fetchall()
    events = []
    for position, stamp, body in rows:
        instant = stamp.astimezone(UTC)
        entry = {k: v for k, v in body.items() if k != "seal"}
        if (
            position != len(events) + 1
            or events
            and instant <= events[-1][1]
            or event_body(ticket, events, instant, entry) != body
        ):
            raise HTTPException(409, "Journal integrity check failed")
        events.append((position, instant, body))
    if not events:
        raise HTTPException(404, "Unknown review")
    return events


def _append(db, ticket, events, now, entry):
    if events and now <= events[-1][1]:
        raise HTTPException(409, "Server clock changed. Retry the review.")
    body = event_body(ticket, events, now, entry)
    pos = len(events) + 1
    db.execute(
        "INSERT INTO intake_events(ticket,position,stamp,body) VALUES(%s,%s,%s,%s)",
        (ticket, pos, now, Jsonb(body)),
    )
    events.append((pos, now, body))


def _clock(db):
    return db.execute("SELECT clock_timestamp()").fetchone()[0].astimezone(UTC)


def linked(db, reference, subject, parent, authenticated, now):
    """Bind one exact upstream release to an approved, independent review."""
    events = [e for e in _load(db, UUID(reference)) if e[1] <= now]
    state = project(events, now)
    proof = state["evidence"]
    service, version = subject.split("@")
    owner = parent["policy"]["repo"].split("/")[0]
    if (
        proof["policy"]["dependencies"]
        or proof["policy"]["repo"].lower() != f"{owner}/{service}".lower()
        or proof["revision"] != version
        or events[0][2]["authenticated"] != authenticated
    ):
        raise ValueError(
            "Choose a standalone review for this owner, service, version and access mode"
        )
    return events[-1][0], state


def evaluate(db, events, now):
    state = project(events, now)
    state["linkedExpiries"] = []
    for key, entry in state["upstream"].items():
        if not entry.get("reference") or not entry["available"]:
            continue
        position, current = linked(
            db, entry["reference"], key, state["evidence"], entry["authenticated"], now
        )
        if position != entry["sourcePosition"] or current["state"] != "Cleared":
            state["blocks"].append(
                f"Recheck {key} after its upstream review changed or expired"
            )
            state["approvals"].clear()
            state["state"] = "Blocked"
            state["upstream"][key] = {**entry, "stale": True}
        else:
            state["linkedExpiries"].extend(
                v["until"] for v in current["risks"].values()
            )
    return state


def render(ticket, actor, events, now, position=None, at=None, *, db=None):
    if position is not None and at is not None:
        raise ValueError("Choose a position or time")
    if position is not None:
        if not 1 <= position <= len(events):
            raise HTTPException(404, "No event at this position")
        at = events[position - 1][1]
    if at is not None and (at.tzinfo is None or at > now):
        raise ValueError("Choose a past time with an offset")
    instant = at.astimezone(UTC) if at else now
    visible = [e for e in events if e[1] <= instant]
    state = evaluate(db, visible, instant)
    return {
        **state,
        "id": str(ticket),
        "at": instant.isoformat(),
        "historical": at is not None,
        "position": len(visible),
        "latest": len(events),
        "user": actor.user,
        "roles": roles(actor),
        "timeline": [
            {
                "position": pos,
                "at": stamp.isoformat(),
                **{k: v for k, v in body.items() if k != "evidence"},
            }
            for pos, stamp, body in visible
        ],
    }


def open_review(db, actor, evidence):
    authorize(actor, write=True)
    ticket, events, now = uuid4(), [], _clock(db)
    _append(
        db,
        ticket,
        events,
        now,
        {
            "kind": "Open",
            "evidence": evidence,
            "reviewer": actor.user or "local",
            "authenticated": bool(actor.user),
        },
    )
    return render(ticket, actor, events, now)


def view(db, ticket: UUID, actor, position=None, at=None):
    authorize(actor)
    db.execute(
        "SELECT pg_advisory_xact_lock_shared(hashtextextended('intake.review', 0))"
    )
    events = _load(db, ticket)
    if events[0][2]["authenticated"] and not actor.user:
        raise HTTPException(
            403, "Restore the authenticated workspace to read this review"
        )
    return render(ticket, actor, events, _clock(db), position, at, db=db)


def amend(db, ticket: UUID, actor, cmd: Decision):
    authorize(actor, write=True)
    # Serialize small local reviews with dependency changes, including cross-ticket holds.
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended('intake.review', 0))")
    events = _load(db, ticket)
    now = _clock(db)
    if len(events) != cmd.previous:
        raise HTTPException(
            409, "New evidence or a decision arrived. Refresh the review."
        )
    if bool(actor.user) != events[0][2]["authenticated"]:
        raise HTTPException(
            409, "Start a fresh review after switching authentication modes"
        )
    if len(events) >= 250:
        raise HTTPException(409, "Review history is full. Open a new review.")
    state = evaluate(db, events, now)
    entry = decision(actor, state, cmd, now)
    if cmd.kind == "Dependency":
        prior = next(
            (
                item["reference"]
                for _, _, item in events
                if item.get("reference") and item["subject"] == cmd.subject
            ),
            None,
        )
        if prior and cmd.reference and prior != cmd.reference:
            raise ValueError("This dependency is bound to a different review")
        reference = prior or cmd.reference
        if reference:
            position, active = linked(
                db, reference, cmd.subject, state["evidence"], bool(actor.user), now
            )
            if cmd.available and active["state"] != "Cleared":
                raise ValueError("The upstream review still requires approval")
            entry.update(reference=reference, sourcePosition=position)
    _append(db, ticket, events, now, entry)
    return render(ticket, actor, events, now, db=db)
