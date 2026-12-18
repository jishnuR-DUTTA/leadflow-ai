"""Launch only the local development UI with a limited environment."""
import os
import re
import secrets
import subprocess
from getpass import getpass
from pathlib import Path
from shutil import which

from dotenv import set_key
from pydantic import SecretStr

from dashboard.config import Config

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "LEADFLOW_DASHBOARD_PASSWORD"
SESSION = "LEADFLOW_SESSION_SECRET"


class LocalConfig(Config):
    session_secret: SecretStr = SecretStr("")


def valid_secret(value: str) -> bool:
    return bool(re.fullmatch(r"[!-~]{32,512}", value))


def valid_password(value: str) -> bool:
    return len(value.strip()) >= 12 and len(value.encode("utf-16-le")) <= 1024


def save(path: Path, name: str, value: str) -> None:
    if path.is_symlink():
        raise SystemExit("Use a regular private .env.local file.")
    encoding = "utf-8"
    if path.exists() and path.read_bytes().startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8-sig"
    set_key(path, name, value, encoding=encoding)


def configure(root: Path) -> LocalConfig:
    private = root / ".env.local"
    files = (root / ".env", private)
    cfg = LocalConfig(_env_file=files)
    keys = (cfg.crm_key.get_secret_value(), cfg.webhook_key.get_secret_value())
    if not all(map(valid_secret, keys)) or keys[0] == keys[1]:
        raise SystemExit("Check the two distinct API keys.")
    password = cfg.dashboard_password.get_secret_value()
    secret = cfg.session_secret.get_secret_value()
    if not valid_password(password) or password in keys:
        if PASSWORD in os.environ:
            raise SystemExit(f"Remove or correct the invalid {PASSWORD} terminal override.")
        password = getpass("Set operator passphrase once (12+ characters, saved to .env.local): ")
        if not valid_password(password) or password in (*keys, secret) or "${" in password:
            raise SystemExit("Use a distinct 12–512 character passphrase without dotenv variable references.")
        save(private, PASSWORD, password)
    if not valid_secret(secret) or secret in (*keys, password):
        if SESSION in os.environ:
            raise SystemExit(f"Remove or correct the invalid {SESSION} terminal override.")
        secret = secrets.token_hex(32)
        save(private, SESSION, secret)
    loaded = LocalConfig(_env_file=files)
    if (loaded.dashboard_password.get_secret_value() != password
            or loaded.session_secret.get_secret_value() != secret):
        raise SystemExit("Could not verify private settings. Check .env.local and terminal overrides.")
    return loaded


def main() -> int:
    cfg = configure(ROOT)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ("LEADFLOW_", "SUPABASE_", "GEMINI_", "GOOGLE_", "NEXT_PUBLIC_", "DATABASE_")
    )}
    env.update(
        LEADFLOW_API_URL=cfg.api_url, LEADFLOW_FRONTEND_ORIGIN="http://127.0.0.1:3000",
        LEADFLOW_CRM_KEY=cfg.crm_key.get_secret_value(), LEADFLOW_WEBHOOK_KEY=cfg.webhook_key.get_secret_value(),
        LEADFLOW_DASHBOARD_PASSWORD=cfg.dashboard_password.get_secret_value(),
        LEADFLOW_SESSION_SECRET=cfg.session_secret.get_secret_value(),
        NEXT_TELEMETRY_DISABLED="1"
    )
    return subprocess.call([which("node") or "node", "node_modules/next/dist/bin/next",
                            "dev", "--hostname", "127.0.0.1", "--port", "3000"],
                           cwd=ROOT / "frontend", env=env)


if __name__ == "__main__":
    raise SystemExit(main())
