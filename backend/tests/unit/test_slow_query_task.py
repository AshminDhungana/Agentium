"""
Unit tests for slow_query_service and the Celery slow-query audit task
(log_slow_query_summary_daily).
"""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import json

from backend.celery_app import celery_app
from backend.models.entities.audit import AuditCategory, AuditLevel, AuditLog
from backend.services.slow_query_service import (
    SlowQuery,
    _extension_available,
    _has_stats_info_column,
    get_slow_queries,
    get_summary,
)
from backend.services.tasks.task_executor import log_slow_query_summary_daily


def test_celery_beat_registers_slow_query_daily_task():
    """Celery beat schedule must include the daily slow-query summary task."""
    beat = celery_app.conf.beat_schedule
    assert "log-slow-query-summary-daily" in beat
    entry = beat["log-slow-query-summary-daily"]
    assert entry["task"] == "agentium.tasks.task_executor.log_slow_query_summary_daily"
    assert entry["schedule"] == 86400.0


def test_extension_available_rolls_back_on_error():
    db = MagicMock()
    db.execute.side_effect = RuntimeError("db error")
    assert _extension_available(db) is False
    db.rollback.assert_called_once()


def test_has_stats_info_column_rolls_back_on_older_pg():
    db = MagicMock()
    db.execute.side_effect = RuntimeError("column stats_since does not exist")
    assert _has_stats_info_column(db) is False
    db.rollback.assert_called_once()


def test_get_slow_queries_maps_rows_without_stats_since():
    db = MagicMock()
    row = SimpleNamespace(
        query_hash="12345",
        query_preview="SELECT pg_sleep(0.6)",
        call_count=2,
        avg_duration_ms=601.5,
        total_duration_ms=1203.0,
        min_duration_ms=600.0,
        max_duration_ms=603.0,
        rows_per_call=1.0,
        last_seen=None,
    )
    with patch("backend.services.slow_query_service._extension_available", return_value=True), \
         patch("backend.services.slow_query_service._has_stats_info_column", return_value=False):
        db.execute.return_value.fetchall.return_value = [row]
        result = get_slow_queries(db, limit=10, min_avg_ms=500.0)

    assert len(result) == 1
    assert isinstance(result[0], SlowQuery)
    assert result[0].query_hash == "12345"
    assert result[0].avg_duration_ms == 601.5
    assert result[0].last_seen is None


def test_get_summary_unavailable():
    db = MagicMock()
    with patch("backend.services.slow_query_service._extension_available", return_value=False):
        summary = get_summary(db)
    assert summary["available"] is False


def test_log_slow_query_summary_daily_persists_audit_log():
    mock_db = MagicMock()

    @contextmanager
    def _fake_get_task_db():
        yield mock_db

    sample_queries = [
        SlowQuery(
            query_hash="999",
            query_preview="SELECT pg_sleep(0.7)",
            call_count=1,
            avg_duration_ms=700.5,
            total_duration_ms=700.5,
            min_duration_ms=700.5,
            max_duration_ms=700.5,
            rows_per_call=1.0,
            last_seen="2026-12-02T00:00:00+00:00",
        )
    ]
    sample_summary = {"available": True, "statement_count": 5, "total_execution_ms": 800.0}

    with patch("backend.services.tasks.task_executor.get_task_db", _fake_get_task_db), \
         patch("backend.services.slow_query_service.get_slow_queries", return_value=sample_queries), \
         patch("backend.services.slow_query_service.get_summary", return_value=sample_summary):
        result = log_slow_query_summary_daily()

    assert result["status"] == "completed"
    assert result["queries_found"] == 1
    assert result["summary"] == sample_summary

    mock_db.add.assert_called_once()
    added_entry = mock_db.add.call_args[0][0]
    assert isinstance(added_entry, AuditLog)
    assert added_entry.level == AuditLevel.WARNING
    assert added_entry.category == AuditCategory.SYSTEM
    assert added_entry.actor_type == "system"
    assert added_entry.actor_id == "DB_MONITOR"
    assert added_entry.action == "slow_query_summary"

    after_state = json.loads(added_entry.after_state)
    assert after_state["summary"] == sample_summary
    assert len(after_state["top_slow_queries"]) == 1
    assert after_state["top_slow_queries"][0]["query_hash"] == "999"
    mock_db.commit.assert_called_once()


def test_log_slow_query_summary_daily_skips_audit_when_no_slow_queries():
    mock_db = MagicMock()

    @contextmanager
    def _fake_get_task_db():
        yield mock_db

    sample_summary = {"available": True, "statement_count": 2, "total_execution_ms": 10.0}

    with patch("backend.services.tasks.task_executor.get_task_db", _fake_get_task_db), \
         patch("backend.services.slow_query_service.get_slow_queries", return_value=[]), \
         patch("backend.services.slow_query_service.get_summary", return_value=sample_summary):
        result = log_slow_query_summary_daily()

    assert result == {"status": "completed", "queries_found": 0, "summary": sample_summary}
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_log_slow_query_summary_daily_handles_exception():
    mock_db = MagicMock()

    @contextmanager
    def _fake_get_task_db():
        yield mock_db

    with patch("backend.services.tasks.task_executor.get_task_db", _fake_get_task_db), \
         patch("backend.services.slow_query_service.get_slow_queries", side_effect=RuntimeError("boom")):
        result = log_slow_query_summary_daily()

    assert result == {"error": "boom"}
    mock_db.add.assert_not_called()
