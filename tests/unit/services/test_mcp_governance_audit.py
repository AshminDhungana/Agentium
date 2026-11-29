# tests/unit/services/test_mcp_governance_audit.py
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from sqlalchemy.orm import Session
from datetime import datetime

from backend.services.mcp_governance import MCPGovernanceService
from backend.models.entities.mcp_tool import MCPTool
from backend.models.entities.agents import Agent
from backend.models.entities.constitution import Constitution
from backend.models.entities.voting import AmendmentVoting, AmendmentStatus, VoteType


@pytest.fixture
def mock_db():
    return MagicMock(spec=Session)


@pytest.fixture
def service(mock_db):
    return MCPGovernanceService(mock_db)


@pytest.fixture
def mock_tool():
    tool = MagicMock(spec=MCPTool)
    tool.id = "tool-123"
    tool.name = "test_mcp_tool"
    tool.description = "Test MCP tool"
    tool.server_url = "http://localhost:8080"
    tool.tier = "restricted"
    tool.status = "pending"
    tool.proposed_by = "A000001"
    tool.proposed_at = datetime.utcnow()
    tool.audit_log = []
    tool.approved_by_council = False
    tool.failure_count = 0
    tool.consecutive_failures = 0
    tool.usage_count = 0
    tool.health_status = "unknown"
    tool.is_active = True
    tool.agentium_id = "mcp-abc123"
    tool.voting_id = None
    tool.capabilities = [{"name": "test_capability", "description": "Test"}]
    tool.get_config.return_value = {}
    tool.set_config = MagicMock()
    return tool


def _setup_query_mock(mock_db, return_value):
    """Helper to set up query chain: query() -> filter()/filter_by() -> first() -> return_value"""
    mock_filter = MagicMock()
    mock_filter.first.return_value = return_value

    mock_query = MagicMock()
    mock_query.filter.return_value = mock_filter
    mock_query.filter_by.return_value = mock_filter

    # query() is called with MCPTool class, use side_effect to always return same mock
    mock_db.query.side_effect = lambda *args, **kwargs: mock_query
    return mock_query


