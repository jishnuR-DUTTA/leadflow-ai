from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, Field, SecretStr, field_validator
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

    leadflow_rpm_webhook: int = Field(60, ge=1, le=10000)
    leadflow_rpm_reply: int = Field(30, ge=1, le=10000)
    leadflow_rpm_crm: int = Field(180, ge=1, le=10000)
    leadflow_rpm_admin: int = Field(30, ge=1, le=10000)
    leadflow_rpm_unauthorized: int = Field(30, ge=1, le=10000)
    leadflow_rpm_gemini: int = Field(60, ge=1, le=10000)
    leadflow_body_bytes: int = Field(65536, ge=1, le=1048576)
    leadflow_actions_enabled: bool = True
    leadflow_followup_hours: float = Field(24, ge=0, le=720)
    leadflow_clarification_hours: float = Field(24, gt=0, le=720)
    leadflow_booking_hours: float = Field(24, gt=0, le=168)
    leadflow_message_limit: int = Field(3, ge=1, le=20)
    leadflow_demo_slots: list[AwareDatetime] | None = None
    leadflow_timezone: str = "Asia/Kolkata"
    leadflow_worker_seconds: float = Field(15, ge=1, le=3600)

    @field_validator("leadflow_timezone")
    @classmethod
    def zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError("Unknown demo timezone") from None
        return value
