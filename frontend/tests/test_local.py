"""Isolated launcher tests. No real credentials, network or Next server."""
import os
import secrets
from unittest.mock import Mock

import pytest
from dotenv import dotenv_values

from frontend.scripts import local


@pytest.fixture
def private(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.upper().startswith("LEADFLOW_"):
            monkeypatch.delenv(name)
    path = tmp_path / ".env.local"
    path.write_text(
        f"LEADFLOW_CRM_KEY={secrets.token_hex(32)}\n"
        f"LEADFLOW_WEBHOOK_KEY={secrets.token_hex(32)}\n"
        "# keep this\nUNRELATED=keep\n", encoding="utf8"
    )
    return path


def test_one_time_setup_and_restart(private, monkeypatch):
    prompt = Mock(return_value=secrets.token_hex(12) + "'\\# $")
    monkeypatch.setattr(local, "getpass", prompt)
    initial = dotenv_values(private)
    first = local.configure(private.parent)
    saved = private.read_bytes()
    second = local.configure(private.parent)
    prompt.assert_called_once()
    assert first == second
    assert second.dashboard_password.get_secret_value() == prompt.return_value
    assert local.valid_secret(second.session_secret.get_secret_value())
    assert initial.items() <= dotenv_values(private).items()
    assert private.read_bytes() == saved and b"# keep this" in saved


def test_valid_file_precedence_and_environment_override(private, monkeypatch):
    monkeypatch.setattr(local, "getpass", Mock(side_effect=AssertionError))
    password, override = secrets.token_hex(16), secrets.token_hex(16)
    (private.parent / ".env").write_text(
        f"{local.PASSWORD}=short\n{local.SESSION}={secrets.token_hex(32)}\n"
    )
    local.save(private, local.PASSWORD, password)
    original = private.read_bytes()
    assert local.configure(private.parent).dashboard_password.get_secret_value() == password
    monkeypatch.setenv(local.PASSWORD, override)
    assert local.configure(private.parent).dashboard_password.get_secret_value() == override
    assert original == private.read_bytes()


def test_invalid_password_never_saved(private, monkeypatch):
    local.save(private, local.PASSWORD, "short")
    original = private.read_bytes()
    monkeypatch.setattr(local, "getpass", lambda _: "     short      ")
    with pytest.raises(SystemExit):
        local.configure(private.parent)
    assert original == private.read_bytes()
    monkeypatch.setattr(local, "getpass", lambda _: secrets.token_hex(12))
    local.configure(private.parent)
    assert local.valid_password(dotenv_values(private)[local.PASSWORD])


def test_bad_secret_replaced_without_changing_password(private, monkeypatch):
    monkeypatch.setattr(local, "getpass", Mock(side_effect=AssertionError))
    password = secrets.token_hex(24)
    local.save(private, local.PASSWORD, password)
    local.save(private, local.SESSION, password)
    cfg = local.configure(private.parent)
    assert cfg.session_secret != cfg.dashboard_password
    assert cfg.dashboard_password.get_secret_value() == password
    assert cfg == local.configure(private.parent)


@pytest.mark.parametrize("name", [local.PASSWORD, local.SESSION])
def test_invalid_terminal_override_preserves_file(private, monkeypatch, name):
    local.save(private, local.PASSWORD, secrets.token_hex(12))
    local.save(private, local.SESSION, secrets.token_hex(32))
    original = private.read_bytes()
    monkeypatch.setenv(name, "short")
    with pytest.raises(SystemExit, match=name):
        local.configure(private.parent)
    assert original == private.read_bytes()
