"""Execute one seat command against the state of a fictional box office."""

from dataclasses import dataclass
from enum import StrEnum


class Build(StrEnum):
    CANDIDATE = "Candidate"
    OWNER = "Owner check"
    FIXED = "Hold ID check"


@dataclass(frozen=True)
class Seat:
    customer: str | None = None
    hold: str | None = None
    deadline: int | None = None
    sold: bool = False


@dataclass(frozen=True)
class Command:
    second: int
    action: str
    customer: str
    hold: str

    def __post_init__(self):
        if (
            self.second < 0
            or self.action not in {"Reserve", "Confirm", "Expire"}
            or not self.customer
            or not self.hold
        ):
            raise ValueError("Invalid seat command")


def transition(seat: Seat, cmd: Command, build: Build) -> tuple[Seat, str]:
    """Windows last 300 s. Hold IDs are unique within the reservation stream."""
    same_owner = seat.customer == cmd.customer
    matches = same_owner and cmd.hold == seat.hold
    active = seat.deadline is not None and cmd.second < seat.deadline
    if seat.sold:
        if cmd.action == "Confirm" and matches:
            return seat, "Same ticket"
        return seat, "Already sold"
    if cmd.action == "Reserve":
        if active:
            return seat, "Same hold" if matches else "Unavailable"
        return Seat(cmd.customer, cmd.hold, cmd.second + 300), "Reserved"
    if cmd.action == "Confirm":
        if not matches:
            return seat, "No matching hold"
        if not active:
            return Seat(), "Expired"
        return Seat(cmd.customer, cmd.hold, sold=True), "Ticket issued"

    # An expiry job can arrive after another customer acquires the same seat.
    if seat.hold is None:
        return seat, "Ignored"
    if build == Build.FIXED and (not matches or active):
        return seat, "Ignored"
    if build == Build.OWNER and not same_owner:
        return seat, "Ignored"
    return Seat(), "Released"
