# tests/integration/test_audit_immutability_trigger.py
import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.core.audit_immutability import audit_maintenance_mode


@pytest.fixture
def sample_audit_entry(db_session: Session) -> AuditLog:
    """Create a sample audit log entry for testing."""
    entry = AuditLog.log(
        level=AuditLevel.INFO,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="TEST",
        action="test_action",
        description="Test entry",
        target_type="test",
        target_id="test-123",
        success=True,
    )
    db_session.add(entry)
    db_session.commit()
    db_session.refresh(entry)
    yield entry
    # Cleanup handled by transaction rollback


class TestAuditImmutabilityTrigger:
    """Integration tests for audit_logs immutability trigger."""

    def test_normal_update_immutable_column_rejected(self, db_session: Session, sample_audit_entry: AuditLog):
        """UPDATE on immutable column should be rejected in normal mode."""
        sample_audit_entry.actor_id = "TAMPERED"

        with pytest.raises(Exception, match="immutable column"):
            db_session.commit()

    def test_normal_delete_rejected(self, db_session: Session, sample_audit_entry: AuditLog):
        """DELETE should be rejected in normal mode."""
        db_session.delete(sample_audit_entry)

        with pytest.raises(Exception, match="DELETE operations are permanently forbidden"):
            db_session.commit()

    def test_maintenance_mode_soft_delete_allowed(self, db_session: Session, sample_audit_entry: AuditLog):
        """Soft-delete (deleted_at, is_active) allowed in maintenance mode."""
        entry_id = sample_audit_entry.id

        with audit_maintenance_mode(db_session):
            sample_audit_entry.deleted_at = datetime.utcnow()
            sample_audit_entry.is_active = False
            db_session.commit()

        # Verify changes persisted
        db_session.refresh(sample_audit_entry)
        assert sample_audit_entry.deleted_at is not None
        assert sample_audit_entry.is_active is False

    def test_maintenance_mode_metadata_correction_allowed(self, db_session: Session, sample_audit_entry: AuditLog):
        """Metadata corrections allowed in maintenance mode."""
        with audit_maintenance_mode(db_session):
            sample_audit_entry.description = "Corrected description"
            sample_audit_entry.session_id = "new-session-123"
            sample_audit_entry.ip_address = "192.168.1.1"
            sample_audit_entry.success = "N"
            sample_audit_entry.result_message = "Corrected result"
            sample_audit_entry.error_code = "ERR_CORRECTED"
            sample_audit_entry.error_details = "Corrected details"
            sample_audit_entry.screenshot_url = "https://example.com/screenshot.png"
            db_session.commit()

        db_session.refresh(sample_audit_entry)
        assert sample_audit_entry.description == "Corrected description"
        assert sample_audit_entry.session_id == "new-session-123"
        assert sample_audit_entry.ip_address == "192.168.1.1"
        assert sample_audit_entry.success == "N"  # Stored as 'Y'/'N'
        assert sample_audit_entry.result_message == "Corrected result"
        assert sample_audit_entry.error_code == "ERR_CORRECTED"
        assert sample_audit_entry.error_details == "Corrected details"
        assert sample_audit_entry.screenshot_url == "https://example.com/screenshot.png"

    def test_maintenance_mode_immutable_column_still_rejected(self, db_session: Session, sample_audit_entry: AuditLog):
        """Immutable columns still rejected even in maintenance mode."""
        with audit_maintenance_mode(db_session):
            sample_audit_entry.actor_id = "TAMPERED"

            with pytest.raises(Exception, match="immutable column"):
                db_session.commit()

    def test_maintenance_mode_delete_still_rejected(self, db_session: Session, sample_audit_entry: AuditLog):
        """DELETE still rejected even in maintenance mode."""
        with audit_maintenance_mode(db_session):
            db_session.delete(sample_audit_entry)

            with pytest.raises(Exception, match="DELETE operations are permanently forbidden"):
                db_session.commit()

    def test_session_variable_scoping(self, db_session: Session, sample_audit_entry: AuditLog):
        """Session variable resets after transaction ends."""
        entry_id = sample_audit_entry.id

        # First transaction: maintenance mode
        with audit_maintenance_mode(db_session):
            sample_audit_entry.deleted_at = datetime.utcnow()
            sample_audit_entry.is_active = False
            db_session.commit()

        # Second transaction: normal mode - should fail
        db_session.refresh(sample_audit_entry)
        assert sample_audit_entry.is_active is False  # Change persisted

        # Now try to modify in normal mode - should fail
        sample_audit_entry.description = "Should fail"
        with pytest.raises(Exception, match="immutable column"):
            db_session.commit()

    @pytest.mark.asyncio
    async def test_maintenance_service_archives_old_audit_logs_with_trigger(self, db_session: Session):
        """DatabaseMaintenanceService._chunked_archive_audit_logs works under the PG trigger."""
        from backend.services.db_maintenance import DatabaseMaintenanceService

        now = datetime.utcnow()
        old_entry = AuditLog.log(
            level=AuditLevel.INFO,
            category=AuditCategory.SYSTEM,
            actor_type="system",
            actor_id="MAINT_TEST",
            action="old_action",
            description="Old entry",
            success=True,
        )
        old_entry.created_at = now - timedelta(days=365)

        fresh_entry = AuditLog.log(
            level=AuditLevel.INFO,
            category=AuditCategory.SYSTEM,
            actor_type="system",
            actor_id="MAINT_TEST",
            action="fresh_action",
            description="Fresh entry",
            success=True,
        )
        fresh_entry.created_at = now - timedelta(days=1)

        db_session.add_all([old_entry, fresh_entry])
        db_session.commit()

        archived = await DatabaseMaintenanceService._chunked_archive_audit_logs(
            db=db_session,
            cutoff=now - timedelta(days=90),
            batch_size=100,
            sleep_ms=0,
        )
        assert archived >= 1

        db_session.refresh(old_entry)
        db_session.refresh(fresh_entry)
        assert old_entry.is_active is False
        assert old_entry.deleted_at is not None
        assert fresh_entry.is_active is True
        assert fresh_entry.deleted_at is None