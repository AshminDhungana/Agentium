"""Unit tests for two-tier AuditLog archival in DatabaseMaintenanceService."""

from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.models.database import Base
from backend.models.entities.audit import AuditCategory, AuditLevel, AuditLog, AuditLogArchive
from backend.services.db_maintenance import DatabaseMaintenanceService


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
async def test_chunked_archive_copies_to_archive_table_idempotently(sqlite_db):
    """Verify _chunked_archive_audit_logs copies expired rows to audit_logs_archive and soft-deletes."""
    old_entry = AuditLog(
        level=AuditLevel.INFO,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="00000",
        action="old_event",
        created_at=datetime.utcnow() - timedelta(days=120),
    )
    fresh_entry = AuditLog(
        level=AuditLevel.INFO,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="00000",
        action="fresh_event",
        created_at=datetime.utcnow() - timedelta(days=10),
    )
    sqlite_db.add_all([old_entry, fresh_entry])
    sqlite_db.commit()

    cutoff = datetime.utcnow() - timedelta(days=90)
    archived_count = await DatabaseMaintenanceService._chunked_archive_audit_logs(
        db=sqlite_db, cutoff=cutoff, batch_size=10, sleep_ms=0
    )
    assert archived_count == 1

    sqlite_db.refresh(old_entry)
    sqlite_db.refresh(fresh_entry)
    assert old_entry.is_active is False
    assert old_entry.deleted_at is not None
    assert fresh_entry.is_active is True
    assert fresh_entry.deleted_at is None

    archive_row = sqlite_db.query(AuditLogArchive).filter(AuditLogArchive.id == old_entry.id).first()
    assert archive_row is not None
    assert archive_row.action == "old_event"
    assert archive_row.archived_at is not None

    # Second run is idempotent
    second_count = await DatabaseMaintenanceService._chunked_archive_audit_logs(
        db=sqlite_db, cutoff=cutoff, batch_size=10, sleep_ms=0
    )
    assert second_count == 0
    assert sqlite_db.query(AuditLogArchive).count() == 1


@pytest.mark.asyncio
async def test_chunked_purge_expired_archive(sqlite_db):
    """Verify _chunked_purge_expired_archive removes only rows past archive retention."""
    expired_archive = AuditLogArchive(
        level=AuditLevel.INFO,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="00000",
        action="very_old_event",
        created_at=datetime.utcnow() - timedelta(days=400),
        archived_at=datetime.utcnow() - timedelta(days=310),
    )
    retained_archive = AuditLogArchive(
        level=AuditLevel.INFO,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="00000",
        action="recent_archive_event",
        created_at=datetime.utcnow() - timedelta(days=150),
        archived_at=datetime.utcnow() - timedelta(days=60),
    )
    sqlite_db.add_all([expired_archive, retained_archive])
    sqlite_db.commit()

    archive_cutoff = datetime.utcnow() - timedelta(days=365)
    purged = await DatabaseMaintenanceService._chunked_purge_expired_archive(
        db=sqlite_db, archive_cutoff=archive_cutoff, batch_size=10, sleep_ms=0
    )
    assert purged == 1
    remaining = sqlite_db.query(AuditLogArchive).all()
    assert len(remaining) == 1
    assert remaining[0].id == retained_archive.id
