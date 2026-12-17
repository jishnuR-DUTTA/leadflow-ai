"""Authenticated capture and single-team CRM API."""

import secrets
import sqlite3
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import (
    APIRouter,
    Body,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ValidationError

from app import persistence
from app.capture import InstagramPayload, ReplyPayload, WebsitePayload, as_command
from app.crm import DatabaseUnavailable, Repository
from app.domain import Activity, Lead, NormalizedLeadEvent, Result
from app.error_queue import LocalQueue


class Problem(BaseModel):
    detail: str


def require_key(scope: str):
    header = APIKeyHeader(
        name="X-API-Key",
        scheme_name=scope,
        auto_error=False,
        description=f"Use LEADFLOW_{scope.upper()}_KEY from the backend environment.",
    )

    def check(request: Request, key: str | None = Depends(header)) -> None:
        settings = request.app.state.settings
        expected = getattr(settings, f"leadflow_{scope}_key")
        if (
            not expected
            or len(expected.get_secret_value()) < 32
            or settings.leadflow_webhook_key == settings.leadflow_crm_key
        ):
            raise HTTPException(503, "access_not_configured")
        if not key or not secrets.compare_digest(
            key.encode(), expected.get_secret_value().encode()
        ):
            raise HTTPException(401, "invalid_api_key")

    return check


def get_repository(request: Request) -> Repository:
    try:
        return persistence.workflow(request.app.state.settings)
    except ValueError:
        raise HTTPException(503, "database_not_configured") from None


def get_queue(request: Request) -> LocalQueue:
    try:
        return persistence.queue(request.app.state.settings)
    except (ValueError, TypeError, OSError, sqlite3.Error):
        raise HTTPException(503, "queue_unavailable") from None


Repo = Annotated[Repository, Depends(get_repository)]
Queue = Annotated[LocalQueue, Depends(get_queue)]
errors = {code: {"model": Problem} for code in (401, 404, 409, 422, 503)}
receipts = {
    **errors,
    200: {"model": Result, "description": "Previously processed event"},
    202: {"model": Result, "description": "Durably queued for replay"},
    409: {
        "model": Result | Problem,
        "description": "Identity review or reused event ID",
    },
}
hooks = APIRouter(
    prefix="/webhooks",
    tags=["Simulated webhooks"],
    dependencies=[Depends(require_key("webhook"))],
)
crm = APIRouter(
    prefix="/leads", tags=["Private CRM"], dependencies=[Depends(require_key("crm"))]
)


def process(
    event: NormalizedLeadEvent,
    repo: Repository,
    queue: LocalQueue,
    response: Response,
    lead_id: UUID | None = None,
) -> Result:
    command = as_command(event, lead_id)
    try:
        result = queue.submit(repo, command)
    except ValidationError:
        raise HTTPException(503, "storage_unavailable") from None
    except ValueError:
        raise HTTPException(409, "event_or_state_conflict") from None
    except (OSError, sqlite3.Error):
        raise HTTPException(503, "queue_unavailable") from None
    if result.outcome == "queued":
        response.status_code = 202
    elif result.outcome == "conflict":
        response.status_code = 409
    elif result.replay:
        response.status_code = 200
    return result


@hooks.post("/instagram", status_code=201, responses=receipts)
def instagram(
    payload: Annotated[
        InstagramPayload,
        Body(
            examples=[
                {
                    "event_id": "ig-100",
                    "sender_id": "sender-42",
                    "username": "demo_store",
                    "event_type": "dm",
                    "message": "Can you build an ordering site?",
                    "timestamp": "2026-12-16T10:00:00+05:30",
                    "email": "Shop@Example.org",
                }
            ]
        ),
    ],
    repo: Repo,
    queue: Queue,
    response: Response,
) -> Result:
    """Capture a simulated DM, comment or lead form. Retry with the same event ID."""
    return process(payload.normalize(), repo, queue, response)


@hooks.post("/website", status_code=201, responses=receipts)
def website(
    payload: Annotated[
        WebsitePayload,
        Body(
            examples=[
                {
                    "submission_id": "web-200",
                    "name": "Asha Demo",
                    "email": "shop@example.org",
                    "phone": "+1 202 555 0145",
                    "company": "Example Store",
                    "location": "Kochi",
                    "message": "I am the decision maker. Build a website with online payments.",
                    "budget": 50000,
                    "currency": "INR",
                    "timeline": "Within one month",
                    "consent": True,
                    "timestamp": "2026-12-16T11:00:00+05:30",
                }
            ]
        ),
    ],
    repo: Repo,
    queue: Queue,
    response: Response,
) -> Result:
    """Capture a submission with at least one contact. Explicit false consent suppresses outreach."""
    return process(payload.normalize(), repo, queue, response)


@crm.post("/{lead_id}/reply", status_code=201, responses=receipts)
def reply(
    lead_id: UUID,
    payload: Annotated[
        ReplyPayload,
        Body(
            examples=[
                {
                    "event_id": "reply-300",
                    "source": "website",
                    "conversation_id": "web-200",
                    "message": "Slot 1",
                    "timestamp": "2026-12-16T11:15:00+05:30",
                }
            ]
        ),
    ],
    repo: Repo,
    queue: Queue,
    response: Response,
) -> Result:
    """Append a reply to the opening conversation on this lead and channel. Use a new event ID."""
    return process(payload.normalize(), repo, queue, response, lead_id)


@crm.get("", responses=errors)
def list_leads(
    repo: Repo,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Lead]:
    """List the team's leads, most recently updated first."""
    return repo.recent(limit, offset)


@crm.get("/{lead_id}", responses=errors)
def get_lead(lead_id: UUID, repo: Repo) -> Lead:
    """Read score, classification and qualification.workflow with evidence, routing intent and safety flags."""
    return repo.get(lead_id)


@crm.get("/{lead_id}/activities", responses=errors)
def activities(lead_id: UUID, repo: Repo) -> list[Activity]:
    """Read chronological history, sender-supplied fields and separate event extractions with original evidence."""
    return repo.history(lead_id)


def install(service: FastAPI) -> None:
    from app.action_api import router

    service.include_router(router)
    service.include_router(hooks)
    service.include_router(crm)

    @service.middleware("http")
    async def private_responses(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith(("/leads", "/webhooks", "/reviews", "/actions")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @service.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only report known field names, never body values or arbitrary unknown keys.
        err = exc.errors()[0]
        loc = err.get("loc", ())
        field = loc[-1] if loc else None
        allowed = (
            set(InstagramPayload.model_fields)
            | set(WebsitePayload.model_fields)
            | set(ReplyPayload.model_fields)
            | {"lead_id", "limit", "offset"}
        )
        detail = f"invalid_{field}" if field in allowed else "invalid_request"
        return JSONResponse(status_code=422, content={"detail": detail})

    @service.exception_handler(KeyError)
    async def missing(request: Request, exc: KeyError) -> JSONResponse:
        return JSONResponse(
            status_code=404, content={"detail": "lead_or_conversation_not_found"}
        )

    async def unavailable(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "storage_unavailable"})

    for error in (
        DatabaseUnavailable,
        psycopg.Error,
        sqlite3.Error,
        PermissionError,
        ValidationError,
    ):
        service.add_exception_handler(error, unavailable)
