"""Only the three dashboard credentials are loaded. No database or model configuration."""

from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8-sig",
        extra="ignore",
        env_prefix="LEADFLOW_",
        hide_input_in_errors=True,
    )
    api_url: str = "http://127.0.0.1:8000"
    dashboard_password: SecretStr = SecretStr("")
    crm_key: SecretStr = SecretStr("")
    webhook_key: SecretStr = SecretStr("")
    dashboard_timeout: int = Field(160, ge=5, le=900)

    @field_validator("api_url")
    @classmethod
    def local(cls, url):
        parts = urlsplit(url)
        if (
            parts.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parts.scheme not in ("http", "https")
            or parts.username is not None
            or parts.path not in ("", "/")
            or parts.query
            or parts.fragment
            or not parts.port
        ):
            raise ValueError("Expected a loopback origin and port")
        return url.rstrip("/")
