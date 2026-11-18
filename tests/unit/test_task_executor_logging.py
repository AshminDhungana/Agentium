# tests/unit/test_task_executor_logging.py
import json
import logging
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from backend.services.tasks.task_executor import (
    daily_constitution_review,
    process_idle_tasks,
    check_escalation_timeouts,
    update_citation_boosts,
    cleanup_citation_edges,
    detect_suspicious_patterns,
    chat_prune_task,
    generate_auto_tools,
)
from backend.services.structured_logging import StructuredFormatter, get_structured_logger
from backend.models.entities.task import Task, TaskStatus


# Target all non-compliant log messages by their message content patterns
TARGET_LOG_PATTERNS = [
    ("daily_constitution_review", "Daily constitution review started"),
    ("process_idle_tasks", "Idle task processing started"),
    ("check_escalation_timeouts", "Task auto-escalated"),
    ("check_escalation_timeouts", "Failed to escalate task"),
    ("check_escalation_timeouts", "check_escalation_timeouts failed"),
    ("update_citation_boosts", "Citation boost update completed"),
    ("update_citation_boosts", "boost update skipped"),
    ("update_citation_boosts", "update_citation_boosts failed"),
    ("cleanup_citation_edges", "Citation edge cleanup completed"),
    ("cleanup_citation_edges", "cleanup_citation_edges failed"),
    ("detect_suspicious_patterns", "auto-blocked IPs"),
    ("detect_suspicious_patterns", "no IPs over threshold"),
    ("detect_suspicious_patterns", "detect_suspicious_patterns failed"),
    ("chat_prune_task", "chat_prune_task completed"),
    ("chat_prune_task", "chat_prune_task failed"),
    ("generate_auto_tools", "generate_auto_tools task failed"),
]


class MemoryHandler(logging.Handler):
    """Custom handler that stores log records in memory."""
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(self.format(record))


