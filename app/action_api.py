"""Authenticated single-team simulator operations. No client-selected templates or scores."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from app.api import Queue, Repo, require_key
from app.booking import Automation
from app.crm import read_lead
from app.handover import control, decode, edit_review, review_view
from app.qualification_store import QualifyingRepository
from app.security import CONTACT, SECRET
from app.worker import Worker, action_view

router = APIRouter(
    tags=["Simulated actions and human review"],
    dependencies=[Depends(require_key("crm"))],
)
Owner = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_.-]{1,40}$")]


class Operator(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    owner: Owner = Field(examples=["demo.operator"])


class Consent(Operator):
    verified: StrictBool = Field(
        description="Operator has verified a fresh, explicit customer opt-in.",
        examples=[True],
    )


class Resolution(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    notes: str = Field(
        min_length=3,
        max_length=400,
        examples=["Reviewed with the customer. Keep automation paused."],
    )

    @field_validator("notes")
    @classmethod
    def safe(cls, text):
        if (
            SECRET.search(text)
            or CONTACT.search(text)
            or "@" in text
            or not text.isprintable()
            or len(text.strip()) < 3
        ):
            raise ValueError("Use sanitized review notes")
        return text.strip()


def database(repo):

    return repo.db if isinstance(repo, QualifyingRepository) else repo


def guarded(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ValueError:
        raise HTTPException(409, "operation_not_permitted") from None


def require_clear(queue):
    if any(queue.counts()):
        raise HTTPException(409, "recovery_required")


@router.get("/errors")
def errors(
    queue: Queue, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)
):
    """Encrypted local recovery queue, oldest first. Never returns payloads."""
    return queue.inspect(limit, offset)


@router.post("/errors/{error_id}/retry")
def retry(error_id: UUID, queue: Queue, repo: Repo):
    """Replay only the oldest eligible capture. Success resolves it after durable completion."""
    if not queue.replay(repo, limit=1, error_id=error_id.hex):
        raise HTTPException(409, "not_eligible_or_still_pending")
    return {"error_id": error_id.hex, "status": "resolved"}


@router.post("/errors/{error_id}/resolve")
def reconcile(error_id: UUID, queue: Queue, repo: Repo):
    """Resolve an uncertain acknowledgement only if the matching event is durable. No execution."""
    if not queue.reconcile(
        database(repo), error_id.hex, isinstance(repo, QualifyingRepository)
    ):
        raise HTTPException(409, "completion_unverified")
    return {"error_id": error_id.hex, "status": "resolved"}


@router.get("/leads/{lead_id}/actions")
def lead_actions(lead_id: UUID, repo: Repo):
    """Outbox and simulated delivery history, including conversation IDs and rendered text."""
    with database(repo).transaction() as tx:
        read_lead(tx, str(lead_id))
        return [
            action_view(r)
            for r in tx.execute(
                """select * from outbound_actions where lead_id=%s and details is not null
            order by created_at,idempotency_key""",
                (str(lead_id),),
            )
        ]


@router.get("/actions")
def actions(
    repo: Repo,
    state: Literal["pending", "failed", "sent", "cancelled"] = "pending",
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Inspect due or future work by storage state. Sent includes completed timers."""
    with database(repo).transaction() as tx:
        return [
            action_view(r)
            for r in tx.execute(
                """select * from outbound_actions where state=%s and details is not null
            order by due_at,idempotency_key limit %s offset %s""",
                (state, limit, offset),
            )
        ]


@router.post("/actions/process")
def process_due(request: Request, repo: Repo, lead_id: UUID, queue: Queue):
    """Local/test demo only. Process due work for one lead without bypassing deadlines or safety checks."""
    cfg = request.app.state.settings
    if cfg.leadflow_env not in ("local", "test") or not cfg.leadflow_actions_enabled:
        raise HTTPException(403, "demo_processing_disabled")
    require_clear(queue)
    db = database(repo)
    db.get(lead_id)
    return {"simulated": True, "processed": Worker(db, cfg).run_once(lead_id=lead_id)}


@router.get("/leads/{lead_id}/booking")
def booking(lead_id: UUID, repo: Repo):
    """Current invitation state, offered UTC slots and simulated booking history."""
    with database(repo).transaction() as tx:
        lead = read_lead(tx, str(lead_id))
        meetings = []
        for r in tx.execute(
            "select * from meetings where lead_id=%s and provider='leadflow_demo' order by created_at",
            (str(lead_id),),
        ):
            meetings.append({**dict(r), "details": decode(r["details"])})
        return {"conversation": lead.automation or Automation(), "meetings": meetings}


@router.get("/reviews")
def reviews(
    repo: Repo,
    resolved: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Open or resolved reviews. Critical escalations sort first."""
    with database(repo).transaction() as tx:
        return [
            review_view(r)
            for r in tx.execute(
                """select * from human_reviews where (resolved_at is not null)=%s
            order by case when details->>'priority'='urgent' then 0 else 1 end,created_at,id limit %s offset %s""",
                (resolved, limit, offset),
            )
        ]


@router.get("/reviews/{review_id}")
def review(review_id: UUID, repo: Repo):
    with database(repo).transaction() as tx:
        row = tx.execute(
            "select * from human_reviews where id=%s", (str(review_id),)
        ).fetchone()
        if not row:
            raise KeyError()
        return review_view(row)


@router.post("/reviews/{review_id}/assign")
def assign(review_id: UUID, body: Operator, repo: Repo):
    return guarded(edit_review, database(repo), review_id, owner=body.owner)


@router.post("/reviews/{review_id}/resolve")
def resolve(review_id: UUID, body: Resolution, repo: Repo):
    """Record sanitized notes. Resolution never releases automation."""
    return guarded(edit_review, database(repo), review_id, notes=body.notes)


@router.post("/leads/{lead_id}/takeover")
def takeover(lead_id: UUID, body: Operator, repo: Repo) -> Automation:
    return guarded(control, database(repo), lead_id, "takeover", body.owner)


@router.post("/leads/{lead_id}/release")
def release(lead_id: UUID, body: Operator, repo: Repo, queue: Queue) -> Automation:
    """Explicitly release a lead with no open reviews or pending qualification. No old work is resent."""
    require_clear(queue)
    return guarded(control, database(repo), lead_id, "release", body.owner)


@router.post("/leads/{lead_id}/reconsent")
def reconsent(lead_id: UUID, body: Consent, repo: Repo, queue: Queue) -> Automation:
    """Record verified re-consent after opt-out. A separate release and a fresh inbound event are required."""
    require_clear(queue)
    return guarded(
        control, database(repo), lead_id, "reconsent", body.owner, body.verified
    )
