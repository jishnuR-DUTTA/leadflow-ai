"""Backend-only entry points. No connection during FastAPI startup."""

import argparse
from pathlib import Path

from app.config import Settings
from app.crm import SupabaseRepository
from app.domain import Command, Result
from app.error_queue import LocalQueue


def repository(settings: Settings) -> SupabaseRepository:
    if not settings.leadflow_database_url:
        raise ValueError("Set LEADFLOW_DATABASE_URL")
    return SupabaseRepository(settings.leadflow_database_url.get_secret_value())


def queue(settings: Settings) -> LocalQueue:
    if not settings.leadflow_queue_key:
        raise ValueError("Set LEADFLOW_QUEUE_KEY")
    return LocalQueue(
        Path(settings.leadflow_queue_path),
        settings.leadflow_queue_key.get_secret_value(),
    )


def save(command: Command, settings: Settings) -> Result:
    return queue(settings).submit(repository(settings), command)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["verify", "replay"])
    args = parser.parse_args()
    config = Settings()
    repo = repository(config)
    repo.verify()
    print("Backend role verified. All nine CRM tables have RLS enabled. Capture columns available.")
    if args.operation == "replay":
        local = queue(config)
        print("Acknowledged", local.replay(repo))
        print("Pending and blocked", local.counts())
