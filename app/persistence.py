"""Backend-only entry points. No connection during FastAPI startup."""

import argparse
from pathlib import Path

from app.config import Settings
from app.crm import SupabaseRepository
from app.domain import Command, Result
from app.error_queue import LocalQueue
from app.gemini import Gemini
from app.qualification_store import QualifyingRepository
from app.scoring import POLICY


def repository(settings: Settings) -> SupabaseRepository:
    if not settings.leadflow_database_url:
        raise ValueError("Set LEADFLOW_DATABASE_URL")
    return SupabaseRepository(settings.leadflow_database_url.get_secret_value())


def workflow(settings: Settings) -> QualifyingRepository | SupabaseRepository:
    db = repository(settings)
    if settings.gemini_api_key:
        return QualifyingRepository(
            db,
            settings,
            Gemini(settings),
            POLICY,
            actions=settings.leadflow_actions_enabled,
        )
    return db


def queue(settings: Settings) -> LocalQueue:
    if not settings.leadflow_queue_key:
        raise ValueError("Set LEADFLOW_QUEUE_KEY")
    return LocalQueue(
        Path(settings.leadflow_queue_path),
        settings.leadflow_queue_key.get_secret_value(),
    )


def save(command: Command, settings: Settings) -> Result:
    return queue(settings).submit(workflow(settings), command)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["verify", "replay"])
    args = parser.parse_args()
    config = Settings()
    repo = repository(config)
    repo.verify()
    print(
        "Backend role verified. All nine CRM tables have RLS enabled. Capture, qualification and Phase 6 action columns available."
    )
    if args.operation == "replay":
        local = queue(config)
        print("Acknowledged", local.replay(workflow(config)))
        print("Pending and blocked", local.counts())