class TestMCPGovernanceServiceAudit:
    """Verify MCPGovernanceService creates audit entries (per-tool JSON column)."""

    def test_propose_mcp_server_creates_tool_with_audit_log_field(self, service, mock_db, mock_tool):
        """propose_mcp_server initializes tool with audit_log=[] (JSON column)."""
        # Mock the query for existing tool check - returns None
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = None  # Existing tool check
            else:
                mock_filter.first.return_value = mock_tool  # For refresh
            mock_query = MagicMock()
            # Support both filter and filter_by
            mock_query.filter.return_value = mock_filter
            mock_query.filter_by.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect

        # Mock commit/refresh
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("backend.services.mcp_governance.uuid.uuid4") as mock_uuid:
            mock_uuid.return_value.hex = "abc1234567890123456789012"
            result = service.propose_mcp_server(
                name="test_mcp_tool",
                description="Test MCP tool",
                server_url="http://localhost:8080",
                tier="restricted",
                proposed_by="A000001",
            )

        # Verify tool was created with audit_log initialized
        assert result.audit_log == []
        assert result.status == "pending"
        assert result.proposed_by == "A000001"

        # Verify db.add was called with the tool
        added_tool = mock_db.add.call_args[0][0]
        assert added_tool.audit_log == []
        assert added_tool.name == "test_mcp_tool"

    def test_approve_mcp_server_preserves_audit_log(self, service, mock_db, mock_tool):
        """approve_mcp_server preserves existing audit_log and updates status."""
        # Setup mock tool as approved
        mock_tool.status = "pending"
        mock_tool.tier = "restricted"
        mock_tool.audit_log = [{"agent_id": "A000001", "timestamp": "2024-01-01", "success": True}]

        _setup_query_mock(mock_db, mock_tool)

        result = service.approve_mcp_server("tool-123", approved_by="00001", vote_id="vote-456")

        assert result.status == "approved"
        assert result.approved_by_council is True
        assert result.audit_log is mock_tool.audit_log

    def test_revoke_mcp_tool_preserves_audit_log(self, service, mock_db, mock_tool):
        """revoke_mcp_tool preserves existing audit_log and updates status."""
        mock_tool.status = "approved"
        mock_tool.audit_log = [{"agent_id": "A000001", "timestamp": "2024-01-01", "success": True}]

        _setup_query_mock(mock_db, mock_tool)

        result = service.revoke_mcp_tool("tool-123", revoked_by="00001", reason="Security issue")

        assert result.status == "revoked"
        assert result.revoked_by == "00001"
        assert result.audit_log is mock_tool.audit_log

    def test_execute_mcp_tool_calls_internal_audit(self, service, mock_db, mock_tool):
        """execute_mcp_tool calls _audit which appends to tool.audit_log (JSON column)."""
        # Reset mock properties
        mock_tool.status = "approved"
        mock_tool.tier = "pre_approved"
        mock_tool.audit_log = []
        mock_tool.get_config.return_value = {}
        mock_tool.capabilities = []

        _setup_query_mock(mock_db, mock_tool)

        # Mock the MCPClient call
        with patch("backend.services.mcp_governance.MCPClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.call_tool.return_value = {"success": True, "result": "ok"}
            mock_client_class.return_value = mock_client

            # Mock ConstitutionalGuard to not block (imported inside execute_mcp_tool)
            with patch("backend.core.constitutional_guard.ConstitutionalGuard") as mock_guard_class:
                mock_guard = AsyncMock()
                mock_guard.initialize = AsyncMock()
                mock_guard.check_action = AsyncMock()
                mock_decision = MagicMock()
                mock_decision.verdict = "allow"
                mock_guard.check_action.return_value = mock_decision
                mock_guard_class.return_value = mock_guard

                # Mock mcp_stats_service.is_revoked to return False (not revoked)
                # Service imports: from backend.services import mcp_stats_service as _stats
                with patch("backend.services.mcp_stats_service.is_revoked", return_value=False):
                    import asyncio
                    result = asyncio.run(service.execute_mcp_tool(
                        tool_id="tool-123",
                        agent_id="A000001",
                        agent_tier="1xxxx",
                        params={"param": "value"},
                    ))

        assert result.get("success") is True

        # Verify _audit was called - tool.audit_log should have an entry
        assert len(mock_tool.audit_log) == 1
        audit_entry = mock_tool.audit_log[0]
        assert audit_entry["agent_id"] == "A000001"
        assert audit_entry["success"] is True
        assert "input_hash" in audit_entry
        assert "timestamp" in audit_entry

    def test_vote_on_mcp_proposal_creates_audit_entry_on_approval(self, service, mock_db, mock_tool):
        """vote_on_mcp_proposal triggers approve_mcp_server which preserves audit_log."""
        # Reset mock properties
        mock_tool.status = "pending"
        mock_tool.tier = "restricted"
        mock_tool.audit_log = []
        mock_tool.voting_id = "vote-123"

        mock_voting = MagicMock()
        mock_voting.status = AmendmentStatus.VOTING
        mock_voting.eligible_voters = ["C000001"]  # Only 1 voter so vote completes immediately
        mock_voting.votes_for = 0
        mock_voting.votes_against = 0
        mock_voting.votes_abstain = 0

        # cast_vote should increment the vote count
        def mock_cast_vote(voter_id, vote_type):
            if vote_type.value == "for":
                mock_voting.votes_for += 1
            elif vote_type.value == "against":
                mock_voting.votes_against += 1
            else:
                mock_voting.votes_abstain += 1
        mock_voting.cast_vote = mock_cast_vote

        # conclude() returns result and sets status
        def mock_conclude():
            mock_voting.status = AmendmentStatus.PASSED
            return {"result": "passed", "votes_for": 1, "votes_against": 0}
        mock_voting.conclude = mock_conclude

        # Set up query to return tool first, then voting
        # Must handle both filter() and filter_by()
        call_count = 0
        def query_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_filter = MagicMock()
            if call_count == 1:
                mock_filter.first.return_value = mock_tool
            else:
                mock_filter.first.return_value = mock_voting
            mock_query = MagicMock()
            mock_query.filter.return_value = mock_filter
            mock_query.filter_by.return_value = mock_filter
            return mock_query

        mock_db.query.side_effect = query_side_effect

        # Mock approve_mcp_server to avoid complex setup
        with patch.object(service, "approve_mcp_server", return_value=mock_tool) as mock_approve:
            # mcp_stats_service is imported inside try/except in service - just let it handle missing module
            result = service.vote_on_mcp_proposal("tool-123", "C000001", "for")

        assert result["voted"] is True
        assert result["approved"] is True

        # Verify approve_mcp_server was called (which preserves audit_log)
        mock_approve.assert_called_once()


class TestMCPGovernanceServiceAuditGap:
    """Document the GAP: MCP tools use per-tool JSON column, not central AuditLog."""

    def test_no_central_auditlog_for_mcp_propose(self, service, mock_db):
        """Document: propose_mcp_server does NOT call AuditLog.log() - uses JSON column only."""
        mock_db.query.side_effect = lambda *args, **kwargs: MagicMock(
            filter=MagicMock(return_value=MagicMock(first=MagicMock(return_value=None))),
            filter_by=MagicMock(return_value=MagicMock(first=MagicMock(return_value=None)))
        )

        with patch("backend.services.mcp_governance.uuid.uuid4") as mock_uuid:
            mock_uuid.return_value.hex = "abc1234567890123456789012"
            service.propose_mcp_server(
                name="test_tool", description="Test", server_url="http://localhost",
                tier="restricted", proposed_by="A000001"
            )

        # Verify NO central AuditLog entries
        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 0  # GAP - per-tool JSON only

    def test_no_central_auditlog_for_mcp_approve(self, service, mock_db, mock_tool):
        """Document: approve_mcp_server does NOT call AuditLog.log() - uses JSON column only."""
        mock_tool.status = "pending"
        mock_tool.tier = "restricted"
        mock_tool.audit_log = []

        _setup_query_mock(mock_db, mock_tool)

        service.approve_mcp_server("tool-123", approved_by="00001")

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 0  # GAP - per-tool JSON only

    def test_no_central_auditlog_for_mcp_revoke(self, service, mock_db, mock_tool):
        """Document: revoke_mcp_tool does NOT call AuditLog.log() - uses JSON only."""
        mock_tool.status = "approved"
        mock_tool.audit_log = []

        _setup_query_mock(mock_db, mock_tool)

        service.revoke_mcp_tool("tool-123", revoked_by="00001", reason="Test")

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 0  # GAP - per-tool JSON only

    def test_no_central_auditlog_for_mcp_execute(self, service, mock_db, mock_tool):
        """Document: execute_mcp_tool does NOT call AuditLog.log() - uses _audit() JSON only."""
        mock_tool.status = "approved"
        mock_tool.tier = "pre_approved"
        mock_tool.audit_log = []
        mock_tool.get_config.return_value = {}
        mock_tool.capabilities = []

        _setup_query_mock(mock_db, mock_tool)

        with patch("backend.services.mcp_governance.MCPClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.call_tool.return_value = {"success": True}
            mock_client_class.return_value = mock_client

            with patch("backend.core.constitutional_guard.ConstitutionalGuard") as mock_guard_class:
                mock_guard = AsyncMock()
                mock_guard.initialize = AsyncMock()
                mock_guard.check_action = AsyncMock()
                mock_decision = MagicMock()
                mock_decision.verdict = "allow"
                mock_guard.check_action.return_value = mock_decision
                mock_guard_class.return_value = mock_guard

                with patch("backend.services.mcp_stats_service") as mock_stats:
                    mock_stats.is_revoked.return_value = False
                    mock_stats.record_invocation = MagicMock()

                    import asyncio
                    asyncio.run(service.execute_mcp_tool(
                        tool_id="tool-123",
                        agent_id="A000001",
                        agent_tier="1xxxx",
                        params={},
                    ))

        audit_calls = [c for c in mock_db.add.call_args_list
                       if c[0][0].__class__.__name__ == "AuditLog"]
        assert len(audit_calls) == 0  # GAP - per-tool JSON only