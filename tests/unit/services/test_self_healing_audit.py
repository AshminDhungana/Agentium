# tests/unit/services/test_self_healing_audit.py
import pytest
from unittest.mock import MagicMock, patch, call
from sqlalchemy.orm import Session

from backend.services.self_healing_service import SelfHealingService
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.models.entities.agents import Agent, AgentType, AgentStatus
from backend.models.entities.task import Task, TaskStatus, TaskPriority


class TestSelfHealingServiceAudit:
    """Verify SelfHealingService creates AuditLog entries for all security actions."""

    @pytest.fixture
    def mock_db(self):
        return MagicMock(spec=Session)

    @pytest.fixture
    def mock_agent(self):
        agent = MagicMock(spec=Agent)
        agent.agentium_id = "A000001"
        agent.name = "Test Agent"
        agent.status = AgentStatus.WORKING
        agent.is_active = True
        agent.last_heartbeat_at = None
        agent.current_task_id = None
        agent.agent_type = AgentType.TASK_AGENT
        agent.parent_id = None
        agent.incarnation_number = 1
        agent.is_persistent = False
        agent.idle_mode_enabled = True
        agent.created_by = "test"
        agent.constitution_version = 1
        agent.preferred_config_id = None
        agent.ethos_id = None
        return agent

    @pytest.fixture
    def mock_head_agent(self):
        agent = MagicMock(spec=Agent)
        agent.agentium_id = "00001"
        agent.name = "Head of Council"
        agent.status = AgentStatus.WORKING
        agent.is_active = True
        agent.last_heartbeat_at = None
        agent.current_task_id = None
        agent.agent_type = AgentType.HEAD_OF_COUNCIL
        agent.parent_id = None
        agent.incarnation_number = 1
        agent.is_persistent = True
        agent.idle_mode_enabled = True
        agent.created_by = "system"
        agent.constitution_version = 1
        agent.preferred_config_id = None
        agent.ethos_id = None
        return agent

    @pytest.fixture
    def service(self):
        return SelfHealingService()

    def test_detect_crashed_agents_creates_audit_log(self, service, mock_db, mock_agent):
        """agent_crashed audit entry created on agent crash detection."""
        # Setup: mock the query chain - filter() returns self for chaining
        mock_query = MagicMock()
        mock_query.filter.return_value = mock_query  # returns self for chaining
        mock_query.all.return_value = [mock_agent]
        mock_db.query.return_value = mock_query

        with patch.object(service, "recover_crashed_agent", return_value={"recovered": True, "successor_id": "A000002"}):
            with patch.object(service, "_broadcast_event"):
                result = service.detect_crashed_agents(mock_db)

        # Verify AuditLog.log was called via db.add
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1
        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "agent_crashed"
        assert audit_entry.category == AuditCategory.SYSTEM
        assert audit_entry.actor_type == "system"
        assert audit_entry.actor_id == "SELF_HEALING"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "A000001"
        assert audit_entry.level == AuditLevel.WARNING
        assert "crashed" in audit_entry.description.lower()

    def test_recover_crashed_agent_head_in_place_creates_audit_log(self, service, mock_db, mock_head_agent):
        """head_crash_recovered_in_place audit entry created for Head agent recovery."""
        mock_head_agent.current_task_id = None

        result = service.recover_crashed_agent(mock_head_agent, mock_db)

        # Verify recovery succeeded
        assert result["recovered"] is True
        assert result["successor_id"] == "00001"

        # Verify AuditLog entry for head recovery in place
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1
        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "head_crash_recovered_in_place"
        assert audit_entry.category == AuditCategory.SYSTEM
        assert audit_entry.actor_type == "system"
        assert audit_entry.actor_id == "SELF_HEALING"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "00001"
        assert audit_entry.level == AuditLevel.WARNING
        assert "revived in place" in audit_entry.description.lower()

    def test_enter_degraded_mode_creates_audit_log(self, service, mock_db):
        """system_mode_degraded audit entry created when entering degraded mode."""
        # Mock the task query to return no non-critical tasks
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = []
        mock_db.query.return_value = mock_query

        with patch.object(service, "_broadcast_event"):
            result = service.enter_degraded_mode(mock_db)

        assert result["mode"] == "degraded"
        assert result["paused_tasks"] == 0

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1
        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "system_mode_degraded"
        assert audit_entry.category == AuditCategory.SYSTEM
        assert audit_entry.actor_type == "system"
        assert audit_entry.actor_id == "SELF_HEALING"
        assert audit_entry.level == AuditLevel.WARNING
        assert "degraded" in audit_entry.description.lower()

    def test_exit_degraded_mode_creates_audit_log(self, service, mock_db):
        """system_mode_normal audit entry created when exiting degraded mode."""
        # Mock the task query to return no paused tasks
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = []
        mock_db.query.return_value = mock_query

        with patch.object(service, "_broadcast_event"):
            result = service.exit_degraded_mode(mock_db)

        assert result["mode"] == "normal"
        assert result["resumed_tasks"] == 0

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1
        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "system_mode_normal"
        assert audit_entry.category == AuditCategory.SYSTEM
        assert audit_entry.actor_type == "system"
        assert audit_entry.actor_id == "SELF_HEALING"
        assert audit_entry.level == AuditLevel.INFO
        assert "recovered" in audit_entry.description.lower()

    def test_trigger_circuit_breaker_escalation_creates_audit_log(self, service, mock_db):
        """circuit_breaker_escalation audit entry created when circuit breaker opens."""
        # Mock council query
        mock_council = MagicMock()
        mock_council.agentium_id = "C000001"
        mock_query = MagicMock()
        mock_query.filter.return_value.limit.return_value.all.return_value = [mock_council]
        mock_db.query.return_value = mock_query

        with patch.object(service, "_broadcast_event"):
            cb_state = {"failures": 5, "last_failure": "timeout"}
            deliberation_id = service.trigger_circuit_breaker_escalation("A000001", cb_state, mock_db)

        assert deliberation_id is not None

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1
        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "circuit_breaker_escalation"
        assert audit_entry.category == AuditCategory.GOVERNANCE
        assert audit_entry.actor_type == "system"
        assert audit_entry.actor_id == "SELF_HEALING"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "A000001"
        assert audit_entry.level == AuditLevel.WARNING
        assert "circuit breaker" in audit_entry.description.lower()

    def test_run_self_diagnostics_creates_audit_log(self, service, mock_db):
        """self_diagnostic audit entry created on daily health check."""
        # Mock all health checks to pass
        with patch("backend.services.self_healing_service.func") as mock_func:
            mock_func.now.return_value = None
            with patch("redis.from_url") as mock_from_url:
                mock_redis_client = MagicMock()
                mock_redis_client.ping.return_value = True
                mock_from_url.return_value = mock_redis_client
                with patch("backend.core.vector_store.VectorStore") as mock_vs:
                    # list_collections returns a list (not MagicMock)
                    mock_vs.return_value.client.list_collections.return_value = []
                    # Set up the query chain for stale task count
                    mock_query = MagicMock()
                    mock_query.filter.return_value = mock_query
                    mock_query.scalar.return_value = 0
                    mock_db.query.return_value = mock_query

                    result = service.run_self_diagnostics(mock_db)

        assert result["db_healthy"] is True
        assert result["redis_healthy"] is True
        assert result["chromadb_healthy"] is True
        # Ensure results are JSON serializable (no MagicMock objects)
        assert all(not isinstance(v, MagicMock) for v in result.values() if not isinstance(v, str))

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1
        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "self_diagnostic"
        assert audit_entry.category == AuditCategory.SYSTEM
        assert audit_entry.actor_type == "system"
        assert audit_entry.actor_id == "SELF_HEALING"
        assert audit_entry.level == AuditLevel.INFO
        assert "healthy" in audit_entry.description.lower()

    def test_run_self_diagnostics_proposes_amendment_on_repeated_failures(self, service, mock_db):
        """amendment_proposed audit entry created when diagnostic failures exceed threshold."""
        # Mock health checks to fail
        # Use a single patch for func to avoid shadowing
        with patch("backend.services.self_healing_service.func") as mock_func:
            mock_func.now.side_effect = Exception("DB down")
            # Set up count mock for stale tasks
            mock_count = MagicMock()
            mock_count.return_value.scalar.return_value = 10
            mock_func.count = mock_count

            with patch("redis.from_url") as mock_redis_from_url:
                mock_redis_from_url.side_effect = Exception("Redis down")
                with patch("backend.core.vector_store.VectorStore") as mock_vs:
                    mock_vs.side_effect = Exception("ChromaDB down")

                    # Mock the recent failures count to exceed threshold
                    mock_query = MagicMock()
                    mock_query.filter.return_value.scalar.return_value = 3  # >= SELF_DIAG_VIOLATION_THRESHOLD
                    mock_db.query.return_value = mock_query

                    result = service.run_self_diagnostics(mock_db)

        assert result["db_healthy"] is False
        assert "amendment_proposed" in result

        # Should have TWO audit entries: one for self_diagnostic (WARNING), one for amendment_proposed
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 2

        # Check self_diagnostic entry
        diag_entry = audit_calls[0][0][0]
        assert diag_entry.action == "self_diagnostic"
        assert diag_entry.level == AuditLevel.WARNING

        # Check amendment_proposed entry
        amend_entry = audit_calls[1][0][0]
        assert amend_entry.action == "amendment_proposed"
        assert amend_entry.category == AuditCategory.GOVERNANCE
        assert amend_entry.level == AuditLevel.WARNING
        assert "amendment" in amend_entry.description.lower()