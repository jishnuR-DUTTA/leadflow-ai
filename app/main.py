from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app import api
from app.config import Settings


class ServiceInfo(BaseModel):
    name: str
    version: str
    docs: str


class Health(BaseModel):
    status: Literal["ok"]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    service = FastAPI(
        title="LeadFlow AI",
        version="0.1.0",
        description="Phase 7 protected capture, qualification, simulated delivery and recovery. HTTP 429 includes Retry-After. Inspect /errors with the CRM key. Read qualification.workflow on GET /leads/{lead_id}. Use the appropriate X-API-Key for each route group. Run the worker to record simulated messages. No real delivery.",
    )
    service.state.settings = settings

    @service.get("/", tags=["Service"])
    async def root() -> ServiceInfo:
        return ServiceInfo(name=service.title, version=service.version, docs="/docs")

    @service.get("/health", tags=["Service"])
    async def health() -> Health:
        """Check process liveness without contacting external services."""
        return Health(status="ok")

    api.install(service)
    return service


app = create_app()
