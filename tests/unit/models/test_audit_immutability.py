# tests/unit/models/test_audit_immutability.py
import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.core.audit_immutability import audit_maintenance_mode


class TestAuditImmutabilityUnit:
    """Unit tests for audit_logs immutability logic (mocked DB)."""

    def test_immutable_columns_list_complete(self):
        """Verify immutable column list matches AuditLog model."""
        # These columns should exist on AuditLog and be immutable
        immutable_cols = [
            'id', 'agentium_id', 'created_at', 'level', 'category',
            'actor_type', 'actor_id', 'action', 'target_type', 'target_id',
            'before_state', 'after_state', 'metadata_json', 'parent_audit_id',
            'correlation_id', 'duration_ms', 'memory_delta_mb'
        ]
        for col in immutable_cols:
            assert hasattr(AuditLog, col), f"Missing column {col} on AuditLog"

    def test_maintenance_mode_context_manager_sets_variable(self):
        """Verify context manager executes SET LOCAL commands."""
        mock_db = MagicMock()

        with audit_maintenance_mode(mock_db):
            pass

        # Should call execute twice: SET true, then SET false
        assert mock_db.execute.call_count == 2
        calls = [call[0][0].text for call in mock_db.execute.call_args_list]
        assert "SET LOCAL app.audit_maintenance_mode = 'true'" in calls[0]
        assert "SET LOCAL app.audit_maintenance_mode = 'false'" in calls[1]

    def test_maintenance_mode_resets_on_exception(self):
        """Verify context manager resets variable even on exception."""
        mock_db = MagicMock()

        try:
            with audit_maintenance_mode(mock_db):
                raise ValueError("test error")
        except ValueError:
            pass

        # Should still call SET false in finally block
        assert mock_db.execute.call_count == 2
        calls = [call[0][0].text for call in mock_db.execute.call_args_list]
        assert "SET LOCAL app.audit_maintenance_mode = 'false'" in calls[1]