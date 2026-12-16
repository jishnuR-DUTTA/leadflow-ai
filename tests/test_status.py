import pytest

from app.status import Status, check_transition


def test_lifecycle():
    for old in Status:
        check_transition(old, Status.OUT)
        if old != Status.OUT:
            check_transition(old, Status.REVIEW)
    for target in Status:
        if target != Status.OUT:
            with pytest.raises(ValueError):
                check_transition(Status.OUT, target, reply=True)
    for old in (Status.SENT, Status.SCORED, Status.PARKED, Status.CLOSED):
        check_transition(old, Status.QUALIFYING, reply=True)
        with pytest.raises(ValueError):
            check_transition(old, Status.QUALIFYING)
    for old, target in [
        (Status.NEW, Status.SENT),
        (Status.REVIEW, Status.SCORED),
        (Status.CLOSED, Status.NEW),
        (Status.SENT, Status.SCORED),
    ]:
        with pytest.raises(ValueError):
            check_transition(old, target)
