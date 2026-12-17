"""Private read-only reporting projections."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.action_api import database
from app.api import Repo, require_key
from app.handover import decode
from app.security import masked

router = APIRouter(
    prefix="/crm", tags=["CRM reporting"], dependencies=[Depends(require_key("crm"))]
)


@router.get("/overview")
def overview(
    repo: Repo, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0)
):
    """One row per lead with current counts and latest activity."""
    with database(repo).transaction() as tx:
        return [
            dict(row)
            for row in tx.execute(
                """
            select l.id,l.source,l.classification,l.status,l.score,l.created_at,l.updated_at,
            (select count(*) from human_reviews where lead_id=l.id and resolved_at is null) reviews,
            (select count(*) from meetings where lead_id=l.id and provider='leadflow_demo' and state='booked') bookings,
            (select count(*) from outbound_actions where lead_id=l.id and details is not null and state='pending') pending,
            (select count(*) from outbound_actions where lead_id=l.id and details is not null and state='failed') failed,
            a.kind activity,a.created_at activity_at from leads l left join activities a on a.id=(
                select id from activities where lead_id=l.id order by created_at desc,id desc limit 1)
            order by l.created_at desc,l.id limit %s offset %s""",
                (limit, offset),
            )
        ]


@router.get("/bookings")
def bookings(
    repo: Repo, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0)
):
    """Simulated meeting history including cancellations."""
    with database(repo).transaction() as tx:
        return [
            dict(row)
            for row in tx.execute(
                """
        select id,lead_id,provider,starts_at,state,created_at,details->>'conversation_id' as conversation_id
        from meetings where provider='leadflow_demo' order by created_at desc,id limit %s offset %s""",
                (limit, offset),
            )
        ]


@router.get("/audit")
def audit(
    repo: Repo,
    lead_id: UUID | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Allowlisted trace metadata without messages, notes or evidence excerpts."""
    result = []
    with database(repo).transaction() as tx:
        rows = tx.execute(
            """select id,lead_id,created_at,source,event_id,decision,action,model_version,prompt_version,
            qualification_attempt,masked_output from audit_logs """
            + ("where lead_id=%s " if lead_id else "")
            + "order by created_at desc,id limit %s offset %s",
            ((str(lead_id),) if lead_id else ()) + (limit, offset),
        )
        for row in rows:
            data = dict(row)
            attempt = decode(data.pop("qualification_attempt")) or {}
            output = decode(data.pop("masked_output"))
            meta = attempt or (output if isinstance(output, dict) else {})
            data["event_id"] = masked(data["event_id"])
            result.append(
                dict(
                    data,
                    trace_id=meta.get("trace_id"),
                    latency_ms=meta.get("latency_ms"),
                    retry_count=attempt.get("retry_count"),
                    tokens=(attempt.get("usage") or {}).get("total_token_count"),
                    failure=attempt.get("error"),
                )
            )
    return result
