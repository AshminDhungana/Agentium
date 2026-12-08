import pytest
import json
from httpx import AsyncClient
from sqlalchemy.orm import Session
from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory
from datetime import datetime, timezone

pytestmark = pytest.mark.asyncio


async def test_get_frontend_errors_happy_path(async_client: AsyncClient, db_session: Session, auth_headers: dict):
    """POST an error, then GET list — verify all fields returned."""
    # Arrange: insert a frontend_error AuditLog entry
    log = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (TypeError): Cannot read property 'x' of undefined",
        metadata_json=json.dumps({
            "message": "Cannot read property 'x' of undefined",
            "name": "TypeError",
            "stack": "TypeError: Cannot read property 'x' of undefined\n    at Component.render",
            "component_stack": "    in Component (at App.tsx:15)\n    in App",
            "url": "https://app.example.com/dashboard",
        }),
        created_at=datetime.now(timezone.utc),
        success="N",
    )
    db_session.add(log)
    db_session.commit()
    db_session.refresh(log)

    # Act
    resp = await async_client.get("/api/v1/monitoring/frontend/errors", headers=auth_headers)

    # Assert
    assert resp.status_code == 200
    data = resp.json()
    assert "errors" in data
    assert len(data["errors"]) == 1
    err = data["errors"][0]
    assert err["id"] == str(log.id)
    assert err["message"] == "Cannot read property 'x' of undefined"
    assert err["name"] == "TypeError"
    assert "TypeError:" in err["stack"]
    assert "Component" in err["component_stack"]
    assert err["url"] == "https://app.example.com/dashboard"
    assert data["total"] == 1
    assert data["limit"] == 50
    assert data["offset"] == 0
    assert data["filters"]["days"] == 7


async def test_get_frontend_errors_filters_days(async_client: AsyncClient, db_session: Session, auth_headers: dict):
    """days=1 returns only recent errors."""
    from datetime import datetime, timezone, timedelta

    now = datetime.now(timezone.utc)
    old = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (Error): old",
        metadata_json=json.dumps({"message": "old", "name": "Error", "stack": "", "component_stack": "", "url": "/old"}),
        created_at=now - timedelta(days=10),
        success="N",
    )
    recent = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (Error): recent",
        metadata_json=json.dumps({"message": "recent", "name": "Error", "stack": "", "component_stack": "", "url": "/recent"}),
        created_at=now - timedelta(hours=12),
        success="N",
    )
    db_session.add_all([old, recent])
    db_session.commit()

    resp = await async_client.get("/api/v1/monitoring/frontend/errors?days=1", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["errors"][0]["message"] == "recent"


async def test_get_frontend_errors_filters_error_name(async_client: AsyncClient, db_session: Session, auth_headers: dict):
    """error_name=TypeError filters correctly."""
    err1 = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (TypeError): m1",
        metadata_json=json.dumps({"message": "m1", "name": "TypeError", "stack": "", "component_stack": "", "url": "/"}),
        success="N",
    )
    err2 = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (ReferenceError): m2",
        metadata_json=json.dumps({"message": "m2", "name": "ReferenceError", "stack": "", "component_stack": "", "url": "/"}),
        success="N",
    )
    db_session.add_all([err1, err2])
    db_session.commit()

    resp = await async_client.get("/api/v1/monitoring/frontend/errors?error_name=TypeError", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["errors"][0]["name"] == "TypeError"


async def test_get_frontend_errors_filters_url_contains(async_client: AsyncClient, db_session: Session, auth_headers: dict):
    """url_contains=dashboard filters correctly."""
    err1 = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (Error): m1",
        metadata_json=json.dumps({"message": "m1", "name": "Error", "stack": "", "component_stack": "", "url": "/dashboard"}),
        success="N",
    )
    err2 = AuditLog(
        action="frontend_error",
        category=AuditCategory.SYSTEM,
        level=AuditLevel.WARNING,
        actor_type="system",
        actor_id="frontend",
        description="Frontend Error (Error): m2",
        metadata_json=json.dumps({"message": "m2", "name": "Error", "stack": "", "component_stack": "", "url": "/settings"}),
        success="N",
    )
    db_session.add_all([err1, err2])
    db_session.commit()

    resp = await async_client.get("/api/v1/monitoring/frontend/errors?url_contains=dashboard", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert "dashboard" in data["errors"][0]["url"]


async def test_get_frontend_errors_pagination(async_client: AsyncClient, db_session: Session, auth_headers: dict):
    """limit=5&offset=0 and offset=5 work."""
    for i in range(12):
        db_session.add(AuditLog(
            action="frontend_error",
            category=AuditCategory.SYSTEM,
            level=AuditLevel.WARNING,
            actor_type="system",
            actor_id="frontend",
            description=f"Frontend Error (Error): m{i}",
            metadata_json=json.dumps({"message": f"m{i}", "name": "Error", "stack": "", "component_stack": "", "url": f"/page{i}"}),
            success="N",
        ))
    db_session.commit()

    # Page 1
    resp1 = await async_client.get("/api/v1/monitoring/frontend/errors?limit=5&offset=0", headers=auth_headers)
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert len(data1["errors"]) == 5
    assert data1["offset"] == 0
    assert data1["total"] == 12

    # Page 2
    resp2 = await async_client.get("/api/v1/monitoring/frontend/errors?limit=5&offset=5", headers=auth_headers)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert len(data2["errors"]) == 5
    assert data2["offset"] == 5

    # Page 3
    resp3 = await async_client.get("/api/v1/monitoring/frontend/errors?limit=5&offset=10", headers=auth_headers)
    assert resp3.status_code == 200
    data3 = resp3.json()
    assert len(data3["errors"]) == 2
    assert data3["offset"] == 10


async def test_websocket_broadcast_on_error_ingestion(async_client: AsyncClient, db_session: Session, auth_headers: dict):
    """WebSocket frontend_error event fires on POST."""
    from backend.api.routes.websocket import manager

    # Mock the broadcast to capture calls
    broadcast_calls = []
    original_broadcast = manager.broadcast

    async def mock_broadcast(payload):
        broadcast_calls.append(payload)
        # Don't actually broadcast to avoid interfering with other tests

    manager.broadcast = mock_broadcast

    try:
        # Act: POST a new frontend error
        payload = {
            "message": "WebSocket test error",
            "name": "TestError",
            "stack": "TestError: WebSocket test\n    at test",
            "component_stack": "in TestComponent",
            "url": "https://app.example.com/test",
        }
        resp = await async_client.post("/api/v1/monitoring/frontend/errors", json=payload, headers=auth_headers)
        assert resp.status_code == 200

        # Assert: WebSocket broadcast was called with frontend_error event
        assert len(broadcast_calls) == 1
        event = broadcast_calls[0]
        assert event["type"] == "frontend_error"
        assert "error" in event
        assert event["error"]["message"] == "WebSocket test error"
        assert event["error"]["name"] == "TestError"
        assert "timestamp" in event
    finally:
        manager.broadcast = original_broadcast