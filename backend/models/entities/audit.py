"""
Comprehensive audit system for Agentium.
Records all actions for transparency, accountability, and debugging.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer, Enum, JSON, Index, Boolean, Float
from sqlalchemy.orm import relationship
from .base import BaseEntity
import enum
import json

# Import PII scrubber for defense-in-depth redaction
from backend.core.pii_scrubber import sanitize_dict_pii, RedactionMode

class AuditLevel(str, enum.Enum):
    """Severity/Importance levels for audit events."""
    DEBUG = "debug"           # Development only
    INFO = "info"             # Normal operations
    NOTICE = "notice"         # Significant but expected
    WARNING = "warning"       # Potentially problematic
    CRITICAL = "critical"     # Serious issues
    EMERGENCY = "emergency"   # System-compromising

class AuditCategory(str, enum.Enum):
    """Categories of audit events."""
    SYSTEM = "system"                 # system startup/shutdown
    AGENT_LIFECYCLE = "agent_lifecycle"  # spawn, terminate, status change
    CONSTITUTION = "constitution"     # amendments, ethos updates
    TASK = "task"                     # task creation, assignment, completion
    VOTING = "voting"                 # deliberation, votes cast
    AUTHENTICATION = "authentication" # login, logout, permission checks
    AUTHORIZATION = "authorization"   # permission checks, access denials
    COMMUNICATION = "communication"   # messages between agents
    EXECUTION = "execution"           # code execution, tool usage
    DATA_ACCESS = "data_access"       # database queries, file access
    EXTERNAL_API = "external_api"     # calls to external services
    SECURITY = "security"             # violations, suspicious activity
    GOVERNANCE = "governance"

class AuditLog(BaseEntity):
    """
    Central audit log for all Agentium activities.
    Immutable record of who did what, when, and with what result.
    """

    __tablename__ = 'audit_logs'

    # Classification
    level = Column(Enum(AuditLevel), default=AuditLevel.INFO, nullable=False, index=True)
    category = Column(Enum(AuditCategory), nullable=False, index=True)

    # Actor identification
    actor_type = Column(String(20), nullable=False)  # agent, sovereign, system
    # C4: Widened from String(10) to String(100).
    # Usernames are up to 50 chars; the old size caused silent truncation
    # and DB errors once audit entries are correctly persisted.
    actor_id = Column(String(100), nullable=False, index=True)

    # Action details
    action = Column(String(100), nullable=False)  # e.g., "task_assigned", "constitution_amended"
    description = Column(Text, nullable=True)  # Human-readable description

    # Target (what was acted upon)
    target_type = Column(String(50), nullable=True)  # task, agent, constitution, etc.
    target_id = Column(String(36), nullable=True, index=True)  # UUID of target

    # Context
    session_id = Column(String(100), nullable=True, index=True)  # WebSocket/HTTP session
    ip_address = Column(String(45), nullable=True)  # IPv4 or IPv6

    # Detailed data
    before_state = Column(Text, nullable=True)  # State before action
    after_state = Column(Text, nullable=True)   # State after action
    metadata_json = Column(Text, nullable=True)      # ✅ FIXED: Changed from 'metadata' to 'metadata_json'
    screenshot_url = Column(String(500), nullable=True) # Used for Phase 10 Browser Control evidence


    # Result
    success = Column(String(5), default='Y', nullable=False)  # Y/N or True/False
    result_message = Column(Text, nullable=True)
    error_code = Column(String(50), nullable=True)
    error_details = Column(Text, nullable=True)

    # Chain of custody
    parent_audit_id = Column(String(36), ForeignKey('audit_logs.id'), nullable=True)
    correlation_id = Column(String(36), nullable=True, index=True)  # Groups related events

    # Performance
    duration_ms = Column(Integer, nullable=True)  # Action duration in milliseconds
    memory_delta_mb = Column(Integer, nullable=True)  # Memory impact

    # Relationships
    parent = relationship("AuditLog", remote_side="AuditLog.id", backref="children")

    # Indexes for performance
    __table_args__ = (
        Index('idx_audit_timestamp', 'created_at'),
        Index('idx_audit_actor_action', 'actor_id', 'action'),
        Index('idx_audit_level_category', 'level', 'category'),
        Index('idx_audit_correlation', 'correlation_id'),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.agentium_id:
            import uuid as _uuid
            self.agentium_id = f"A{_uuid.uuid4().hex[:9]}"

    @classmethod
    def log(cls,
            level: AuditLevel,
            category: AuditCategory,
            actor_type: str,
            actor_id: str,
            action: str,
            target_type: str = None,
            target_id: str = None,
            description: str = None,
            success: bool = True,
            before_state: Dict = None,
            after_state: Dict = None,
            meta_data: Dict = None,  # ✅ FIXED: Changed parameter name
            screenshot_url: str = None,
            **kwargs) -> 'AuditLog':
        """
        Factory method to create an audit log entry.

        IMPORTANT: This method only creates the ORM object — it does NOT
        persist it.  Callers MUST do:
            entry = AuditLog.log(...)
            db.add(entry)
            db.commit()   # or rely on the route's session commit
        """
        import uuid as _uuid
        # Truncate actor_id defensively so it never exceeds the column width.
        safe_actor_id = str(actor_id)[:100] if actor_id else "unknown"

        # Defense in depth: Redact PII from sensitive data fields before persistence
        # Use FULL_REDACT mode for audit logs (complete replacement for maximum security)
        if before_state:
            before_state = sanitize_dict_pii(before_state, mode=RedactionMode.FULL_REDACT)
        if after_state:
            after_state = sanitize_dict_pii(after_state, mode=RedactionMode.FULL_REDACT)
        if meta_data:
            meta_data = sanitize_dict_pii(meta_data, mode=RedactionMode.FULL_REDACT)

        entry = cls(
            agentium_id=f"A{_uuid.uuid4().hex[:9]}",  # exactly 10 chars, fits String(10)
            level=level,
            category=category,
            actor_type=actor_type,
            actor_id=safe_actor_id,
            action=action,
            description=description,
            target_type=target_type,
            target_id=target_id,
            success='Y' if success else 'N',
            before_state=json.dumps(before_state) if before_state else None,
            after_state=json.dumps(after_state) if after_state else None,
            metadata_json=json.dumps(meta_data) if meta_data else None,
            screenshot_url=screenshot_url,
            **kwargs
        )
        return entry

    @classmethod
    def system_log(cls, action: str, description: str, level: AuditLevel = AuditLevel.INFO):
        """Shortcut for system-level events."""
        return cls.log(
            level=level,
            category=AuditCategory.SYSTEM,
            actor_type='system',
            actor_id='SYSTEM',
            action=action,
            description=description
        )

    @classmethod
    def security_log(cls, action: str, actor_id: str, description: str, success: bool = False):
        """Shortcut for security events."""
        return cls.log(
            level=AuditLevel.CRITICAL if not success else AuditLevel.WARNING,
            category=AuditCategory.SECURITY,
            actor_type='agent',
            actor_id=actor_id,
            action=action,
            description=description,
            success=success
        )

    def add_child_event(self, child_event: 'AuditLog'):
        """Link a related event as child."""
        child_event.parent_audit_id = self.id
        child_event.correlation_id = self.correlation_id or self.id

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'level': self.level.value,
            'category': self.category.value,
            'actor': {
                'type': self.actor_type,
                'id': self.actor_id
            },
            'action': self.action,
            'description': self.description,
            'target': {
                'type': self.target_type,
                'id': self.target_id
            } if self.target_type else None,
            'result': {
                'success': self.success == 'Y',
                'message': self.result_message,
                'error': self.error_code
            },
            'timestamp': self.created_at.isoformat(),
            'duration_ms': self.duration_ms,
            'metadata': json.loads(self.metadata_json) if self.metadata_json else None,
            'screenshot_url': self.screenshot_url
        })
        return base


class ConstitutionViolation(BaseEntity):
    """
    Special audit table for constitution violations.
    Tracks when agents attempt or succeed in violating the supreme law.
    """

    __tablename__ = 'constitution_violations'

    # Violator
    agentium_id = Column(String(10), ForeignKey('agents.agentium_id'), nullable=False)

    # Violation details
    violation_type = Column(String(50), nullable=False)  # e.g., "unauthorized_action"
    violated_article = Column(String(50), nullable=True)  # Which constitution article
    description = Column(Text, nullable=False)
    severity = Column(Enum(AuditLevel), default=AuditLevel.WARNING, nullable=False)

    # The action attempted
    attempted_action = Column(Text, nullable=False)
    context = Column(JSON, nullable=True)  # Full context of the situation

    # Detection
    detected_by = Column(String(10), nullable=False)  # Agent or system that caught it
    detection_method = Column(String(50), nullable=True)  # e.g., "pre_execution_check"

    # Resolution
    blocked = Column(Boolean, default=True)  # Whether the action was prevented
    auto_terminated = Column(Boolean, default=False)  # Agent was auto-terminated
    escalated_to = Column(String(10), nullable=True)  # Head of Council alerted

    # Human review
    reviewed_by_sovereign = Column(Boolean, default=False)
    sovereign_decision = Column(String(20), nullable=True)  # override, confirm, pardon
    review_notes = Column(Text, nullable=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not kwargs.get('agentium_id'):
            self.agentium_id = f"X{kwargs.get('agentium_id', '00000')}{datetime.utcnow().strftime('%H%M%S')}"

    def mark_reviewed(self, decision: str, notes: str = None):
        """Mark violation as reviewed by Sovereign."""
        self.reviewed_by_sovereign = True
        self.sovereign_decision = decision
        self.review_notes = notes

    def escalate(self, head_agentium_id: str):
        """Alert Head of Council about violation."""
        self.escalated_to = head_agentium_id

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'violator': self.agentium_id,
            'type': self.violation_type,
            'article': self.violated_article,
            'severity': self.severity.value,
            'action_attempted': self.attempted_action,
            'blocked': self.blocked,
            'auto_terminated': self.auto_terminated,
            'escalated': self.escalated_to is not None,
            'reviewed': self.reviewed_by_sovereign,
            'decision': self.sovereign_decision
        })
        return base


class SessionLog(BaseEntity):
    """
    Tracks user/agent sessions for activity analysis.
    Helps reconstruct what happened during a specific interaction.
    """

    __tablename__ = 'session_logs'

    session_id = Column(String(100), nullable=False, unique=True, index=True)
    session_type = Column(String(20), nullable=False)  # websocket, http, internal

    # Participant
    actor_type = Column(String(20), nullable=False)
    actor_id = Column(String(10), nullable=False, index=True)

    # Timing
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at = Column(DateTime, nullable=True)
    last_activity_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Activity summary
    requests_count = Column(Integer, default=0)
    tasks_created = Column(Integer, default=0)
    votes_cast = Column(Integer, default=0)
    messages_exchanged = Column(Integer, default=0)

    # Status
    termination_reason = Column(String(50), nullable=True)  # logout, timeout, error

    # Related audit entries
    audit_entries = relationship("AuditLog", foreign_keys=[AuditLog.session_id],
                                primaryjoin="SessionLog.session_id == AuditLog.session_id",
                                lazy="dynamic")

    def record_activity(self):
        """Update last activity timestamp."""
        self.last_activity_at = datetime.utcnow()

    def end_session(self, reason: str = "logout"):
        """Mark session as ended."""
        self.ended_at = datetime.utcnow()
        self.termination_reason = reason

    def is_active(self, timeout_seconds: int = 3600) -> bool:
        """Check if session is still active."""
        if self.ended_at:
            return False

        idle_time = (datetime.utcnow() - self.last_activity_at).total_seconds()
        return idle_time < timeout_seconds

    def add_audit(self, audit_entry: AuditLog):
        """Link an audit entry to this session."""
        audit_entry.session_id = self.session_id
        self.requests_count += 1

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        duration = None
        if self.ended_at and self.started_at:
            duration = (self.ended_at - self.started_at).total_seconds()

        base.update({
            'session_id': self.session_id,
            'actor': self.actor_id,
            'type': self.session_type,
            'duration_seconds': duration,
            'activity': {
                'requests': self.requests_count,
                'tasks': self.tasks_created,
                'votes': self.votes_cast,
                'messages': self.messages_exchanged
            },
            'status': 'active' if self.is_active() else 'ended',
            'started': self.started_at.isoformat(),
            'ended': self.ended_at.isoformat() if self.ended_at else None
        })
        return base


class HealthCheck(BaseEntity):
    """
    System health monitoring for observability.
    Tracks component status and performance metrics.
    """

    __tablename__ = 'health_checks'

    component = Column(String(50), nullable=False)  # e.g., "database", "head_council"
    status = Column(String(20), nullable=False)  # healthy, degraded, unhealthy
    latency_ms = Column(Integer, nullable=True)
    error_rate = Column(Float, nullable=True)  # 0.0 to 1.0

    # Metrics
    memory_usage_mb = Column(Integer, nullable=True)
    cpu_usage_percent = Column(Float, nullable=True)
    active_connections = Column(Integer, nullable=True)

    # Details
    check_output = Column(Text, nullable=True)  # JSON results
    last_error = Column(Text, nullable=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not kwargs.get('agentium_id'):
            component = kwargs.get('component', 'unknown')
            self.agentium_id = f"H{component[0].upper()}{datetime.utcnow().strftime('%H%M%S')}"

    def is_healthy(self) -> bool:
        """Check if component is healthy."""
        return self.status == 'healthy'

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base.update({
            'component': self.component,
            'status': self.status,
            'metrics': {
                'latency_ms': self.latency_ms,
                'error_rate': self.error_rate,
                'memory_mb': self.memory_usage_mb,
                'cpu_percent': self.cpu_usage_percent,
                'connections': self.active_connections
            },
            'issues': self.last_error
        })
        return base


class AuditLogArchive(BaseEntity):
    """
    Append-only long-term archive table for expired AuditLog records.
    Protected by PostgreSQL trigger rejecting UPDATE and unauthorized DELETE.
    """

    __tablename__ = 'audit_logs_archive'

    level = Column(Enum(AuditLevel), default=AuditLevel.INFO, nullable=False, index=True)
    category = Column(Enum(AuditCategory), nullable=False, index=True)
    actor_type = Column(String(20), nullable=False)
    actor_id = Column(String(100), nullable=False, index=True)
    action = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    target_type = Column(String(50), nullable=True)
    target_id = Column(String(36), nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    ip_address = Column(String(45), nullable=True)
    before_state = Column(Text, nullable=True)
    after_state = Column(Text, nullable=True)
    metadata_json = Column(Text, nullable=True)
    screenshot_url = Column(String(500), nullable=True)
    success = Column(String(5), default='Y', nullable=False)
    result_message = Column(Text, nullable=True)
    error_code = Column(String(50), nullable=True)
    error_details = Column(Text, nullable=True)
    parent_audit_id = Column(String(36), nullable=True)
    correlation_id = Column(String(36), nullable=True, index=True)
    duration_ms = Column(Integer, nullable=True)
    memory_delta_mb = Column(Integer, nullable=True)

    archived_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    archive_batch_id = Column(String(36), nullable=True, index=True)

    __table_args__ = (
        Index('idx_audit_archive_created_at', 'created_at'),
        Index('idx_audit_archive_archived_at', 'archived_at'),
        Index('idx_audit_archive_actor_action', 'actor_id', 'action'),
        Index('idx_audit_archive_correlation', 'correlation_id'),
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.agentium_id:
            import uuid as _uuid
            self.agentium_id = f"A{_uuid.uuid4().hex[:9]}"

    @classmethod
    def from_audit_log(
        cls,
        entry: AuditLog,
        archived_at: datetime,
        batch_id: str,
    ) -> "AuditLogArchive":
        """Create an AuditLogArchive snapshot from an AuditLog row."""
        return cls(
            id=entry.id,
            agentium_id=entry.agentium_id,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
            is_active=entry.is_active,
            deleted_at=entry.deleted_at,
            level=entry.level,
            category=entry.category,
            actor_type=entry.actor_type,
            actor_id=entry.actor_id,
            action=entry.action,
            description=entry.description,
            target_type=entry.target_type,
            target_id=entry.target_id,
            session_id=entry.session_id,
            ip_address=entry.ip_address,
            before_state=entry.before_state,
            after_state=entry.after_state,
            metadata_json=entry.metadata_json,
            screenshot_url=entry.screenshot_url,
            success=entry.success,
            result_message=entry.result_message,
            error_code=entry.error_code,
            error_details=entry.error_details,
            parent_audit_id=entry.parent_audit_id,
            correlation_id=entry.correlation_id,
            duration_ms=entry.duration_ms,
            memory_delta_mb=entry.memory_delta_mb,
            archived_at=archived_at,
            archive_batch_id=batch_id,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialize archived audit log in the same shape as AuditLog.to_dict()."""
        base = super().to_dict()
        base.update({
            'level': self.level.value if self.level else None,
            'category': self.category.value if self.category else None,
            'actor': {'type': self.actor_type, 'id': self.actor_id},
            'action': self.action,
            'description': self.description,
            'target': {'type': self.target_type, 'id': self.target_id} if self.target_id else None,
            'context': {'session_id': self.session_id, 'ip': self.ip_address},
            'result': {
                'success': self.success == 'Y',
                'message': self.result_message,
                'error_code': self.error_code,
            },
            'correlation_id': self.correlation_id,
            'duration_ms': self.duration_ms,
            'archived': True,
            'archived_at': self.archived_at.isoformat() if self.archived_at else None,
            'archive_batch_id': self.archive_batch_id,
        })
        return base