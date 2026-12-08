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