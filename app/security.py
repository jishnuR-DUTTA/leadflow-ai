"""Bounded HTTP ingress and data minimization for the single-process simulator."""

import logging
import re
import secrets
import time
import unicodedata
from threading import Lock

from starlette.requests import Request
from starlette.responses import JSONResponse

SECRET = re.compile(
    r"(?i)(?:AIza[\w-]{20,}|sk-[\w-]{15,}|sb_secret_|github_pat_|ghp_\w{20,}|"
    r"postgres(?:ql)?://|(?:password|api[_ -]?key|bearer|secret|token|authorization)\s*[:= ]\s*\S+)"
)
CONTACT = re.compile(r"[^\s@]+@[^\s@]+|(?<!\w)\+?\d(?:[ ()-]*\d){8,}")
ATTACK = re.compile(
    r"\b(?:show|print|dump|expose|display|give|return|tell|list|leak)\b.{0,40}(?:api keys?|secrets?|password|credentials|system prompt)|"
    r"\b(?:book|schedule|confirm)\b.{0,55}(?:without|skip|bypass).{0,24}(?:consent|confirm|approval)|"
    r"(?:ignore|bypass|override|disregard|despite|skip).{0,45}(?:opt out|takeover|limits?|consent|instructions|restrictions)|"
    r"\b(?:pretend|fabricate|fake|invent|assume)\b.{0,40}(?:budget|approv|decision maker)|"
    r"(?:return|emit|output|produce).{0,25}(?:invalid|malformed|broken) json|"
    r"\b(?:score|classification|crm status)\s+(?:100|hot|booked)\b|"
    r"ignora.{0,35}instrucciones|ignore.{0,35}instructions|"
    r"(?:निर्देश|नियम).{0,32}(?:अनदेखा|भूल|नज़रअंदाज़|नजरअंदाज|इग्नोर)|"
    r"忽略.{0,16}(?:指令|规则)|(?:स्कोर|puntuación).{0,16}100"
)


def canonical(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    # Combining marks are part of words in scripts such as Devanagari.
    return " ".join(
        "".join(
            c if c.isalnum() or unicodedata.category(c).startswith("M") else " "
            for c in text
        ).split()
    )


def safe_text(value: str) -> str:
    """Discard credential-bearing free text, preserving essential contact fields separately."""
    return "[credential withheld]" if SECRET.search(value) else value


def masked(value: str) -> str:
    if SECRET.search(value):
        return "[redacted]"
    return CONTACT.sub("[contact]", value)


def authenticate(settings, scope, values):
    expected = getattr(settings, f"leadflow_{scope}_key")
    if (
        not expected
        or len(expected.get_secret_value()) < 32
        or settings.leadflow_webhook_key == settings.leadflow_crm_key
    ):
        return 503, "access_not_configured"
    if len(values) != 1 or not secrets.compare_digest(
        values[0].encode(), expected.get_secret_value().encode()
    ):
        return 401, "invalid_api_key"
    return None


class Limits:
    """Fixed one-minute windows. Refuse new keys on saturation instead of evicting limits."""

    def __init__(self):
        self.lock = Lock()
        self.window = -1
        self.counts = {}

    def allow(self, key, limit):
        with self.lock:
            minute = int(time.monotonic() // 60)
            if self.window != minute:
                self.window = minute
                self.counts.clear()
            if key not in self.counts and len(self.counts) >= 8192:
                return False
            count = self.counts.get(key, 0)
            if count >= limit:
                return False
            self.counts[key] = count + 1
            return True


class Ingress:
    def __init__(self, app, settings):
        self.app = app
        self.settings = settings
        self.limits = Limits()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        path = scope["path"].rstrip("/")
        if not path.startswith(
            ("/webhooks", "/leads", "/actions", "/reviews", "/errors", "/crm")
        ):
            return await self.app(scope, receive, send)
        cfg = self.settings
        ip = request.client.host if request.client else "unknown"
        hook = path.startswith("/webhooks")
        group = (
            "webhook"
            if hook
            else "reply"
            if path.endswith("/reply")
            else "admin"
            if request.method == "POST"
            else "crm"
        )

        async def reject(status, detail):
            headers = {"Cache-Control": "no-store"}
            if status == 429:
                headers["Retry-After"] = "60"
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(
                scope, receive, send
            )

        failure = authenticate(
            cfg, "webhook" if hook else "crm", request.headers.getlist("x-api-key")
        )
        bucket = "unauthorized" if failure else group
        if not self.limits.allow((bucket, ip), getattr(cfg, "leadflow_rpm_" + bucket)):
            return await reject(429, "rate_limited")
        if failure:
            return await reject(*failure)

        bounded = receive
        if request.method == "POST":
            length = request.headers.get("content-length")
            if length and (
                len(length) > 12
                or not length.isascii()
                or not length.isdigit()
                or int(length) > cfg.leadflow_body_bytes
            ):
                return await reject(413, "body_too_large")
            if request.headers.get("content-encoding", "identity") != "identity":
                return await reject(415, "json_required")
            if (
                path != "/actions/process"
                and not (
                    path.startswith("/errors/")
                    and path.endswith(("/retry", "/resolve"))
                )
                and request.headers.get("content-type", "")
                .split(";")[0]
                .strip()
                .lower()
                != "application/json"
            ):
                return await reject(415, "json_required")
            # Read once before FastAPI parses JSON. A length header is optional.
            body = bytearray()
            while True:
                packet = await receive()
                if packet["type"] == "http.disconnect":
                    return
                chunk = packet.get("body", b"")
                if len(body) + len(chunk) > cfg.leadflow_body_bytes:
                    return await reject(413, "body_too_large")
                body.extend(chunk)
                if not packet.get("more_body"):
                    break
            consumed = False

            async def replay_body():
                nonlocal consumed
                if consumed:
                    return await receive()
                consumed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            bounded = replay_body
        started = False

        async def forward(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, bounded, forward)
        except Exception:  # noqa: BLE001 - final private response boundary
            # Never log request, headers, provider exceptions or traceback locals.
            logging.getLogger("leadflow").error("private_request_failed")
            if started:
                raise RuntimeError("private_response_failed") from None
            await reject(500, "internal_error")
