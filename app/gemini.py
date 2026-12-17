"""One SDK call per attempt. The application owns retry limits and telemetry."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Protocol

import httpx2
from google import genai
from google.genai import errors, types

from app.config import Settings
from app.schemas import Qualification
from app.security import Limits

CALLS = Limits()


def retry_after(exc):
    headers = getattr(getattr(exc, "response", None), "headers", {}) or {}
    raw = str(headers.get("retry-after", headers.get("Retry-After", "")))
    if re.fullmatch(r"[0-9]{1,12}(?:[.][0-9]+)?", raw):
        return float(raw)
    if raw:
        try:
            return max(
                0, (parsedate_to_datetime(raw) - datetime.now(UTC)).total_seconds()
            )
        except (ValueError, TypeError, OverflowError):
            pass
    match = re.search(
        r"""retryDelay['"]?\s*:\s*['"]([0-9]+(?:[.][0-9]+)?)s""",
        str(exc.details),
        re.IGNORECASE,
    )
    return float(match[1]) if match else None


@dataclass(frozen=True)
class Answer:
    text: str
    usage: dict[str, int] | None = None


class Provider(Protocol):
    def extract(self, instructions: str, message: str) -> Answer: ...


class ProviderError(Exception):
    def __init__(self, category: str, retry_after: float | None = None):
        self.retry_after = retry_after
        self.category = category
        super().__init__(category)


def classify(exc: errors.APIError) -> str:
    detail = str(exc.details).lower()
    if exc.code in (401, 403) or "api_key_invalid" in detail or "api key" in detail:
        return "authentication"
    if exc.code == 429:
        if any(
            x in detail
            for x in (
                "perday",
                "per_day",
                "daily",
                "limit: 0",
                "billing",
                "quota_value: 0",
            )
        ):
            return "quota"
        if retry_after(exc) is not None:
            return "rate_limit"
        return (
            "rate_limit"
            if any(
                x in detail
                for x in ("perminute", "per minute", "retrydelay", "rate limit")
            )
            else "quota"
        )
    if exc.code in (408, 504):
        return "timeout"
    if exc.code in (500, 502, 503):
        return "transient"
    return "configuration"


class Gemini:
    def __init__(self, settings: Settings):
        self.settings = settings

    def extract(self, instructions: str, message: str) -> Answer:
        cfg = self.settings
        if not cfg.gemini_api_key:
            raise ProviderError("configuration")
        if not CALLS.allow("gemini", cfg.leadflow_rpm_gemini):
            raise ProviderError("local_limit")
        try:
            options = types.HttpOptions(
                timeout=max(1, int(cfg.gemini_timeout_seconds * 1000)),
                retry_options=types.HttpRetryOptions(attempts=1),
            )
            with genai.Client(
                api_key=cfg.gemini_api_key.get_secret_value(),
                vertexai=False,
                http_options=options,
            ) as client:
                result = client.models.generate_content(
                    model=cfg.gemini_model,
                    contents=json.dumps({"message": message}, ensure_ascii=False),
                    config=types.GenerateContentConfig(
                        system_instruction=instructions,
                        response_mime_type="application/json",
                        response_json_schema=Qualification.model_json_schema(),
                        max_output_tokens=2048,
                    ),
                )
            metadata = result.usage_metadata
            usage = {
                k: v
                for k in (
                    "prompt_token_count",
                    "candidates_token_count",
                    "total_token_count",
                )
                if isinstance(v := getattr(metadata, k, None), int)
            }
            return Answer(result.text or "", usage or None)
        except errors.APIError as exc:
            raise ProviderError(classify(exc), retry_after(exc)) from None
        except (TimeoutError, httpx2.TimeoutException):
            raise ProviderError("timeout") from None
        except (OSError, httpx2.TransportError):
            raise ProviderError("transient") from None
        except (ValueError, TypeError):
            raise ProviderError("configuration") from None
