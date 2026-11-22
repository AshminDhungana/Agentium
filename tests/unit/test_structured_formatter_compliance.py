# tests/unit/test_structured_formatter_compliance.py
"""
Compliance tests for StructuredFormatter.
Verifies JSON output contains required correlation fields and PII redaction works.
"""
import json
import logging
import pytest
from backend.services.structured_logging import (
    StructuredFormatter,
    get_structured_logger,
    set_request_id,
    set_step_name,
    set_agent_id,
    set_task_id,
    set_session_id,
    clear_context,
)


class MemoryHandler(logging.Handler):
    """Custom handler that stores log records in memory."""
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(self.format(record))


def setup_memory_logger(logger_name: str = "test.logger"):
    """Create a logger with MemoryHandler and StructuredFormatter."""
    logger = get_structured_logger(logger_name)
    memory_handler = MemoryHandler()
    memory_handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [memory_handler]
    logger.logger.setLevel(logging.DEBUG)
    logger.logger.propagate = False
    return logger, memory_handler


def test_formatter_outputs_valid_json():
    """StructuredFormatter must output valid JSON."""
    logger, handler = setup_memory_logger()
    clear_context()

    logger.info("Test message")

    assert len(handler.records) == 1
    log_entry = json.loads(handler.records[0])
    assert log_entry["message"] == "Test message"
    assert log_entry["level"] == "INFO"
    assert "timestamp" in log_entry
    assert "logger" in log_entry


def test_formatter_includes_correlation_ids_when_set():
    """Formatter must include request_id, step, agent_id, task_id, session_id when context vars are set."""
    logger, handler = setup_memory_logger()
    clear_context()

    set_request_id("req-123")
    set_step_name("test_step")
    set_agent_id("agent-456")
    set_task_id("task-789")
    set_session_id("session-abc")

    logger.info("Test with context")

    log_entry = json.loads(handler.records[0])
    assert log_entry["request_id"] == "req-123"
    assert log_entry["step"] == "test_step"
    assert log_entry["agent_id"] == "agent-456"
    assert log_entry["task_id"] == "task-789"
    assert log_entry["session_id"] == "session-abc"


def test_formatter_includes_extra_fields():
    """Formatter must include extra fields passed to log call."""
    logger, handler = setup_memory_logger()
    clear_context()

    logger.info("Test with extras", custom_field="custom_value", count=42)

    log_entry = json.loads(handler.records[0])
    assert log_entry["custom_field"] == "custom_value"
    assert log_entry["count"] == 42


def test_formatter_includes_duration_ms_and_tokens():
    """Formatter must include duration_ms and tokens when provided."""
    logger, handler = setup_memory_logger()
    clear_context()

    logger.info("Test with metrics", duration_ms=150.5, tokens=1234)

    log_entry = json.loads(handler.records[0])
    assert log_entry["duration_ms"] == 150.5
    assert log_entry["tokens"] == 1234


def test_formatter_includes_status():
    """Formatter must include status when provided."""
    logger, handler = setup_memory_logger()
    clear_context()

    logger.info("Test with status", status="completed")

    log_entry = json.loads(handler.records[0])
    assert log_entry["status"] == "completed"


def test_formatter_redacts_pii_from_message():
    """Formatter must redact PII from the log message using MASK mode."""
    logger, handler = setup_memory_logger()
    clear_context()

    # Email is reliably detected and masked
    logger.info("Contact email is user@example.com")

    log_entry = json.loads(handler.records[0])
    message = log_entry["message"]
    assert "user@example.com" not in message
    # Email should be masked (u***@example.com format)
    assert "***@" in message or "*@example.com" in message


def test_formatter_redacts_pii_from_extra_fields():
    """Formatter must redact PII from extra string fields (except excluded fields) using MASK mode."""
    logger, handler = setup_memory_logger()
    clear_context()

    # api_key is reliably detected due to key name
    # email in custom_data is detected by regex
    logger.info("Test", api_key="sk-1234567890", custom_data="user@example.com")

    log_entry = json.loads(handler.records[0])
    # api_key should be masked (prefix preserved)
    assert log_entry["api_key"] == "sk-**********"
    # Email in custom_data should be masked
    assert log_entry["custom_data"].endswith("@example.com")
    assert "*" in log_entry["custom_data"]


