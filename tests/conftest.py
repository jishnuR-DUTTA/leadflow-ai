import os
from collections.abc import Iterator

import pytest

from app.crm import SQLRepository, SupabaseRepository
from tests.sqlite_repo import SQLiteRepository


@pytest.fixture
def pg() -> SupabaseRepository:
    dsn = os.getenv("LEADFLOW_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set LEADFLOW_TEST_DATABASE_URL for real PostgreSQL")
    repo = SupabaseRepository(dsn)
    repo.verify()
    return repo


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=pytest.mark.postgres)])
def repo(request: pytest.FixtureRequest) -> Iterator[SQLRepository]:
    if request.param == "postgres":
        yield request.getfixturevalue("pg")
    else:
        fake = SQLiteRepository()
        try:
            yield fake
        finally:
            fake.db.close()
