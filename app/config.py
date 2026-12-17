from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8-sig",
        extra="ignore",
        hide_input_in_errors=True,
    )

    gemini_api_key: SecretStr | None = None
    gemini_model: str = Field(
        "gemini-3.5-flash-lite", pattern=r"^gemini-[a-zA-Z0-9.-]{1,80}$"
    )
    gemini_prompt_version: Literal["v1", "v2"] = "v2"
    gemini_timeout_seconds: float = Field(25, gt=0, le=120)
    gemini_retries: int = Field(2, ge=0, le=4)
    leadflow_env: Literal["local", "test", "staging", "production"] = "local"
    leadflow_crm_key: SecretStr | None = None
    leadflow_webhook_key: SecretStr | None = None
    leadflow_database_url: SecretStr | None = None
    leadflow_queue_key: SecretStr | None = None
    leadflow_queue_path: str = "runtime/fallback.sqlite3"
