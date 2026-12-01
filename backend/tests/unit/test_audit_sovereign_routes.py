"""Unit tests for sovereign audit log endpoint archive filtering."""

from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.sovereign import get_audit_logs
from backend.models.database import Base
from backend.models.entities.audit import AuditCategory, AuditLevel, AuditLog, AuditLogArchive


@pytest.fixture
def sqlite_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[AuditLog.__table__, AuditLogArchive.__table__],
    )
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.mark.asyncio
async def test_get_audit_logs_filters_archived_by_default(sqlite_db):
    """Verify get_audit_logs excludes soft-deleted rows by default and includes archive when requested."""
    now = datetime.utcnow()
    active_entry = AuditLog(
        level=AuditLevel.INFO,
        category=AuditCategory.SECURITY,
        actor_type="sovereign",
        actor_id="admin",
        action="active_event",
        is_active=True,
        created_at=now - timedelta(days=1),
    )
    soft_deleted_entry = AuditLog(
        level=AuditLevel.INFO,
        category=AuditCategory.SECURITY,
        actor_type="sovereign",
        actor_id="admin",
        action="soft_deleted_event",
        is_active=False,
        deleted_at=now,
        created_at=now - timedelta(days=100),
    )
    archived_entry = AuditLogArchive(
        level=AuditLevel.INFO,
        category=AuditCategory.SECURITY,
        actor_type="sovereign",
        actor_id="admin",
        action="archived_table_event",
        created_at=now - timedelta(days=120),
        archived_at=now - timedelta(days=30),
    )
    sqlite_db.add_all([active_entry, soft_deleted_entry, archived_entry])
    sqlite_db.commit()

    default_results = await get_audit_logs(
        include_archived=False, limit=100, db=sqlite_db, current_user=None
    )
    assert [r["action"] for r in default_results] == ["active_event"]

    all_results = await get_audit_logs(
        include_archived=True, limit=100, db=sqlite_db, current_user=None
    )
    actions = [r["action"] for r in all_results]
    assert actions == ["active_event", "soft_deleted_event", "archived_table_event"]
