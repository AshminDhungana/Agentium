"""Integration tests for PostgreSQL audit_logs_archive append-only trigger."""

from datetime import datetime
import uuid
import pytest
from sqlalchemy.exc import InternalError
from sqlalchemy.orm import sessionmaker

from backend.core.audit_immutability import audit_archive_purge_mode
from backend.models.entities.audit import AuditCategory, AuditLevel, AuditLogArchive


@pytest.mark.integration
def test_audit_logs_archive_append_only_trigger(db_engine):
    """Verify PostgreSQL trigger blocks UPDATE and unauthorized DELETE on audit_logs_archive."""
    if db_engine.dialect.name != "postgresql":
        pytest.skip("PostgreSQL trigger test requires postgresql dialect")

    SessionLocal = sessionmaker(bind=db_engine)
    db = SessionLocal()
    row_id = str(uuid.uuid4())
    try:
        entry = AuditLogArchive(
            id=row_id,
            level=AuditLevel.INFO,
            category=AuditCategory.SECURITY,
            actor_type="system",
            actor_id="00000",
            action="archive_trigger_test",
            archived_at=datetime.utcnow(),
        )
        db.add(entry)
        db.commit()

        # UPDATE must be rejected permanently
        with pytest.raises(InternalError, match="UPDATE operations are permanently forbidden"):
            db.query(AuditLogArchive).filter(AuditLogArchive.id == row_id).update(
                {AuditLogArchive.action: "tampered"}
            )
            db.commit()
        db.rollback()

        # DELETE without purge mode must be rejected
        with pytest.raises(InternalError, match="DELETE operations are forbidden outside retention purge"):
            db.query(AuditLogArchive).filter(AuditLogArchive.id == row_id).delete()
            db.commit()
        db.rollback()

        # DELETE inside audit_archive_purge_mode must succeed (and cleans up test row)
        with audit_archive_purge_mode(db):
            deleted = db.query(AuditLogArchive).filter(AuditLogArchive.id == row_id).delete()
            assert deleted == 1
        db.commit()
    finally:
        db.close()