def test_task_executor_batch1_logs_have_required_fields():
    """All task_executor Batch 1 log calls must include step and status."""
    # Setup structured logging capture with memory handler
    logger = get_structured_logger("backend.services.tasks.task_executor")
    memory_handler = MemoryHandler()
    memory_handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [memory_handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    # Mock the database context to avoid real DB connections
    with patch("backend.services.tasks.task_executor.get_task_db") as mock_get_task_db, \
         patch("backend.services.tasks.task_executor.celery_app") as mock_celery:

        mock_db = MagicMock()
        mock_get_task_db.return_value.__enter__.return_value = mock_db
        mock_get_task_db.return_value.__exit__.return_value = None

        # Call the Celery tasks directly (they are regular functions when not running in Celery)
        daily_constitution_review()
        process_idle_tasks()

    # Get captured log lines
    log_lines = memory_handler.records

    # Find and verify the target log entries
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

    # Verify Batch 1 target patterns were found
    required_steps = {"daily_constitution_review", "process_idle_tasks"}
    found_steps = {p[0] for p in found_patterns}

    assert required_steps.issubset(found_steps), f"Missing required patterns: {required_steps - found_steps}. Found: {found_patterns}"
    assert len(found_patterns) >= 2, f"Expected at least 2 target log patterns, found {len(found_patterns)}. Found: {found_patterns}"


def test_task_executor_batch2_logs_have_required_fields():
    """All task_executor Batch 2 log calls (escalation timeout) must include step and status."""
    # Setup structured logging capture with memory handler
    logger = get_structured_logger("backend.services.tasks.task_executor")
    memory_handler = MemoryHandler()
    memory_handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [memory_handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    now = datetime.utcnow()
    # Create mock tasks - one that should be escalated, one that should fail escalation
    mock_task_escalated = MagicMock(spec=Task)
    mock_task_escalated.agentium_id = "task_123"
    mock_task_escalated.status = TaskStatus.IN_PROGRESS
    mock_task_escalated.is_idle_task = False
    mock_task_escalated.is_active = True
    mock_task_escalated.started_at = now - timedelta(seconds=600)  # 10 minutes ago, timeout is 300s
    mock_task_escalated.escalation_timeout_seconds = 300
    mock_task_escalated.status_history = []

    mock_task_fail_escalation = MagicMock(spec=Task)
    mock_task_fail_escalation.agentium_id = "task_456"
    mock_task_fail_escalation.status = TaskStatus.IN_PROGRESS
    mock_task_fail_escalation.is_idle_task = False
    mock_task_fail_escalation.is_active = True
    mock_task_fail_escalation.started_at = now - timedelta(seconds=600)
    mock_task_fail_escalation.escalation_timeout_seconds = 300
    mock_task_fail_escalation.status_history = []

    # Mock the database to return our tasks
    # The try/except is inside the for loop, so we need to raise during the second task's processing
    # flag_modified is imported from sqlalchemy.orm.attributes inside the function
    call_count = {"count": 0}

    def mock_flag_modified(*args, **kwargs):
        call_count["count"] += 1
        if call_count["count"] == 2:
            raise Exception("Simulated error during escalation")

    with patch("backend.services.tasks.task_executor.get_task_db") as mock_get_task_db, \
         patch("sqlalchemy.orm.attributes.flag_modified", side_effect=mock_flag_modified):
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = [
            mock_task_escalated, mock_task_fail_escalation
        ]
        mock_get_task_db.return_value.__enter__.return_value = mock_db
        mock_get_task_db.return_value.__exit__.return_value = None

        # Call the Celery task directly
        check_escalation_timeouts()

    # Get captured log lines
    log_lines = memory_handler.records

    # Find and verify the target log entries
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
                assert log_entry["status"] in ["started", "completed", "failed", "retrying", "scheduled", "escalated", "breach"], f"Invalid status: {log_entry['status']}"
                found_patterns.add((step_name, pattern))
                break

    # Verify Batch 2 target patterns were found
    required_steps = {"check_escalation_timeouts"}
    found_steps = {p[0] for p in found_patterns}

    assert required_steps.issubset(found_steps), f"Missing required patterns: {required_steps - found_steps}. Found: {found_patterns}"
    # Should find at least 2 of the 3 patterns (auto-escalated, failed to escalate, or check_escalation_timeouts failed)
    assert len(found_patterns) >= 2, f"Expected at least 2 target log patterns for Batch 2, found {len(found_patterns)}. Found: {found_patterns}"


def test_task_executor_batch3_logs_have_required_fields():
    """All task_executor Batch 3 log calls (citation graph, suspicious patterns, chat prune) must include step and status."""
    # Setup structured logging capture with memory handler
    logger = get_structured_logger("backend.services.tasks.task_executor")
    memory_handler = MemoryHandler()
    memory_handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [memory_handler]
    logger.logger.setLevel(logging.DEBUG)  # Need DEBUG to capture "no IPs over threshold"
    logger.logger.propagate = False

    # Mock the database context to avoid real DB connections
    with patch("backend.services.tasks.task_executor.get_task_db") as mock_get_task_db, \
         patch("redis.from_url") as mock_redis_from_url, \
         patch("backend.services.citation_graph_service.get_citation_graph_service") as mock_cg_service, \
         patch("backend.core.vector_store.get_vector_store") as mock_vs, \
         patch("backend.services.tasks.task_executor.run_chat_prune_task") as mock_chat_prune, \
         patch("backend.services.self_improvement_service.self_improvement_service") as mock_si_service:

        mock_db = MagicMock()
        mock_get_task_db.return_value.__enter__.return_value = mock_db
        mock_get_task_db.return_value.__exit__.return_value = None

        # Mock Redis for detect_suspicious_patterns - simulate finding blocked IPs
        mock_r = MagicMock()
        mock_redis_from_url.return_value = mock_r
        # First SCAN returns some keys with high scores
        mock_r.scan.side_effect = [
            (0, ["agentium:4xx:192.168.1.1:wsum"]),  # cursor=0, keys found
        ]
        # Pipeline get returns high score
        mock_pipe = MagicMock()
        mock_pipe.get.return_value = mock_pipe
        mock_pipe.execute.return_value = ["150.0"]  # Score above threshold
        mock_r.pipeline.return_value = mock_pipe
        mock_r.close.return_value = None

        # Mock citation graph service for update_citation_boosts
        mock_cg = MagicMock()
        mock_cg.compute_citation_boost.return_value = {}
        mock_cg.cleanup_old_edges.return_value = 0
        mock_cg_service.return_value = mock_cg

        # Mock vector store
        mock_collection = MagicMock()
        mock_collection.get.return_value = {"ids": [], "metadatas": []}
        mock_vs.return_value.get_collection.return_value = mock_collection

        # Mock chat prune
        mock_chat_prune.return_value = {"soft_deleted_count": 0, "hard_deleted_count": 0}

        # Mock self improvement service to raise exception for error logging
        mock_si_service.generate_auto_tools.side_effect = Exception("Simulated error")

        # Call the Celery tasks directly
        update_citation_boosts()
        cleanup_citation_edges()
        detect_suspicious_patterns()
        chat_prune_task()
        try:
            generate_auto_tools()
        except Exception:
            pass  # Expected exception

    # Get captured log lines
    log_lines = memory_handler.records

    # Find and verify the target log entries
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
                assert log_entry["status"] in ["started", "completed", "failed", "retrying", "scheduled", "escalated", "breach"], f"Invalid status: {log_entry['status']}"
                found_patterns.add((step_name, pattern))
                break

    # Verify Batch 3 target patterns were found
    required_steps = {"update_citation_boosts", "cleanup_citation_edges", "detect_suspicious_patterns", "chat_prune_task", "generate_auto_tools"}
    found_steps = {p[0] for p in found_patterns}

    assert required_steps.issubset(found_steps), f"Missing required patterns: {required_steps - found_steps}. Found: {found_patterns}"
    assert len(found_patterns) >= 5, f"Expected at least 5 target log patterns for Batch 3, found {len(found_patterns)}. Found: {found_patterns}"