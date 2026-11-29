"""
Integration tests for Admin routes audit logging.
Verifies that AuditLog entries are created for admin actions.
"""
import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime
from sqlalchemy.orm import Session

from backend.models.entities.user import User, ROLE_OBSERVER, ROLE_DEPUTY_SOVEREIGN, ROLE_PRIMARY_SOVEREIGN
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.api.routes.admin import (
    approve_user, reject_user, change_user_role, change_user_status,
    change_user_password, delete_user
)
from backend.api.routes.admin import RoleChangeRequest, UserStatusChangeRequest, AdminPasswordChangeRequest


class TestAdminRoutesAudit:
    """Verify Admin routes create central AuditLog entries."""

    @pytest.fixture
    def mock_db(self):
        return MagicMock(spec=Session)

    @pytest.fixture
    def mock_sovereign(self):
        user = MagicMock(spec=User)
        user.id = "user-001"
        user.email = "sovereign@example.com"
        user.username = "sovereign"
        user.is_sovereign = True
        user.is_admin = True
        user.effective_role = ROLE_PRIMARY_SOVEREIGN
        user.role = ROLE_PRIMARY_SOVEREIGN
        return user

    @pytest.fixture
    def mock_target_user(self):
        user = MagicMock(spec=User)
        user.id = "user-002"
        user.email = "target@example.com"
        user.username = "targetuser"
        user.is_active = False
        user.is_sovereign = False
        user.is_admin = False
        user.effective_role = ROLE_OBSERVER
        user.role = ROLE_OBSERVER
        user.status = "pending"
        return user

    @pytest.mark.asyncio
    async def test_approve_user_creates_audit_log(self, mock_db, mock_sovereign, mock_target_user):
        """approve_user creates AuditLog entry for user_approved."""
        # Mock queries: first for target user, second for current user (sovereign)
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_target_user
            else:
                mock_filter.first.return_value = mock_sovereign
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.api.routes.admin.require_admin", return_value={
            "username": "sovereign",
            "user_id": "user-001",
            "is_admin": True,
            "role": "primary_sovereign",
            "is_active": True,
        }):
            result = await approve_user(user_id="user-002", admin={
                "username": "sovereign",
                "user_id": "user-001",
                "is_admin": True,
                "role": "primary_sovereign",
                "is_active": True,
            }, db=mock_db)

        assert result["message"] == f"User {mock_target_user.username} approved successfully"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "user_approved"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "admin"
        assert audit_entry.actor_id == "sovereign"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert audit_entry.success == 'Y'

    @pytest.mark.asyncio
    async def test_reject_user_creates_audit_log(self, mock_db, mock_sovereign, mock_target_user):
        """reject_user creates AuditLog entry for user_rejected."""
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_target_user
            else:
                mock_filter.first.return_value = mock_sovereign
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.api.routes.admin.require_admin", return_value={
            "username": "sovereign",
            "user_id": "user-001",
            "is_admin": True,
            "role": "primary_sovereign",
            "is_active": True,
        }):
            result = await reject_user(user_id="user-002", admin={
                "username": "sovereign",
                "user_id": "user-001",
                "is_admin": True,
                "role": "primary_sovereign",
                "is_active": True,
            }, db=mock_db)

        assert result["message"] == f"User {mock_target_user.username} rejected and removed"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "user_rejected"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "admin"
        assert audit_entry.actor_id == "sovereign"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert audit_entry.success == 'Y'

    @pytest.mark.asyncio
    async def test_change_user_role_creates_audit_log(self, mock_db, mock_sovereign, mock_target_user):
        """change_user_role creates AuditLog entry for user_role_changed."""
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_target_user
            else:
                mock_filter.first.return_value = mock_sovereign
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.api.routes.admin.require_admin", return_value={
            "username": "sovereign",
            "user_id": "user-001",
            "is_admin": True,
            "role": "primary_sovereign",
            "is_active": True,
        }):
            request = RoleChangeRequest(new_role=ROLE_DEPUTY_SOVEREIGN)
            result = await change_user_role(
                user_id="user-002",
                request=request,
                admin={
                    "username": "sovereign",
                    "user_id": "user-001",
                    "is_admin": True,
                    "role": "primary_sovereign",
                    "is_active": True,
                },
                db=mock_db
            )

        assert result["message"] == f"Role updated for {mock_target_user.username}"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "user_role_changed"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "admin"
        assert audit_entry.actor_id == "sovereign"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert audit_entry.success == 'Y'
        import json
        meta = json.loads(audit_entry.metadata_json)
        assert meta["old_role"] == ROLE_OBSERVER
        assert meta["new_role"] == ROLE_DEPUTY_SOVEREIGN

    @pytest.mark.asyncio
    async def test_change_user_status_creates_audit_log(self, mock_db, mock_sovereign, mock_target_user):
        """change_user_status creates AuditLog entry for user_status_changed."""
        mock_target_user.is_active = True

        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_target_user
            else:
                mock_filter.first.return_value = mock_sovereign
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.api.routes.admin.require_admin", return_value={
            "username": "sovereign",
            "user_id": "user-001",
            "is_admin": True,
            "role": "primary_sovereign",
            "is_active": True,
        }):
            request = UserStatusChangeRequest(is_active=False)
            result = await change_user_status(
                user_id="user-002",
                request=request,
                admin={
                    "username": "sovereign",
                    "user_id": "user-001",
                    "is_admin": True,
                    "role": "primary_sovereign",
                    "is_active": True,
                },
                db=mock_db
            )

        assert result["message"] == f"User {mock_target_user.username} deactivated successfully"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "user_status_changed"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "admin"
        assert audit_entry.actor_id == "sovereign"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert audit_entry.success == 'Y'
        import json
        meta = json.loads(audit_entry.metadata_json)
        assert meta["old_status"] is True
        assert meta["new_status"] is False

    @pytest.mark.asyncio
    async def test_change_user_password_creates_audit_log(self, mock_db, mock_sovereign, mock_target_user):
        """change_user_password creates AuditLog entry for admin_password_change."""
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_target_user
            else:
                mock_filter.first.return_value = mock_sovereign
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.api.routes.admin.require_admin", return_value={
            "username": "sovereign",
            "user_id": "user-001",
            "is_admin": True,
            "role": "primary_sovereign",
            "is_active": True,
        }):
            with patch("backend.api.routes.admin.User.hash_password", return_value="newhash"):
                request = AdminPasswordChangeRequest(new_password="newpassword123")
                result = await change_user_password(
                    user_id="user-002",
                    request=request,
                    admin={
                        "username": "sovereign",
                        "user_id": "user-001",
                        "is_admin": True,
                        "role": "primary_sovereign",
                        "is_active": True,
                    },
                    db=mock_db
                )

        assert result["message"] == f"Password changed for user {mock_target_user.username}"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "admin_password_change"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "admin"
        assert audit_entry.actor_id == "sovereign"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert audit_entry.success == 'Y'

    @pytest.mark.asyncio
    async def test_delete_user_creates_audit_log(self, mock_db, mock_sovereign, mock_target_user):
        """delete_user creates AuditLog entry for user_deleted."""
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_target_user
            else:
                mock_filter.first.return_value = mock_sovereign
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.delete = MagicMock()

        with patch("backend.api.routes.admin.require_admin", return_value={
            "username": "sovereign",
            "user_id": "user-001",
            "is_admin": True,
            "role": "primary_sovereign",
            "is_active": True,
        }):
            result = await delete_user(
                user_id="user-002",
                admin={
                    "username": "sovereign",
                    "user_id": "user-001",
                    "is_admin": True,
                    "role": "primary_sovereign",
                    "is_active": True,
                },
                db=mock_db
            )

        assert result["message"] == f"User {mock_target_user.username} deleted successfully"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "user_deleted"
        assert audit_entry.category == AuditCategory.AUTHORIZATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "admin"
        assert audit_entry.actor_id == "sovereign"
        assert audit_entry.target_type == "user"
        assert audit_entry.target_id == "user-002"
        assert audit_entry.success == 'Y'