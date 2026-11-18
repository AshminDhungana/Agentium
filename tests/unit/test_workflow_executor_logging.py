# tests/unit/test_workflow_executor_logging.py
import json
import logging
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.workflow_executor import WorkflowExecutor
from backend.services.structured_logging import StructuredFormatter, get_structured_logger
from backend.services.workflow_planner import WorkflowPlan, SubTaskSpec


# Target the 6 non-compliant log messages by their message content patterns
TARGET_LOG_PATTERNS = [
    ("persist_plan", "Persisted plan for workflow"),
    ("execute_subtask", "failed:"),
    ("execute_subtask_retry", "succeeded on retry"),
    ("execute_subtask_retry", "attempt.*failed.*retrying"),
    ("enqueue_deferred", "Deferred.*enqueued"),
    ("finalize_workflow", "Workflow finalized"),
]


class MemoryHandler(logging.Handler):
    """Custom handler that stores log records in memory."""
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(self.format(record))


def test_workflow_executor_logs_have_required_fields():
    """All workflow_executor non-compliant log calls must include step and status."""
    # Setup structured logging capture with memory handler
    logger = get_structured_logger("backend.services.workflow_executor")
    memory_handler = MemoryHandler()
    memory_handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [memory_handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    # Create mock plan with deferred task to trigger enqueue_deferred
    plan = WorkflowPlan(
        workflow_id="wf_test_123",
        original_message="Test workflow",
        subtasks=[
            SubTaskSpec(
                step_index=0,
                intent="test_intent",
                params={},
                depends_on=[],
                max_retries=1,
                schedule_offset_days=0,
            ),
            SubTaskSpec(
                step_index=1,
                intent="deferred_intent",
                params={},
                depends_on=["test_intent"],
                max_retries=0,
                schedule_offset_days=1,  # This triggers enqueue_deferred
            ),
        ],
    )

    # Mock dependencies - make execute fail once, then succeed on retry
    call_count = {"count": 0}

    async def mock_execute_side_effect(*args, **kwargs):
        call_count["count"] += 1
        if call_count["count"] == 1:
            raise Exception("Simulated failure for retry test")
        return {"result": "ok"}

    with patch("backend.services.workflow_tools.execute", new_callable=AsyncMock) as mock_execute, \
         patch("backend.services.tasks.workflow_tasks.execute_deferred_subtask.apply_async") as mock_apply_async, \
         patch("backend.services.workflow_executor.get_db_context") as mock_db_context:

        mock_execute.side_effect = mock_execute_side_effect
        mock_apply_async.return_value = MagicMock(id="celery_task_123")

        mock_db = MagicMock()
        mock_db.query.return_value.filter_by.return_value.first.return_value = MagicMock(id="exec_123")
        mock_db_context.return_value.__enter__.return_value = mock_db
        mock_db_context.return_value.__exit__.return_value = None

        # Execute
        executor = WorkflowExecutor()
        import asyncio
        asyncio.run(executor.execute(plan, created_by="test_user"))

    # Get captured log lines
    log_lines = memory_handler.records

    # Find and verify the 6 target log entries
    found_patterns = set()
    for line in log_lines:
        log_entry = json.loads(line)
        message = log_entry.get("message", "")

        # Check if this line matches one of our target patterns
        import re
        for step_name, pattern in TARGET_LOG_PATTERNS:
            if re.search(pattern, message):
                # This is one of the non-compliant log calls we're fixing
                assert "step" in log_entry, f"Missing 'step' in target log: {line}"
                assert "status" in log_entry, f"Missing 'status' in target log: {line}"
                assert log_entry["step"] == step_name, f"Wrong step '{log_entry['step']}' for pattern '{pattern}', expected '{step_name}'"
                assert log_entry["status"] in ["started", "completed", "failed", "retrying", "scheduled"], f"Invalid status: {log_entry['status']}"
                found_patterns.add((step_name, pattern))
                break

    # Verify all target patterns that CAN be triggered in this run were found
    # Note: "execute_subtask failed" and "execute_subtask_retry success" are mutually exclusive
    required_always = {"persist_plan", "enqueue_deferred", "finalize_workflow"}
    required_retry = {"execute_subtask_retry"}  # either "succeeded on retry" OR "attempt.*failed.*retrying"

    assert required_always.issubset({p[0] for p in found_patterns}), f"Missing always-required patterns: {required_always - {p[0] for p in found_patterns}}"
    assert len({p[0] for p in found_patterns if p[0] in required_retry}) >= 1, f"Missing retry pattern: {found_patterns}"

    # Total should be at least 4 (3 always + 1 retry path)
    assert len(found_patterns) >= 4, f"Only found {len(found_patterns)}/6 target log patterns (expected >= 4). Found: {found_patterns}"