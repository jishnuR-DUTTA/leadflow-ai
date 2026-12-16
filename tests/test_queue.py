from unittest.mock import Mock

import pytest
from cryptography.fernet import Fernet

from app.crm import DatabaseUnavailable, SupabaseRepository
from app.error_queue import LocalQueue
from tests.test_crm import event, update


def test_restart_after_uncertain_commit(repo, tmp_path):
    path = tmp_path / "fallback.db"
    key = Fernet.generate_key().decode()
    local = LocalQueue(path, key)
    cmd = event(email=f"{event().event_id}@example.org", source_id=event().event_id)
    # A server can commit before the client loses its connection.
    lead = repo.apply(cmd).lead_id
    outage = Mock()
    outage.apply.side_effect = DatabaseUnavailable()
    assert local.submit(outage, cmd).outcome == "queued"
    assert cmd.email.encode() not in path.read_bytes()
    recovered = LocalQueue(path, key)
    assert recovered.replay(outage) == 0
    assert recovered.counts() == (1, 0)
    assert recovered.replay(repo) == 1
    assert recovered.replay(repo) == 0
    assert recovered.counts() == (0, 0)
    assert len(repo.history(lead)) == 1


def test_connection_failure_and_blocked_ciphertext(tmp_path):
    path = tmp_path / "queue.db"
    local = LocalQueue(path, Fernet.generate_key().decode())
    offline = SupabaseRepository("postgresql://127.0.0.1:1/postgres")
    assert local.submit(offline, event()).outcome == "queued"
    wrong = LocalQueue(path, Fernet.generate_key().decode())
    target = Mock()
    assert wrong.replay(target) == 0
    target.apply.assert_not_called()
    assert wrong.counts() == (0, 1)


def test_no_queue_on_invalid_transition(repo, tmp_path):
    local = LocalQueue(tmp_path / "q.db", Fernet.generate_key().decode())
    key = repo.apply(event()).lead_id
    with pytest.raises(ValueError):
        local.submit(repo, update(key, status="Scored"))
    assert local.counts() == (0, 0)


def test_remote_tls_required():
    with pytest.raises(ValueError, match="verify-full"):
        SupabaseRepository("postgresql://example.org/postgres")


def test_durable_outage_recovery(repo, tmp_path):
    path = tmp_path / "outage.db"
    secret = Fernet.generate_key().decode()
    outage = Mock()
    outage.apply.side_effect = DatabaseUnavailable()
    command = event()
    assert LocalQueue(path, secret).submit(outage, command).outcome == "queued"
    assert LocalQueue(path, secret).replay(repo) == 1
    result = repo.apply(command)
    assert result.replay and len(repo.history(result.lead_id)) == 1
