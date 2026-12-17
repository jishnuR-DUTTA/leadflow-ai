from enum import StrEnum


class Status(StrEnum):
    NEW = "New"
    QUALIFYING = "Qualifying"
    SCORED = "Scored"
    SENT = "Follow-up Sent"
    REVIEW = "Handed Over"
    PARKED = "Parked"
    CLOSED = "Closed"
    OUT = "Opted-out"


_ALLOWED = {
    Status.NEW: {Status.QUALIFYING, Status.CLOSED},
    Status.QUALIFYING: {Status.SCORED, Status.CLOSED},
    Status.SCORED: {Status.SENT, Status.PARKED, Status.CLOSED},
    Status.SENT: {Status.PARKED, Status.CLOSED},
    Status.PARKED: {Status.CLOSED},
    Status.REVIEW: {Status.CLOSED},
    Status.CLOSED: set(),
    Status.OUT: set(),
}


def check_transition(
    old: Status,
    new: Status,
    reply: bool = False,
    *,
    operator_release: bool = False,
    verified_consent: bool = False,
) -> None:
    if new == Status.QUALIFYING and (
        (old == Status.OUT and verified_consent)
        or (old == Status.REVIEW and operator_release)
    ):
        return
    if old == new:
        return
    if old != Status.OUT:
        if new in _ALLOWED[old] or new in (Status.REVIEW, Status.OUT):
            return
        if reply and new == Status.QUALIFYING and old != Status.REVIEW:
            return
    raise ValueError(f"Illegal transition from {old} to {new}")
