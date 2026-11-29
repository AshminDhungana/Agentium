"""
Integration tests for Governance Tool audit logging.
Verifies that AuditLog entries are created for governance tool actions.
"""
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime
from sqlalchemy.orm import Session

from backend.models.entities.agents import Agent, AgentType, AgentStatus
from backend.models.entities.task import Task, TaskStatus, TaskPriority
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.tools.governance_tool import (
    spawn_agent, liquidate_agent, create_task, complete_task
)


class TestGovernanceToolAudit:
    """Verify Governance Tool functions create central AuditLog entries."""

    @pytest.fixture
    def mock_db(self):
        return MagicMock(spec=Session)

    @pytest.fixture
    def mock_head_agent(self):
        agent = MagicMock(spec=Agent)
        agent.agentium_id = "00001"
        agent.name = "Head of Council"
        agent.status = AgentStatus.WORKING
        agent.is_active = True
        agent.agent_type = AgentType.HEAD_OF_COUNCIL
        agent.effective_role = "head_of_council"
        return agent

    @pytest.fixture
    def mock_council_agent(self):
        agent = MagicMock(spec=Agent)
        agent.agentium_id = "10001"
        agent.name = "Council Member"
        agent.status = AgentStatus.WORKING
        agent.is_active = True
        agent.agent_type = AgentType.COUNCIL_MEMBER
        agent.effective_role = "council_member"
        return agent

    @pytest.fixture
    def mock_task(self):
        task = MagicMock(spec=Task)
        task.id = "task-123"
        task.agentium_id = "TASK-001"
        task.title = "Test Task"
        task.description = "Test description"
        task.status = TaskStatus.APPROVED
        task.priority = TaskPriority.NORMAL
        return task

    def test_spawn_agent_creates_audit_log(self, mock_db, mock_head_agent):
        """spawn_agent creates AuditLog entry for spawn_agent."""
        mock_new_agent = MagicMock(spec=Agent)
        mock_new_agent.agentium_id = "30001"
        mock_new_agent.agent_type = AgentType.TASK_AGENT
        mock_new_agent.name = "Test Task Agent"

        with patch("backend.tools.governance_tool.CapabilityRegistry.can_agent", return_value=True):
            with patch("backend.tools.governance_tool.reincarnation_service.spawn_task_agent", return_value=mock_new_agent) as mock_spawn:
                mock_db.query.return_value.filter.return_value.first.return_value = mock_head_agent
                mock_db.add = MagicMock()
                mock_db.commit = MagicMock()
                mock_db.refresh = MagicMock()

                result = spawn_agent(
                    agent_type="task",
                    name="Test Task Agent",
                    description="Test agent",
                    db=mock_db,
                    agent_id="00001"
                )

        assert result["success"] is True
        assert result["data"]["agentium_id"] == "30001"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "spawn_agent"
        assert audit_entry.category == AuditCategory.AGENT_LIFECYCLE
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "30001"
        assert audit_entry.success == 'Y'

    def test_liquidate_agent_creates_audit_log(self, mock_db, mock_head_agent):
        """liquidate_agent creates AuditLog entry for liquidate_agent."""
        mock_target_agent = MagicMock(spec=Agent)
        mock_target_agent.agentium_id = "30001"
        mock_target_agent.name = "Test Agent"

        with patch("backend.tools.governance_tool.CapabilityRegistry.can_agent", return_value=True):
            # Mock query to return caller (head) and target agent
            call_count = 0
            def query_side_effect(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                mock_filter = MagicMock()
                if call_count == 1:
                    mock_filter.first.return_value = mock_head_agent  # caller
                else:
                    mock_filter.first.return_value = mock_target_agent  # target
                mock_query = MagicMock()
                mock_query.filter.return_value = mock_filter
                return mock_query
            mock_db.query.side_effect = query_side_effect
            mock_db.add = MagicMock()
            mock_db.commit = MagicMock()
            mock_db.delete = MagicMock()

            result = liquidate_agent(
                target_agentium_id="30001",
                reason="Test liquidation",
                db=mock_db,
                agent_id="00001"
            )

        assert result["success"] is True

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "liquidate_agent"
        assert audit_entry.category == AuditCategory.AGENT_LIFECYCLE
        assert audit_entry.level == AuditLevel.WARNING
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "30001"
        assert audit_entry.success == 'Y'
        import json
        meta = json.loads(audit_entry.metadata_json)
        assert meta["reason"] == "Test liquidation"

    def test_create_task_creates_audit_log(self, mock_db, mock_council_agent, mock_task):
        """create_task creates AuditLog entry for create_task."""
        with patch("backend.tools.governance_tool.CapabilityRegistry.can_agent", return_value=True):
            with patch("backend.tools.governance_tool.Task", return_value=mock_task):
                with patch("backend.tools.governance_tool._caller", return_value=mock_council_agent):
                    with patch("backend.services.tasks.task_executor.execute_task_async.delay"):
                        # Mock no council members (auto-approve)
                        mock_db.query.return_value.filter.return_value.all.return_value = []
                        mock_db.query.return_value.filter_by.return_value.first.return_value = None
                        mock_db.add = MagicMock()
                        mock_db.commit = MagicMock()
                        mock_db.refresh = MagicMock()

                        result = create_task(
                            title="Test Task",
                            description="Test description",
                            db=mock_db,
                            agent_id="10001"
                        )

        assert result["success"] is True
        assert result["data"]["task_id"] == "TASK-001"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "create_task"
        assert audit_entry.category == AuditCategory.TASK
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "10001"
        assert audit_entry.target_type == "task"
        assert audit_entry.target_id == "task-123"
        assert audit_entry.success == 'Y'

    def test_complete_task_creates_audit_log(self, mock_db, mock_head_agent, mock_task):
        """complete_task creates AuditLog entry for complete_task."""
        with patch("backend.tools.governance_tool.CapabilityRegistry.can_agent", return_value=True):
            # Mock query to return task
            mock_db.query.return_value.filter.return_value.first.return_value = mock_task
            mock_db.add = MagicMock()
            mock_db.commit = MagicMock()

            result = complete_task(
                task_id="task-123",
                result_summary="Task completed successfully",
                db=mock_db,
                agent_id="00001"
            )

        assert result["success"] is True

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "complete_task"
        assert audit_entry.category == AuditCategory.TASK
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.target_type == "task"
        assert audit_entry.target_id == "task-123"
        assert audit_entry.success == 'Y'
        import json
        meta = json.loads(audit_entry.metadata_json)
        assert "completed" in meta.get("result_summary", "").lower()