"""Unit tests for AuditLogArchive model and archive purge context manager."""

from datetime import datetime
from unittest.mock import MagicMock

from backend.core.audit_immutability import audit_archive_purge_mode
from backend.models.entities.audit import (
    AuditCategory,
    AuditLevel,
    AuditLog,
    AuditLogArchive,
)


def test_audit_log_archive_from_audit_log():
    """Verify AuditLogArchive.from_audit_log copies all fields and sets archive metadata."""
    entry = AuditLog(
        id="00000000-0000-0000-0000-000000000001",
        level=AuditLevel.INFO,
        category=AuditCategory.SECURITY,
        actor_type="sovereign",
        actor_id="admin",
        action="login_success",
        description="User logged in",
        correlation_id="corr-123",
    )
    archived_at = datetime(2026, 12, 1, 12, 0, 0)
    archived = AuditLogArchive.from_audit_log(
        entry, archived_at=archived_at, batch_id="batch-1"
    )

    assert archived.id == entry.id
    assert archived.agentium_id == entry.agentium_id
    assert archived.level == AuditLevel.INFO
    assert archived.category == AuditCategory.SECURITY
    assert archived.actor_id == "admin"
    assert archived.action == "login_success"
    assert archived.correlation_id == "corr-123"
    assert archived.archived_at == archived_at
    assert archived.archive_batch_id == "batch-1"

    serialized = archived.to_dict()
    assert serialized["archived"] is True
    assert serialized["archive_batch_id"] == "batch-1"
    assert serialized["action"] == "login_success"


def test_audit_archive_purge_mode_skips_non_postgresql():
    """Verify audit_archive_purge_mode skips SET LOCAL on SQLite dialects."""
    mock_db = MagicMock()
    mock_db.bind.dialect.name = "sqlite"

    with audit_archive_purge_mode(mock_db):
        pass

    mock_db.execute.assert_not_called()


def test_audit_archive_purge_mode_sets_and_resets_postgresql():
    """Verify audit_archive_purge_mode toggles app.audit_archive_purge_mode on PostgreSQL."""
    mock_db = MagicMock()
    mock_db.bind.dialect.name = "postgresql"
    mock_db.is_active = True

    with audit_archive_purge_mode(mock_db):
        pass

    executed_sql = [str(call.args[0]) for call in mock_db.execute.call_args_list]
    assert any("app.audit_archive_purge_mode = 'true'" in sql for sql in executed_sql)
    assert any("app.audit_archive_purge_mode = 'false'" in sql for sql in executed_sql)
