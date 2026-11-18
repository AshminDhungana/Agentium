# tests/unit/test_task_executor_logging.py
import json
import logging
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.tasks.task_executor import (
    daily_constitution_review,
    process_idle_tasks,
)
from backend.services.structured_logging import StructuredFormatter, get_structured_logger


# Target the 2 non-compliant log messages by their message content patterns
TARGET_LOG_PATTERNS = [
    ("daily_constitution_review", "Daily constitution review started"),
    ("process_idle_tasks", "Idle task processing started"),
]


class MemoryHandler(logging.Handler):
    """Custom handler that stores log records in memory."""
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(self.format(record))


def test_task_executor_logs_have_required_fields():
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

    # Verify all target patterns were found
    required_steps = {"daily_constitution_review", "process_idle_tasks"}
    found_steps = {p[0] for p in found_patterns}

    assert required_steps.issubset(found_steps), f"Missing required patterns: {required_steps - found_steps}. Found: {found_patterns}"
    assert len(found_patterns) == 2, f"Expected 2 target log patterns, found {len(found_patterns)}. Found: {found_patterns}"