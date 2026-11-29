# tests/unit/services/test_rbac_audit.py
import pytest
import json
from unittest.mock import MagicMock, patch
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from backend.services.rbac_service import RBACService
from backend.models.entities.user import User, ROLE_PRIMARY_SOVEREIGN, ROLE_DEPUTY_SOVEREIGN, ROLE_OBSERVER
from backend.models.entities.delegation import Delegation
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.core.exceptions import ForbiddenError, NotFoundError, BadRequestError


@pytest.fixture
def mock_db():
    return MagicMock(spec=Session)


@pytest.fixture
def mock_grantor():
    """Primary Sovereign user who can delegate."""
    user = MagicMock(spec=User)
    user.id = "user-001"
    user.is_sovereign = True
    user.is_admin = True
    user.effective_role = ROLE_PRIMARY_SOVEREIGN
    user.role = ROLE_PRIMARY_SOVEREIGN
    return user


@pytest.fixture
def mock_grantee():
    """Target user for delegation."""
    user = MagicMock(spec=User)
    user.id = "user-002"
    user.is_sovereign = False
    user.is_admin = False
    user.effective_role = ROLE_OBSERVER
    user.role = ROLE_OBSERVER
    return user


@pytest.fixture
def mock_delegation():
    """Mock delegation object."""
    delegation = MagicMock(spec=Delegation)
    delegation.id = "delegation-123"
    delegation.grantor_id = "user-001"
    delegation.grantee_id = "user-002"
    delegation.capabilities = ["execute_tasks", "manage_users"]
    delegation.expires_at = datetime.utcnow() + timedelta(days=7)
    delegation.revoked_at = None
    delegation.is_active = True
    delegation.reason = "Test delegation"
    return delegation


class TestRBACServiceAudit:
    """Verify RBACService creates central AuditLog entries for privilege actions."""

    def test_delegate_capabilities_creates_audit_log(self, mock_db, mock_grantor, mock_grantee):
        """delegate_capabilities creates AuditLog entry for privilege_escalation."""
        # Service only queries for grantee user (no delegation query - it creates new)
        mock_query_user = MagicMock()
        mock_query_user.filter.return_value.first.return_value = mock_grantee
        mock_db.query.return_value = mock_query_user
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        # Execute
        with patch("backend.services.rbac_service.Delegation") as mock_delegation_class:
            mock_delegation = MagicMock()
            mock_delegation.id = "delegation-123"
            mock_delegation_class.return_value = mock_delegation

            result = RBACService.delegate_capabilities(
                mock_db,
                mock_grantor,
                "user-002",
                ["execute_tasks", "manage_users"],
                reason="Test delegation",
            )

        # Verify delegation returned
        assert result == mock_delegation

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "privilege_escalation"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "user-001"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert "Delegated capabilities" in audit_entry.description
        assert audit_entry.success == 'Y'  # Stores 'Y'/'N' string
        meta = json.loads(audit_entry.metadata_json)
        assert "execute_tasks" in meta["capabilities"]
        assert "manage_users" in meta["capabilities"]
        assert meta["delegation_id"] == "delegation-123"
        assert meta["reason"] == "Test delegation"

    def test_revoke_delegation_creates_audit_log(self, mock_db, mock_grantor, mock_delegation):
        """revoke_delegation creates AuditLog entry for privilege_revocation."""
        # Setup query for delegation
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_delegation
        mock_db.query.return_value = mock_query

        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        # Execute
        result = RBACService.revoke_delegation(mock_db, mock_grantor, "delegation-123")

        # Verify delegation returned
        assert result == mock_delegation

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "privilege_revocation"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "user-001"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert "Revoked delegation" in audit_entry.description
        assert audit_entry.success == 'Y'
        meta = json.loads(audit_entry.metadata_json)
        assert meta["delegation_id"] == "delegation-123"

    def test_assign_role_creates_audit_log(self, mock_db, mock_grantor, mock_grantee):
        """assign_role creates AuditLog entry for role_assignment."""
        # Setup query for target user
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_grantee
        mock_db.query.return_value = mock_query

        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        # Execute
        result = RBACService.assign_role(
            mock_db,
            mock_grantor,
            "user-002",
            ROLE_DEPUTY_SOVEREIGN,
            role_expires_at=datetime.utcnow() + timedelta(days=30),
        )

        # Verify target returned
        assert result == mock_grantee
        assert mock_grantee.role == ROLE_DEPUTY_SOVEREIGN

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "role_assignment"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "user-001"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert "Changed role from 'observer' to 'deputy_sovereign'" in audit_entry.description
        assert audit_entry.success == 'Y'
        meta = json.loads(audit_entry.metadata_json)
        assert meta["old_role"] == ROLE_OBSERVER
        assert meta["new_role"] == ROLE_DEPUTY_SOVEREIGN
        assert "expires_at" in meta

    def test_transfer_emergency_override_creates_audit_log(self, mock_db, mock_grantor, mock_grantee):
        """transfer_emergency_override creates AuditLog entry for privilege_escalation (EMERGENCY level)."""
        # Service only queries for new_sovereign user
        mock_query_user = MagicMock()
        mock_query_user.filter.return_value.first.return_value = mock_grantee
        mock_db.query.return_value = mock_query_user
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.services.rbac_service.Delegation") as mock_delegation_class:
            mock_delegation = MagicMock()
            mock_delegation.id = "delegation-123"
            mock_delegation_class.return_value = mock_delegation

            result = RBACService.transfer_emergency_override(
                mock_db,
                mock_grantor,
                "user-002",
                "Emergency transfer",
            )

        assert result == mock_delegation

        # Verify AuditLog entry created with EMERGENCY level
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "privilege_escalation"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.EMERGENCY
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "user-001"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert "Transferred Primary Sovereign role via emergency override" in audit_entry.description
        assert audit_entry.success == 'Y'
        meta = json.loads(audit_entry.metadata_json)
        assert meta["reason"] == "Emergency transfer"
        assert meta["delegation_id"] == "delegation-123"


class TestRBACServiceAuditCoverage:
    """Document the audit coverage status for RBACService - all covered via central AuditLog."""

    def test_delegate_capabilities_uses_central_auditlog(self, mock_db, mock_grantor, mock_grantee):
        """Confirm: delegate_capabilities uses AuditLog.log() - central coverage."""
        mock_query_user = MagicMock()
        mock_query_user.filter.return_value.first.return_value = mock_grantee
        mock_db.query.return_value = mock_query_user
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.services.rbac_service.Delegation") as mock_delegation_class:
            mock_delegation = MagicMock()
            mock_delegation.id = "delegation-123"
            mock_delegation_class.return_value = mock_delegation

            RBACService.delegate_capabilities(mock_db, mock_grantor, "user-002", ["execute_tasks"])

        # Verify central AuditLog was used
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

    def test_revoke_delegation_uses_central_auditlog(self, mock_db, mock_grantor, mock_delegation):
        """Confirm: revoke_delegation uses AuditLog.log() - central coverage."""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_delegation
        mock_db.query.return_value = mock_query
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        RBACService.revoke_delegation(mock_db, mock_grantor, "delegation-123")

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

    def test_assign_role_uses_central_auditlog(self, mock_db, mock_grantor, mock_grantee):
        """Confirm: assign_role uses AuditLog.log() - central coverage."""
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = mock_grantee
        mock_db.query.return_value = mock_query
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        RBACService.assign_role(mock_db, mock_grantor, "user-002", ROLE_DEPUTY_SOVEREIGN)

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1