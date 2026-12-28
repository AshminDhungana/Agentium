"""
RBAC Service
Provides core logic for role-based access control and capability delegation.
"""
from typing import List, Optional, Set
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from fastapi import status
from backend.core.exceptions import BadRequestError, UnauthorizedError, ForbiddenError, NotFoundError, ConflictError, TooLargeError, RateLimitError, InternalServerError, ServiceUnavailableError

from backend.models.entities.user import (
    User,
    ROLE_PRIMARY_SOVEREIGN,
    ROLE_DEPUTY_SOVEREIGN,
    ROLE_OBSERVER,
)
from backend.models.entities.delegation import Delegation
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory


# ── Capabilities ───────────────────────────────────────────────────────────────
# These constants are imported directly by the RBAC route layer so the frontend
# /capabilities endpoint always reflects the true backend-enforced set.

CAPABILITY_VETO = "veto"
CAPABILITY_CONFIGURE_AGENTS = "configure_agents"
CAPABILITY_EXECUTE_TASKS = "execute_tasks"
CAPABILITY_MANAGE_USERS = "manage_users"

VALID_CAPABILITIES: Set[str] = {
    CAPABILITY_VETO,
    CAPABILITY_CONFIGURE_AGENTS,
    CAPABILITY_EXECUTE_TASKS,
    CAPABILITY_MANAGE_USERS,
}

# Role-based default capabilities
ROLE_CAPABILITIES: dict = {
    ROLE_PRIMARY_SOVEREIGN: VALID_CAPABILITIES,
    ROLE_DEPUTY_SOVEREIGN: {CAPABILITY_VETO, CAPABILITY_CONFIGURE_AGENTS, CAPABILITY_EXECUTE_TASKS},
    ROLE_OBSERVER: set(),  # Read-only
}