def test_formatter_does_not_redact_excluded_fields():
    """Formatter must NOT redact PII from excluded fields (request_id, step, agent_id, task_id, session_id, duration_ms, tokens, status, level, logger)."""
    logger, handler = setup_memory_logger()
    clear_context()

    # These fields should NOT be redacted even if they look like PII
    logger.info(
        "Test",
        request_id="user@example.com",  # email-like request_id
        step="password",                # password-like step
        agent_id="sk-12345",            # api-key-like agent_id
        task_id="secret123",            # secret-like task_id
        session_id="api-key-abc",       # api-key-like session_id
    )

    log_entry = json.loads(handler.records[0])
    # Excluded fields should preserve their values
    assert log_entry["request_id"] == "user@example.com"
    assert log_entry["step"] == "password"
    assert log_entry["agent_id"] == "sk-12345"
    assert log_entry["task_id"] == "secret123"
    assert log_entry["session_id"] == "api-key-abc"


def test_formatter_includes_log_level_and_logger_name():
    """Formatter must include level and logger name in output."""
    logger, handler = setup_memory_logger("my.custom.logger")
    clear_context()

    logger.warning("Warning message")

    log_entry = json.loads(handler.records[0])
    assert log_entry["level"] == "WARNING"
    assert log_entry["logger"] == "my.custom.logger"


def test_formatter_handles_exception_info():
    """Formatter must handle exc_info properly - logs error level message."""
    logger, handler = setup_memory_logger()
    clear_context()

    try:
        raise ValueError("Test error")
    except ValueError:
        logger.exception("Exception occurred")

    log_entry = json.loads(handler.records[0])
    assert log_entry["level"] == "ERROR"
    assert log_entry["message"] == "Exception occurred"
    # The StructuredFormatter logs the message; exc_info is handled by the logging framework
    # but not currently included in the JSON output (could be enhanced)


def test_formatter_timestamp_format():
    """Formatter must output timestamp in ISO format with Z suffix."""
    logger, handler = setup_memory_logger()
    clear_context()

    logger.info("Test timestamp")

    log_entry = json.loads(handler.records[0])
    timestamp = log_entry["timestamp"]
    assert timestamp.endswith("Z")
    # Verify it's parseable ISO format
    from datetime import datetime
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    assert isinstance(parsed, datetime)


def test_step_naming_convention():
    """Log calls should use {verb}_{noun} step naming convention."""
    logger, handler = setup_memory_logger()
    clear_context()

    # These are examples of valid step names per the convention
    valid_steps = [
        "persist_plan",
        "execute_subtask",
        "enqueue_deferred",
        "finalize_workflow",
        "daily_constitution_review",
        "process_idle_tasks",
        "check_escalation_timeouts",
        "update_citation_boosts",
        "cleanup_citation_edges",
        "detect_suspicious_patterns",
        "chat_prune_task",
        "generate_auto_tools",
        "execute_task_async",
        "checkpoint_received",
        "execute_with_skill_rag",
        "fire_reminder",
        "execute_deferred_subtask",
        "scan_agent_health",
        "reassign_orphaned_task",
        "check_system_resources",
        "check_channel_health",
        "reconnect_channel",
        "correlate_anomalies",
        "execute_auto_recovery",
        "predict_health_api",
        "review_constitution",
        "predict_scaling",
        "optimize_preferences",
        "reindex_rag_collections",
        "verify_genesis_agents",
    ]

    for step in valid_steps:
        handler.records.clear()
        logger.info(f"Step {step}", step=step, status="started")
        log_entry = json.loads(handler.records[0])
        assert log_entry["step"] == step
        # Verify it matches verb_noun pattern (contains underscore, lowercase)
        assert "_" in step
        assert step == step.lower()


def test_status_values():
    """Log calls should use valid status values."""
    logger, handler = setup_memory_logger()
    clear_context()

    valid_statuses = [
        "started",
        "completed",
        "failed",
        "retrying",
        "escalated",
        "breach",
        "scheduled",
        "critic_rejected",
        "critic_escalated",
    ]

    for status in valid_statuses:
        handler.records.clear()
        logger.info(f"Status {status}", step="test_step", status=status)
        log_entry = json.loads(handler.records[0])
        assert log_entry["status"] == status


if __name__ == "__main__":
    pytest.main([__file__, "-v"])