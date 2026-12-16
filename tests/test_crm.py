from uuid import uuid4

import pytest

from app.domain import Action, Command, Details
from app.status import Status


def event(**kwargs):
    return Command(
        source=kwargs.pop("source", "website"), event_id=str(uuid4()), **kwargs
    )


def update(key, **kwargs):
    return event(source="internal", lead_id=key, **kwargs)


def test_record(repo):
    first = event(source_id=str(uuid4()), details=Details(name="Test Person"))
    key = repo.apply(first).lead_id
    original = repo.get(key)
    assert original.status == Status.NEW and original.budget is original.score is None
    assert original.source_ids == {"website": first.source_id}
    details = Details(
        company="Example",
        location="Kochi",
        requirement="Site",
        budget="50000.50",
        currency="INR",
        timeline="May",
        decision_maker=False,
        owner="team",
        score=80,
        classification="Hot",
        confidence=0.8,
        scoring_reason="Confirmed timing",
        signals=["timing"],
    )
    repo.apply(update(key, status=Status.QUALIFYING))
    repo.apply(update(key, details=details, status=Status.SCORED))
    stored = repo.get(key)
    assert stored.name == "Test Person"
    assert stored.created_at == original.created_at < stored.updated_at
    for field, value in details.model_dump(exclude_none=True).items():
        assert getattr(stored, field) == value
    assert [a.status for a in repo.history(key)] == [
        Status.NEW,
        Status.QUALIFYING,
        Status.SCORED,
    ]


def test_cross_channel(repo):
    email = f"{uuid4()}@example.org"
    sid = str(uuid4())
    key = repo.apply(event(email=email.upper(), source_id=sid)).lead_id
    assert repo.apply(event(source_id=sid)).lead_id == key
    assert repo.apply(event(source="instagram", source_id=sid)).lead_id != key
    phone = "+91" + str(6000000000 + uuid4().int % 4000000000)
    assert (
        repo.apply(event(source="instagram", email=email, phone=phone)).lead_id == key
    )
    assert repo.apply(event(phone=phone[3:])).lead_id == key
    lead = repo.get(key)
    assert lead.source_history == ["website", "instagram"]
    assert lead.email == email and lead.phone == phone


def test_name_is_never_identity(repo):
    assert (
        len({repo.apply(event(details=Details(name="Same"))).lead_id for _ in range(2)})
        == 2
    )


def test_conflict(repo):
    email = f"{uuid4()}@example.org"
    sid = str(uuid4())
    a = repo.apply(event(email=email)).lead_id
    b = repo.apply(event(source_id=sid)).lead_id
    collision = event(email=email, source_id=sid)
    result = repo.apply(collision)
    assert result.outcome == "conflict" and result.lead_id is None
    assert repo.apply(collision).replay
    assert not repo.get(a).source_ids and repo.get(b).email is None
    assert repo.apply(event(email=email, lead_id=b)).outcome == "conflict"
    assert repo.apply(event(email=f"other{email}", source_id=sid)).lead_id == b
    assert repo.apply(event(email=f"new{email}", source_id=sid)).outcome == "conflict"
    with repo.transaction() as tx:
        rows = tx.execute(
            "select reason from human_reviews where event_id=%s", (collision.event_id,)
        ).fetchall()
        assert len(rows) == 1 and rows[0]["reason"] == "identity_conflict"


def test_replay_and_rollback(repo):
    cmd = event(action=Action(key=str(uuid4()), kind="clarification"))
    result = repo.apply(cmd)
    assert repo.apply(cmd).replay and len(repo.history(result.lead_id)) == 1
    with pytest.raises(ValueError, match="Event ID"):
        repo.apply(cmd.model_copy(update={"sensitive": True}))
    invalid = event(action=cmd.action, source_id=str(uuid4()))
    with pytest.raises(ValueError, match="Action key"):
        repo.apply(invalid)
    with repo.transaction() as tx:
        for table, field, value in [
            ("webhook_events", "event_id", invalid.event_id),
            ("lead_identities", "value", invalid.source_id),
        ]:
            assert not tx.execute(
                f"select 1 from {table} where {field}=%s", (value,)
            ).fetchone()
    assert not repo.apply(invalid.model_copy(update={"action": None})).replay


def test_optout_and_sensitive_review(repo):
    action = Action(key=str(uuid4()), kind="clarification")
    key = repo.apply(event(action=action)).lead_id
    review = update(key, sensitive=True)
    repo.apply(review)
    assert repo.get(key).status == Status.REVIEW
    repo.apply(update(key, status=Status.OUT))
    repo.apply(update(key, action=Action(key=str(uuid4()), kind="booking")))
    with pytest.raises(ValueError):
        repo.apply(update(key, status=Status.QUALIFYING, reply=True))
    assert repo.get(key).opted_out
    with repo.transaction() as tx:
        actions = tx.execute(
            "select state from outbound_actions where lead_id=%s", (str(key),)
        ).fetchall()
        assert len(actions) == 1 and actions[0]["state"] == "cancelled"
        assert (
            tx.execute(
                "select reason from human_reviews where lead_id=%s", (str(key),)
            ).fetchone()["reason"]
            == "sensitive"
        )


def test_reply(repo):
    key = repo.apply(event()).lead_id
    for state in (Status.QUALIFYING, Status.SCORED, Status.SENT, Status.PARKED):
        repo.apply(update(key, status=state))
    with pytest.raises(ValueError):
        repo.apply(update(key, status=Status.QUALIFYING))
    repo.apply(update(key, status=Status.QUALIFYING, reply=True))
    assert repo.get(key).status == Status.QUALIFYING