class RBACService:
    """RBACService."""
    @staticmethod
    def get_effective_permissions(user: User) -> Set[str]:
        """Combine base role permissions with active delegations."""
        permissions = set(ROLE_CAPABILITIES.get(user.effective_role, set()))

        # delegations_received is now lazy="select" so this triggers a single
        # SELECT rather than the N+1 pattern that "dynamic" caused.
        for delegation in user.delegations_received:
            if delegation.is_active:
                permissions.update(delegation.capabilities)

        return permissions

    @staticmethod
    def has_permission(user: User, capability: str) -> bool:
        """Check if user has a specific capability."""
        return capability in RBACService.get_effective_permissions(user)

    @staticmethod
    def delegate_capabilities(
        db: Session,
        grantor: User,
        grantee_id: str,
        capabilities: List[str],
        expires_at: Optional[datetime] = None,
        reason: Optional[str] = None
    ) -> Delegation:
        """Create a new delegation of capabilities."""
        if not grantor.is_sovereign:
            raise ForbiddenError(error="Only the Primary Sovereign can delegate capabilities.", code="ONLY_THE_PRIMARY_SOVEREIGN_CAN")

        grantee = db.query(User).filter(User.id == grantee_id).first()
        if not grantee:
            raise NotFoundError(error="Grantee user not found.", code="GRANTEE_USER_NOT_FOUND")

        # Validate capabilities against the canonical set
        invalid_caps = set(capabilities) - VALID_CAPABILITIES
        if invalid_caps:
            raise BadRequestError(error=f"Invalid capabilities: {sorted(invalid_caps)}", code="INVALID_CAPABILITIES")

        delegation = Delegation(
            grantor_id=grantor.id,
            grantee_id=grantee.id,
            capabilities=capabilities,
            expires_at=expires_at,
            reason=reason
        )

        db.add(delegation)
        db.commit()
        db.refresh(delegation)

        # Audit log for privilege escalation
        audit_entry = AuditLog.log(
            level=AuditLevel.WARNING,
            category=AuditCategory.AUTHORIZATION,
            actor_type="user",
            actor_id=grantor.id,
            action="privilege_escalation",
            target_type="user",
            target_id=grantee.id,
            description=f"Delegated capabilities: {', '.join(capabilities)}",
            success=True,
            meta_data={"capabilities": capabilities, "delegation_id": delegation.id, "reason": reason, "expires_at": expires_at.isoformat() if expires_at else None}
        )
        db.add(audit_entry)
        db.commit()

        return delegation

    @staticmethod
    def revoke_delegation(db: Session, actor: User, delegation_id: str) -> Delegation:
        """Revoke an active delegation."""
        delegation = db.query(Delegation).filter(Delegation.id == delegation_id).first()
        if not delegation:
            raise NotFoundError(error="Delegation not found.", code="DELEGATION_NOT_FOUND")

        # Only Sovereign or the original grantor can revoke
        if not actor.is_sovereign and actor.id != delegation.grantor_id:
            raise ForbiddenError(error="Not authorized to revoke this delegation.", code="NOT_AUTHORIZED_TO_REVOKE_THIS")

        delegation.revoke()
        
        # Audit log for capability revocation
        audit_entry = AuditLog.log(
            level=AuditLevel.INFO,
            category=AuditCategory.AUTHORIZATION,
            actor_type="user",
            actor_id=actor.id,
            action="privilege_revocation",
            target_type="user",
            target_id=delegation.grantee_id,
            description=f"Revoked delegation {delegation.id}",
            success=True,
            meta_data={"delegation_id": delegation.id}
        )
        db.add(audit_entry)
        db.commit()
        db.refresh(delegation)
        return delegation

    @staticmethod
    def transfer_emergency_override(
        db: Session,
        current_sovereign: User,
        new_sovereign_id: str,
        reason: str
    ) -> Delegation:
        """Transfer primary sovereign role in an emergency."""
        if not current_sovereign.is_sovereign:
            raise ForbiddenError(error="Only the Primary Sovereign can transfer authority.", code="ONLY_THE_PRIMARY_SOVEREIGN_CAN")

        new_sovereign = db.query(User).filter(User.id == new_sovereign_id).first()
        if not new_sovereign:
            raise NotFoundError(error="Target user not found.", code="TARGET_USER_NOT_FOUND")

        # Record the emergency delegation (full capabilities)
        delegation = Delegation(
            grantor_id=current_sovereign.id,
            grantee_id=new_sovereign.id,
            capabilities=list(VALID_CAPABILITIES),
            reason=reason,
            is_emergency=True
        )
        db.add(delegation)

        # Swap roles
        current_sovereign.role = ROLE_DEPUTY_SOVEREIGN
        new_sovereign.role = ROLE_PRIMARY_SOVEREIGN
        # Backward compatibility
        current_sovereign.is_admin = False
        new_sovereign.is_admin = True

        # Audit log for emergency transfer
        audit_entry = AuditLog.log(
            level=AuditLevel.EMERGENCY,
            category=AuditCategory.AUTHORIZATION,
            actor_type="user",
            actor_id=current_sovereign.id,
            action="privilege_escalation",
            target_type="user",
            target_id=new_sovereign.id,
            description="Transferred Primary Sovereign role via emergency override.",
            success=True,
            meta_data={"reason": reason, "delegation_id": delegation.id}
        )
        db.add(audit_entry)
        db.commit()
        db.refresh(delegation)
        db.refresh(current_sovereign)
        db.refresh(new_sovereign)

        return delegation

    @staticmethod
    def assign_role(
        db: Session,
        actor: User,
        target_user_id: str,
        new_role: str,
        role_expires_at: Optional[datetime] = None,
    ) -> User:
        """
        Assign a new RBAC role to a user.

        Only Sovereign or admin users may call this.  Updates the target's
        ``role`` column and keeps ``is_admin`` in sync for backward compat.
        """
        from backend.models.entities.user import VALID_ROLES, ROLE_PRIMARY_SOVEREIGN

        if not (actor.is_sovereign or actor.is_admin):
            raise ForbiddenError(
                error="Only Sovereign or admin users can assign roles.",
                code="INSUFFICIENT_PERMISSIONS",
            )

        if new_role not in VALID_ROLES:
            raise BadRequestError(
                error=f"Invalid role '{new_role}'. Must be one of: {sorted(VALID_ROLES)}",
                code="INVALID_ROLE",
            )

        target = db.query(User).filter(User.id == target_user_id).first()
        if not target:
            raise NotFoundError(
                error="Target user not found.",
                code="TARGET_USER_NOT_FOUND",
            )

        old_role = target.effective_role
        target.role = new_role
        target.role_expires_at = role_expires_at
        # Keep is_admin in sync for backward compatibility
        target.is_admin = (new_role == ROLE_PRIMARY_SOVEREIGN)

        # Audit log
        audit_entry = AuditLog.log(
            level=AuditLevel.WARNING,
            category=AuditCategory.AUTHORIZATION,
            actor_type="user",
            actor_id=actor.id,
            action="role_assignment",
            target_type="user",
            target_id=target.id,
            description=f"Changed role from '{old_role}' to '{new_role}'",
            success=True,
            meta_data={
                "old_role": old_role,
                "new_role": new_role,
                "expires_at": role_expires_at.isoformat() if role_expires_at else None,
            },
        )
        db.add(audit_entry)
        db.commit()
        db.refresh(target)
        return target

    @staticmethod
    def expire_stale_delegations(db: Session) -> int:
        """Scan and auto-revoke any delegations that have passed their expiry time."""
        now = datetime.now(timezone.utc)
        candidates = db.query(Delegation).filter(
            Delegation.revoked_at == None,
            Delegation.expires_at != None,
        ).all()

        count = 0
        for delegation in candidates:
            expires = (
                delegation.expires_at.replace(tzinfo=timezone.utc)
                if delegation.expires_at.tzinfo is None
                else delegation.expires_at
            )
            if now >= expires:
                delegation.revoke()
                audit_entry = AuditLog.log(
                    level=AuditLevel.INFO,
                    category=AuditCategory.AUTHORIZATION,
                    actor_type="system",
                    actor_id="RBAC_EXPIRY_MONITOR",
                    action="delegation_expired",
                    target_type="user",
                    target_id=delegation.grantee_id,
                    description=f"Auto-revoked expired delegation {delegation.id}",
                    success=True,
                    meta_data={
                        "delegation_id": delegation.id,
                        "grantor_id": delegation.grantor_id,
                        "expires_at": delegation.expires_at.isoformat(),
                    },
                )
                db.add(audit_entry)
                count += 1

        if count > 0:
            db.commit()

        return count