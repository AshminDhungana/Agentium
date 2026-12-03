"""
Verification that PostgreSQL slow-query logging (pg_stat_statements) is
actually enabled. If the extension is not created in the database, every
slow-query read path silently returns empty and the feature is dead.
"""
import json
from sqlalchemy import text

from backend.models.entities.audit import AuditCategory, AuditLevel, AuditLog
from backend.services.slow_query_service import get_slow_queries, get_summary
from backend.services.tasks.task_executor import log_slow_query_summary_daily


def test_pg_stat_statements_available(db_session):
    """The pg_stat_statements extension must exist so slow-query analytics work."""
    summary = get_summary(db_session)
    assert summary.get("available") is True, (
        "pg_stat_statements extension is not installed — slow-query logging "
        "is disabled. Ensure shared_preload_libraries=pg_stat_statements is set "
        "and CREATE EXTENSION pg_stat_statements has run."
    )


def test_slow_query_captured_after_pg_sleep(db_session):
    """A query slower than 500 ms must appear in pg_stat_statements output."""
    db_session.execute(text("SELECT pg_sleep(0.6)"))
    db_session.commit()
    slow = get_slow_queries(db_session, limit=20, min_avg_ms=500.0)
    assert any("pg_sleep" in (q.query_preview or "") for q in slow), (
        "Expected pg_sleep(0.6) to be captured as a slow query."
    )


async def test_slow_queries_endpoint_returns_data(client, auth_headers):
    """GET /admin/slow-queries must succeed for an admin and return the list key."""
    response = await client.get("/api/v1/admin/slow-queries", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body.get("success") is True
    assert "slow_queries" in body


def test_log_slow_query_summary_daily_populates_audit_log(db_session):
    """Celery slow-query task must extract pg_stat_statements rows and persist AuditLog."""
    before_count = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "slow_query_summary")
        .count()
    )

    db_session.execute(text("SELECT pg_sleep(0.6)"))
    db_session.commit()

    result = log_slow_query_summary_daily()
    assert result.get("status") == "completed"
    assert result.get("queries_found", 0) >= 1

    db_session.expire_all()
    after_count = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "slow_query_summary")
        .count()
    )
    assert after_count == before_count + 1

    latest = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "slow_query_summary")
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    assert latest is not None
    assert latest.level == AuditLevel.WARNING
    assert latest.category == AuditCategory.SYSTEM
    assert latest.actor_type == "system"
    assert latest.actor_id == "DB_MONITOR"

    after_state = json.loads(latest.after_state)
    assert after_state["summary"]["available"] is True
    assert len(after_state["top_slow_queries"]) >= 1
    assert any(
        "pg_sleep" in (q.get("query_preview") or "")
        for q in after_state["top_slow_queries"]
    )


async def test_admin_slow_queries_endpoint_returns_populated_data(client, auth_headers, db_session):
    """
    GET /admin/slow-queries must return non-empty slow query data after slow queries are generated.
    """
    from sqlalchemy import text

    # 1. Generate a slow query in the database
    db_session.execute(text("SELECT pg_sleep(0.6)"))
    db_session.commit()

    # 2. Call the actual HTTP endpoint
    response = await client.get("/api/v1/admin/slow-queries", headers=auth_headers)

    # 3. Verify successful response
    assert response.status_code == 200
    body = response.json()
    assert body.get("success") is True
    assert "slow_queries" in body

    # 4. Verify data is POPULATED (non-empty)
    slow_queries = body["slow_queries"]
    assert isinstance(slow_queries, list)
    assert len(slow_queries) >= 1, "Expected at least one slow query in response"

    # 5. Verify the returned query data structure
    sq = slow_queries[0]
    assert "query_hash" in sq
    assert "query_preview" in sq
    assert "call_count" in sq
    assert "avg_duration_ms" in sq
    assert "total_duration_ms" in sq
    assert "min_duration_ms" in sq
    assert "max_duration_ms" in sq
    assert "rows_per_call" in sq
    assert "last_seen" in sq

    # 6. Verify it's actually our pg_sleep query
    assert any("pg_sleep" in (q.get("query_preview") or "") for q in slow_queries)
