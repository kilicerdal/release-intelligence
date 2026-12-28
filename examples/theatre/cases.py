"""Independent observable expectations for seat A12, fixed before execution."""

from dataclasses import asdict, dataclass

from .reservations import Build, Command, Seat, transition


@dataclass(frozen=True)
class Case:
    key: str
    title: str
    rule: str
    commands: tuple[Command, ...]
    expected: tuple[str, ...]
    final: Seat


FIRST = Command(0, "Reserve", "Jo", "H1")
CLEANUP = Command(312, "Expire", "Jo", "H1")
NEXT = Command(300, "Reserve", "Kai", "H2")
BUY = Command(315, "Confirm", "Kai", "H2")
KAI = Seat("Kai", "H2", sold=True)
JO = Seat("Jo", "H1", sold=True)
CASES = (
    Case(
        "BOX-01",
        "Delayed expiry",
        "Jo’s delayed expiry must leave Kai’s newer hold intact.",
        (FIRST, NEXT, CLEANUP, BUY),
        ("Reserved", "Reserved", "Ignored", "Ticket issued"),
        KAI,
    ),
    Case(
        "BOX-02",
        "Same customer",
        "A customer can hold the seat again with a new hold ID.",
        (
            FIRST,
            Command(300, "Reserve", "Jo", "H2"),
            CLEANUP,
            Command(315, "Confirm", "Jo", "H2"),
        ),
        ("Reserved", "Reserved", "Ignored", "Ticket issued"),
        Seat("Jo", "H2", sold=True),
    ),
    Case(
        "BOX-03",
        "Early expiry",
        "An early event must preserve the full five-minute window.",
        (
            FIRST,
            Command(299, "Expire", "Jo", "H1"),
            Command(299, "Confirm", "Jo", "H1"),
        ),
        ("Reserved", "Ignored", "Ticket issued"),
        JO,
    ),
    Case(
        "BOX-04",
        "At the deadline",
        "Confirmation at exactly 300 seconds is too late.",
        (FIRST, Command(300, "Confirm", "Jo", "H1")),
        ("Reserved", "Expired"),
        Seat(),
    ),
    Case(
        "BOX-05",
        "Competing buyers",
        "Only the current holder may confirm an active reservation.",
        (
            FIRST,
            Command(100, "Reserve", "Kai", "H2"),
            Command(150, "Confirm", "Kai", "H2"),
            Command(250, "Confirm", "Jo", "H1"),
        ),
        ("Reserved", "Unavailable", "No matching hold", "Ticket issued"),
        JO,
    ),
    Case(
        "BOX-06",
        "Lost confirmation",
        "A duplicate confirmation returns the original ticket.",
        (
            FIRST,
            Command(299, "Confirm", "Jo", "H1"),
            Command(301, "Confirm", "Jo", "H1"),
            CLEANUP,
        ),
        ("Reserved", "Ticket issued", "Same ticket", "Already sold"),
        JO,
    ),
    Case(
        "BOX-07",
        "Repeated expiry",
        "An expired, unclaimed seat is released once.",
        (FIRST, CLEANUP, Command(313, "Expire", "Jo", "H1")),
        ("Reserved", "Released", "Ignored"),
        Seat(),
    ),
    Case(
        "BOX-08",
        "Old checkout",
        "A checkout from an older hold cannot steal the seat.",
        (
            FIRST,
            NEXT,
            Command(305, "Confirm", "Jo", "H1"),
            BUY,
            Command(320, "Reserve", "Jo", "H3"),
        ),
        ("Reserved", "Reserved", "No matching hold", "Ticket issued", "Already sold"),
        KAI,
    ),
    Case(
        "BOX-09",
        "Repeated reserve",
        "A retry preserves the original five-minute deadline.",
        (FIRST, Command(252, "Reserve", "Jo", "H1")),
        ("Reserved", "Same hold"),
        Seat("Jo", "H1", 300),
    ),
)


def execute(case: Case, build: Build) -> dict:
    state = Seat()
    observed = []
    for cmd, expected in zip(case.commands, case.expected, strict=True):
        state, outcome = transition(state, cmd, build)
        observed.append(
            {
                **asdict(cmd),
                "outcome": outcome,
                "expected": expected,
                "seat": asdict(state),
            }
        )
    return {
        "passed": state == case.final
        and all(s["outcome"] == s["expected"] for s in observed),
        "trace": observed,
    }


def catalogue() -> dict:
    cases = [
        {
            "id": c.key,
            "title": c.title,
            "rule": c.rule,
            "expected": asdict(c.final),
            "runs": [execute(c, build) for build in Build],
        }
        for c in CASES
    ]
    return {
        "builds": [
            {"name": build.value, "passed": sum(c["runs"][i]["passed"] for c in cases)}
            for i, build in enumerate(Build)
        ],
        "cases": cases,
    }
