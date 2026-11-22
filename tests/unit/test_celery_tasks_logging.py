# tests/unit/test_celery_tasks_logging.py
"""
Compliance tests for Celery worker tasks and idle tasks logging standardization (TODO 22.1.2).
Verifies that all audited tasks emit structured JSON logs with correlation fields:
  - request_id
  - task_id
  - step
  - duration_ms
  - status
"""
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from backend.services.structured_logging import (
    StructuredFormatter,
    get_structured_logger,
    clear_context,
)
from backend.services.tasks.workflow_tasks import (
    fire_reminder,
    execute_deferred_subtask,
)
from backend.services.idle_tasks.preference_optimizer import (
    PreferenceOptimizerIdleTask,
)
from backend.services.idle_tasks.maintenance import (
    constitution_review,
    predictive_scaling,
)
from backend.services.idle_tasks.health_monitor import (
    agent_health_scan,
    system_resource_check,
    channel_deep_health,
    anomaly_correlation,
    auto_recovery_action,
    predictive_health_api,
)
from backend.services.tasks.reindex_knowledge import weekly_reindex_task
from backend.services.tasks.verification_tasks import verify_agents_task


class MemoryHandler(logging.Handler):
    """Custom handler that stores formatted JSON log records in memory."""
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(self.format(record))


def setup_test_logger(logger_name: str):
    logger = get_structured_logger(logger_name)
    handler = MemoryHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.DEBUG)
    logger.logger.propagate = False
    return logger, handler


# ─── Workflow Tasks Tests ───────────────────────────────────────────────────

def test_fire_reminder_logging_compliance():
    """fire_reminder emits structured logs with step, status, duration_ms, and correlation fields."""
    logger, handler = setup_test_logger("backend.services.tasks.workflow_tasks")
    clear_context()

    mock_db = MagicMock()
    mock_channel = MagicMock(id="chan-001")
    mock_db.query.return_value.filter.return_value.first.return_value = mock_channel

    with patch("backend.services.tasks.workflow_tasks._make_session", return_value=mock_db):
        fire_reminder("Test reminder", workflow_id="wf-123", _request_id="req-rem-1", _task_id="celery-rem-1")

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2, f"Expected at least 2 log entries, got {len(records)}"

    # Check top-level timed_step or completed log
    completed_logs = [r for r in records if r.get("status") == "completed"]
    assert len(completed_logs) >= 1, f"Missing completed log entry: {records}"
    entry = completed_logs[-1]

    assert entry["step"] == "fire_reminder"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry
    assert entry.get("request_id") == "req-rem-1"
    assert entry.get("task_id") == "celery-rem-1"


