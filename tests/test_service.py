from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(leadflow_env="test")))


def test_service_info(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"name": "LeadFlow AI", "version": "0.1.0", "docs": "/docs"}
    assert client.get(response.json()["docs"]).status_code == 200


def test_liveness(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert client.post("/health").status_code == 405


def test_openapi_contract(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in ["/", "/health"]:
        assert "application/json" in paths[path]["get"]["responses"]["200"]["content"]


def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LEADFLOW_ENV", raising=False)
    assert Settings().leadflow_env == "local"
    Path(".env").write_text("LEADFLOW_ENV=staging\nGEMINI_API_KEY=dummy\n", encoding="utf8")
    assert Settings().leadflow_env == "staging"
    monkeypatch.setenv("LEADFLOW_ENV", "test")
    assert Settings().leadflow_env == "test"
    monkeypatch.setenv("LEADFLOW_ENV", "unknown")
    with pytest.raises(ValidationError):
        Settings()


def test_invalid_startup_hides_input(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LEADFLOW_ENV", "sentinel-invalid-input")
    with pytest.raises(ValidationError) as error:
        create_app()
    assert "sentinel-invalid-input" not in str(error.value)


def test_local_database_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LEADFLOW_DATABASE_URL", raising=False)
    Path(".env").write_text("LEADFLOW_DATABASE_URL=base", encoding="utf8")
    Path(".env.local").write_text("LEADFLOW_DATABASE_URL=local", encoding="utf8")
    assert Settings().leadflow_database_url.get_secret_value() == "local"
    monkeypatch.setenv("LEADFLOW_DATABASE_URL", "process")
    assert Settings().leadflow_database_url.get_secret_value() == "process"
