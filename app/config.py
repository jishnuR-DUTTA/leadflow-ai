from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8-sig",
        extra="ignore",
        hide_input_in_errors=True,
    )

    leadflow_env: Literal["local", "test", "staging", "production"] = "local"
    leadflow_crm_key: SecretStr | None = None
    leadflow_webhook_key: SecretStr | None = None
    leadflow_database_url: SecretStr | None = None
    leadflow_queue_key: SecretStr | None = None
    leadflow_queue_path: str = "runtime/fallback.sqlite3"