def test_execute_deferred_subtask_logging_compliance():
    """execute_deferred_subtask emits structured logs with required correlation fields."""
    logger, handler = setup_test_logger("backend.services.tasks.workflow_tasks")
    clear_context()

    mock_db = MagicMock()
    mock_subtask = MagicMock()
    mock_wf = MagicMock(context_data={})
    mock_db.query.return_value.filter_by.return_value.first.side_effect = [mock_subtask, mock_wf]

    with patch("backend.services.tasks.workflow_tasks._make_session", return_value=mock_db), \
         patch("backend.services.workflow_tools.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {"output": "ok"}
        execute_deferred_subtask("wf-456", "send_email", {"to": "user@example.com"}, _request_id="req-def-1")

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2, f"Expected at least 2 log entries, got {len(records)}"

    completed_logs = [r for r in records if r.get("status") == "completed"]
    assert len(completed_logs) >= 1, f"Missing completed log: {records}"
    entry = completed_logs[-1]

    assert entry["step"] == "execute_deferred_subtask"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry
    assert entry.get("request_id") == "req-def-1"


# ─── Idle Tasks: Preference Optimizer ───────────────────────────────────────

def test_preference_optimizer_logging_compliance():
    """PreferenceOptimizerIdleTask emits structured logs with step, status, duration_ms."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.preference_optimizer")
    clear_context()

    task = PreferenceOptimizerIdleTask()
    with patch("backend.services.idle_tasks.preference_optimizer.get_db_context") as mock_ctx, \
         patch("backend.services.idle_tasks.preference_optimizer.UserPreferenceService") as mock_srv_cls, \
         patch.object(task, "_auto_resolve_conflicts", return_value=0), \
         patch.object(task, "_archive_old_history", return_value=0), \
         patch("backend.services.idle_tasks.preference_optimizer.AuditLog") as mock_audit:
        mock_db = MagicMock()
        mock_ctx.return_value.__enter__.return_value = mock_db
        mock_ctx.return_value.__exit__.return_value = None

        mock_srv = mock_srv_cls.return_value
        mock_srv.optimize_preferences.return_value = {"optimized": True}
        mock_srv.get_optimization_recommendations.return_value = []
        mock_audit.log.return_value = MagicMock()

        task.execute()

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2, f"Expected at least 2 logs, got {len(records)}"

    completed_logs = [r for r in records if r.get("status") == "completed"]
    assert len(completed_logs) >= 1
    entry = completed_logs[-1]
    assert entry["step"] == "optimize_preferences"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


# ─── Idle Tasks: Maintenance ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_constitution_review_logging_compliance():
    """constitution_review emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.maintenance")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10002", id=10002)
    mock_constitution = MagicMock(version_number=1, articles=json.dumps({"1": "Ethical integrity"}))
    mock_db.query.return_value.order_by.return_value.first.return_value = mock_constitution

    with patch("backend.services.idle_tasks.maintenance._broadcast_event", new_callable=AsyncMock):
        await constitution_review(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "review_constitution"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


@pytest.mark.asyncio
async def test_predictive_scaling_logging_compliance():
    """predictive_scaling emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.maintenance")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10002", id=10002)
    mock_db.query.return_value.filter.return_value.all.return_value = []

    with patch("backend.services.idle_tasks.maintenance._broadcast_event", new_callable=AsyncMock):
        await predictive_scaling(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "predict_scaling"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


# ─── Idle Tasks: Health Monitor ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agent_health_scan_logging_compliance():
    """agent_health_scan emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.health_monitor")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10003", id=10003)
    mock_db.query.return_value.filter.return_value.all.return_value = []

    await agent_health_scan(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "scan_agent_health"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


@pytest.mark.asyncio
async def test_system_resource_check_logging_compliance():
    """system_resource_check emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.health_monitor")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10003", id=10003)

    with patch("backend.services.idle_tasks.health_monitor.psutil", None):
        await system_resource_check(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "check_system_resources"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


@pytest.mark.asyncio
async def test_channel_deep_health_logging_compliance():
    """channel_deep_health emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.health_monitor")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10003", id=10003)
    mock_db.query.return_value.filter.return_value.all.return_value = []

    await channel_deep_health(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "check_channel_health"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


@pytest.mark.asyncio
async def test_anomaly_correlation_logging_compliance():
    """anomaly_correlation emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.health_monitor")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10003", id=10003)

    with patch.dict("sys.modules", {"sklearn.ensemble": None}):
        await anomaly_correlation(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "correlate_anomalies"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


@pytest.mark.asyncio
async def test_auto_recovery_action_logging_compliance():
    """auto_recovery_action emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.health_monitor")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10003", id=10003)
    mock_db.query.return_value.filter.return_value.all.return_value = []
    mock_db.query.return_value.filter.return_value.count.return_value = 0

    await auto_recovery_action(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "execute_auto_recovery"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


@pytest.mark.asyncio
async def test_predictive_health_api_logging_compliance():
    """predictive_health_api emits structured logs."""
    logger, handler = setup_test_logger("backend.services.idle_tasks.health_monitor")
    clear_context()

    mock_db = MagicMock()
    mock_agent = MagicMock(agentium_id="10003", id=10003)

    with patch("backend.services.idle_tasks.health_monitor.token_optimizer") as mock_opt:
        mock_opt.can_use_api_for_idle_task.return_value = (False, "Budget exceeded")
        await predictive_health_api(mock_db, mock_agent)

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "predict_health_api"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


# ─── Other Celery Tasks in tasks/ ──────────────────────────────────────────

def test_reindex_knowledge_logging_compliance():
    """weekly_reindex_task emits structured logs."""
    logger, handler = setup_test_logger("backend.services.tasks.reindex_knowledge")
    clear_context()

    with patch("backend.services.tasks.reindex_knowledge.weekly_reindex", return_value=[]):
        weekly_reindex_task()

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "reindex_rag_collections"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry


def test_verify_agents_task_logging_compliance():
    """verify_agents_task emits structured logs."""
    logger, handler = setup_test_logger("backend.services.tasks.verification_tasks")
    clear_context()

    mock_db = MagicMock()

    with patch("backend.services.tasks.verification_tasks.get_db_context") as mock_ctx, \
         patch("backend.services.tasks.verification_tasks.InitializationService") as mock_init, \
         patch("backend.services.tasks.verification_tasks._run_async") as mock_run:
        mock_ctx.return_value.__enter__.return_value = mock_db
        mock_ctx.return_value.__exit__.return_value = None
        mock_run.return_value = {"status": "ok", "checked": 5, "recreated": 0}

        verify_agents_task()

    records = [json.loads(r) for r in handler.records]
    assert len(records) >= 2
    entry = [r for r in records if r.get("status") == "completed"][-1]
    assert entry["step"] == "verify_genesis_agents"
    assert entry["status"] == "completed"
    assert "duration_ms" in entry
