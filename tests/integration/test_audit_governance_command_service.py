"""
Integration tests for GovernanceCommandService audit logging.
Verifies that AuditLog entries are created for governance command actions.
"""
import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime
from sqlalchemy.orm import Session

from backend.models.entities.agents import Agent, AgentType, AgentStatus
from backend.models.entities.task import Task, TaskStatus, TaskPriority
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from backend.services.governance_command_service import GovernanceCommandService, GovernanceCommand


class TestGovernanceCommandServiceAudit:
    """Verify GovernanceCommandService creates central AuditLog entries."""

    @pytest.fixture
    def mock_db(self):
        return MagicMock(spec=Session)

    @pytest.fixture
    def mock_agent(self):
        agent = MagicMock(spec=Agent)
        agent.agentium_id = "00001"
        agent.name = "Head of Council"
        agent.status = AgentStatus.WORKING
        agent.is_active = True
        agent.agent_type = AgentType.HEAD_OF_COUNCIL
        return agent

    @pytest.fixture
    def mock_task(self):
        task = MagicMock(spec=Task)
        task.id = "task-123"
        task.agentium_id = "TASK-001"
        task.title = "Test Task"
        task.description = "Test description"
        task.status = TaskStatus.PENDING
        task.priority = TaskPriority.NORMAL
        return task

    def test_execute_creates_audit_log(self, mock_db, mock_agent):
        """execute creates AuditLog entry for execute_directive."""
        # Create a GovernanceCommand object
        command = GovernanceCommand(
            kind="create_task",
            description="Create a test task"
        )

        with patch.object(GovernanceCommandService, "_create_task", return_value={"success": True, "task_id": "task-123", "content": "Task created"}) as mock_create:
            mock_db.add = MagicMock()
            mock_db.commit = MagicMock()

            result = GovernanceCommandService.execute(command, mock_agent, mock_db)

        assert result["success"] is True

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "execute_directive"
        assert audit_entry.category == AuditCategory.GOVERNANCE
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.success == 'Y'

    def test_spawn_lead_agent_creates_audit_log(self, mock_db, mock_agent):
        """_spawn_lead_agent creates AuditLog entry for spawn_lead_agent."""
        mock_new_agent = MagicMock(spec=Agent)
        mock_new_agent.agentium_id = "10001"
        mock_new_agent.name = "Lead Agent"

        command = GovernanceCommand(
            kind="spawn_lead_agent",
            name="Lead Agent",
            description="Lead agent provisioned via directive."
        )

        with patch("backend.services.governance_command_service.Agent", return_value=mock_new_agent):
            with patch.object(GovernanceCommandService, "_broadcast_event"):
                mock_db.add = MagicMock()
                mock_db.commit = MagicMock()
                mock_db.refresh = MagicMock()

                result = GovernanceCommandService._spawn_lead_agent(command, mock_agent, mock_db)

        assert result["action"] == "spawn_lead_agent"
        assert result["agentium_id"] == "10001"

        # Verify AuditLog entry created
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "spawn_lead_agent"
        assert audit_entry.category == AuditCategory.AGENT_LIFECYCLE
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "10001"
        assert audit_entry.success == 'Y'

    def test_spawn_task_agent_creates_audit_log(self, mock_db, mock_agent):
        """_spawn_task_agent creates AuditLog entry for spawn_task_agent."""
        mock_new_agent = MagicMock(spec=Agent)
        mock_new_agent.agentium_id = "30001"
        mock_new_agent.name = "Task Agent"

        command = GovernanceCommand(
            kind="spawn_task_agent",
            name="Task Agent",
            description="Task agent provisioned via directive."
        )

        with patch("backend.services.governance_command_service.Agent", return_value=mock_new_agent):
            with patch.object(GovernanceCommandService, "_broadcast_event"):
                # Need to mock _resolve_task_parent to return the mock_agent
                with patch.object(GovernanceCommandService, "_resolve_task_parent", return_value=mock_agent):
                    mock_db.add = MagicMock()
                    mock_db.commit = MagicMock()
                    mock_db.refresh = MagicMock()

                    result = GovernanceCommandService._spawn_task_agent(command, mock_agent, mock_db)

        assert result["action"] == "spawn_task_agent"
        assert result["agentium_id"] == "30001"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "spawn_task_agent"
        assert audit_entry.category == AuditCategory.AGENT_LIFECYCLE
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.target_type == "agent"
        assert audit_entry.target_id == "30001"
        assert audit_entry.success == 'Y'

    def test_create_task_creates_audit_log(self, mock_db, mock_agent, mock_task):
        """_create_task creates AuditLog entry for create_task."""
        command = GovernanceCommand(
            kind="create_task",
            description="Test Task: Test description"
        )

        with patch("backend.services.governance_command_service.Task", return_value=mock_task):
            mock_db.add = MagicMock()
            mock_db.commit = MagicMock()
            mock_db.refresh = MagicMock()

            result = GovernanceCommandService._create_task(command, mock_agent, mock_db)

        assert result["action"] == "create_task"
        assert result["task_id"] == "TASK-001"

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 1

        audit_entry = audit_calls[0][0][0]
        assert audit_entry.action == "create_task"
        assert audit_entry.category == AuditCategory.TASK
        assert audit_entry.level == AuditLevel.INFO
        assert audit_entry.actor_type == "agent"
        assert audit_entry.actor_id == "00001"
        assert audit_entry.target_type == "task"
        assert audit_entry.target_id == "task-123"
        assert audit_entry.success == 'Y'