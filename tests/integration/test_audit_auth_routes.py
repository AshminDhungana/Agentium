"""
Integration tests for Auth routes audit logging.
Verifies that AuditLog entries are created for authentication actions.
"""
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime
from sqlalchemy.orm import Session

from backend.models.entities.user import User
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.api.routes.auth import (
    login, logout, signup, change_password
)


class TestAuthRoutesAudit:
    """Verify Auth routes create central AuditLog entries."""

    @pytest.fixture
    def mock_db(self):
        return MagicMock(spec=Session)

    @pytest.fixture
    def mock_user(self):
        user = MagicMock(spec=User)
        user.id = "user-001"
        user.username = "testuser"
        user.email = "test@example.com"
        user.hashed_password = "hashed_password"
        user.is_active = True
        user.is_pending = False
        user.is_admin = False
        user.is_sovereign = False
        user.role = "observer"
        user.effective_role = "observer"
        user.last_login_at = None
        user.updated_at = None
        user.created_at = datetime.utcnow()
        user.to_dict.return_value = {
            "id": "user-001",
            "username": "testuser",
            "email": "test@example.com",
            "is_active": True,
            "is_admin": False,
            "is_pending": False,
            "role": "observer",
            "effective_role": "observer",
            "can_veto": False,
            "is_sovereign": False,
        }
        return user

    @pytest.fixture
    def mock_request(self):
        request = MagicMock()
        request.client.host = "127.0.0.1"
        return request

    @pytest.fixture
    def mock_credentials(self):
        creds = MagicMock()
        creds.credentials = "test-token"
        return creds

    @pytest.mark.asyncio
    async def test_login_success_creates_audit_log(self, mock_db, mock_user, mock_request):
        """login creates AuditLog entry for login_success."""
        # Mock User.authenticate to return the user
        with patch("backend.api.routes.auth.User.authenticate", return_value=mock_user):
            with patch("backend.api.routes.auth.create_access_token", return_value="access-token-123"):
                with patch("backend.api.routes.auth.create_refresh_token", return_value="refresh-token-123"):
                    with patch("backend.api.routes.auth._clear_rate_limit"):
                        mock_db.add = MagicMock()
                        mock_db.commit = MagicMock()
                        mock_db.query.return_value.filter.return_value.first.return_value = mock_user

                        # Create LoginRequest payload
                        from backend.api.routes.auth import LoginRequest
                        payload = LoginRequest(username="testuser", password="password123")

                        result = await login(request=mock_request, payload=payload, db=mock_db)

        assert result.access_token == "access-token-123"
        assert result.refresh_token == "refresh-token-123"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "login_success"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "testuser"
        assert audit_entry.success == 'Y'
        assert "logged" in audit_entry.description.lower()

    @pytest.mark.asyncio
    async def test_login_failed_creates_audit_log(self, mock_db, mock_request):
        """login creates AuditLog entry for login_failed on invalid credentials."""
        # Mock User.authenticate to return None (invalid credentials)
        with patch("backend.api.routes.auth.User.authenticate", return_value=None):
            with patch("backend.api.routes.auth._check_rate_limit"):
                mock_db.add = MagicMock()
                mock_db.commit = MagicMock()

                from backend.api.routes.auth import LoginRequest
                payload = LoginRequest(username="nonexistent", password="wrongpassword")

                # The login function raises UnauthorizedError on failure
                from backend.core.exceptions import UnauthorizedError
                with pytest.raises(UnauthorizedError):
                    await login(request=mock_request, payload=payload, db=mock_db)

        # Verify AuditLog entry created for failed login
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "login_failed"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.success == 'N'

    @pytest.mark.asyncio
    async def test_login_inactive_user_creates_audit_log(self, mock_db, mock_user, mock_request):
        """login creates AuditLog entry for login_failed_inactive on inactive/pending account."""
        mock_user.is_active = False
        mock_user.is_pending = True

        with patch("backend.api.routes.auth.User.authenticate", return_value=mock_user):
            with patch("backend.api.routes.auth._check_rate_limit"):
                mock_db.add = MagicMock()
                mock_db.commit = MagicMock()

                from backend.api.routes.auth import LoginRequest
                payload = LoginRequest(username="testuser", password="password123")

                from backend.core.exceptions import ForbiddenError
                with pytest.raises(ForbiddenError):
                    await login(request=mock_request, payload=payload, db=mock_db)

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "login_failed_inactive"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.success == 'N'

    @pytest.mark.asyncio
    async def test_logout_creates_audit_log(self, mock_db, mock_user, mock_request, mock_credentials):
        """logout creates AuditLog entry for logout."""
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()

        # Mock get_current_active_user dependency and clear_user_session
        with patch("backend.api.routes.auth.get_current_active_user", return_value={
            "username": "testuser",
            "user_id": "user-001",
            "is_admin": False,
            "role": "observer",
            "is_active": True,
        }):
            with patch("backend.api.routes.auth.clear_user_session"):
                result = await logout(request=mock_request, credentials=mock_credentials, current_user={
                    "username": "testuser",
                    "user_id": "user-001",
                    "is_admin": False,
                    "role": "observer",
                    "is_active": True,
                }, db=mock_db)

        assert result.status == "success"
        assert result.message == "Logged out successfully"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "logout"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "testuser"
        assert audit_entry.success == 'Y'

    @pytest.mark.asyncio
    async def test_signup_creates_audit_log(self, mock_db, mock_request):
        """signup creates AuditLog entry for signup_request."""
        # Mock no existing user
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        # Mock User.create_user
        mock_new_user = MagicMock(spec=User)
        mock_new_user.id = "user-new-123"
        mock_new_user.username = "newuser"
        mock_new_user.email = "new@example.com"
        mock_new_user.is_active = False
        mock_new_user.is_pending = True
        mock_new_user.is_admin = False
        mock_new_user.role = "observer"

        with patch("backend.api.routes.auth.User.create_user", return_value=mock_new_user):
            from backend.api.routes.auth import SignupRequest
            payload = SignupRequest(username="newuser", email="new@example.com", password="password123")

            result = await signup(request=mock_request, payload=payload, db=mock_db)

        assert result.success is True
        assert result.user_id == "user-new-123"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "signup_request"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.success == 'Y'
        assert "registered" in audit_entry.description.lower()

    @pytest.mark.asyncio
    async def test_change_password_creates_audit_log(self, mock_db, mock_user):
        """change_password creates AuditLog entry for password_changed."""
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user

        # Mock User.verify_password to return True (correct old password)
        with patch("backend.api.routes.auth.User.verify_password", return_value=True):
            with patch("backend.api.routes.auth.User.hash_password", return_value="newhash"):
                with patch("backend.api.routes.auth.get_current_active_user", return_value={
                    "username": "testuser",
                    "user_id": "user-001",
                    "is_admin": False,
                    "role": "observer",
                    "is_active": True,
                }):
                    from backend.api.routes.auth import ChangePasswordRequest
                    payload = ChangePasswordRequest(old_password="oldpass", new_password="newpass123")

                    result = await change_password(request=MagicMock(), payload=payload, current_user={
                        "username": "testuser",
                        "user_id": "user-001",
                        "is_admin": False,
                        "role": "observer",
                        "is_active": True,
                    }, db=mock_db)

        assert result["status"] == "success"
        assert result["message"] == "Password updated successfully"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "password_changed"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "user"
        assert audit_entry.actor_id == "testuser"
        assert audit_entry.success == 'Y'

    @pytest.mark.asyncio
    async def test_change_password_wrong_old_creates_audit_log(self, mock_db, mock_user):
        """change_password creates AuditLog entry for password_change_failed on wrong old password."""
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_user

        # Mock User.verify_password to return False (wrong old password)
        with patch("backend.api.routes.auth.User.verify_password", return_value=False):
            with patch("backend.api.routes.auth.get_current_active_user", return_value={
                "username": "testuser",
                "user_id": "user-001",
                "is_admin": False,
                "role": "observer",
                "is_active": True,
            }):
                from backend.api.routes.auth import ChangePasswordRequest
                payload = ChangePasswordRequest(old_password="wrongpass", new_password="newpass123")

                from backend.core.exceptions import BadRequestError
                with pytest.raises(BadRequestError):
                    await change_password(request=MagicMock(), payload=payload, current_user={
                        "username": "testuser",
                        "user_id": "user-001",
                        "is_admin": False,
                        "role": "observer",
                        "is_active": True,
                    }, db=mock_db)

        # Verify AuditLog entry created for failed password change
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "password_change_failed"
        assert audit_entry.category == AuditCategory.AUTHENTICATION
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.success == 'N'