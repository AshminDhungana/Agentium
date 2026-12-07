"""Integration tests for frontend error ingestion pipeline (22.4.1)."""

import pytest

from backend.models.entities.audit import AuditLog, AuditLevel, AuditCategory


class TestFrontendErrorIngestion:
    """Tests for POST /api/v1/monitoring/frontend/errors → AuditLog pipeline."""

    async def test_frontend_error_ingestion_happy_path(self, client, db_session):
        """Full pipeline: POST with complete payload → AuditLog entry with all fields correct."""
        payload = {
            "message": "Cannot read property 'map' of undefined",
            "name": "TypeError",
            "stack": "TypeError: Cannot read property 'map' of undefined\n    at Component.render (Component.tsx:42)\n    at processChild (react-dom.development.js:12345)",
            "component_stack": "    in Component (at App.tsx:10)\n    in App (at index.tsx:5)",
            "url": "https://app.example.com/dashboard",
        }

        response = await client.post("/api/v1/monitoring/frontend/errors", json=payload)

        assert response.status_code == 200
        assert response.json() == {"status": "recorded"}

        # Query AuditLog directly
        log_entry = db_session.query(AuditLog).filter(AuditLog.action == "frontend_error").first()
        assert log_entry is not None

        # Verify all AuditLog fields
        assert log_entry.action == "frontend_error"
        assert log_entry.level == AuditLevel.WARNING
        assert log_entry.category == AuditCategory.SYSTEM
        assert log_entry.actor_type == "system"
        assert log_entry.actor_id == "frontend"
        assert log_entry.success == "N"  # Stored as 'Y'/'N' string
        assert "TypeError" in log_entry.description
        assert "Cannot read property 'map' of undefined" in log_entry.description

        # Verify metadata (stored in metadata_json column)
        import json
        meta = json.loads(log_entry.metadata_json) if log_entry.metadata_json else {}
        assert meta["stack"] == payload["stack"]
        assert meta["component_stack"] == payload["component_stack"]
        assert meta["url"] == payload["url"]
        assert meta["name"] == payload["name"]

    async def test_frontend_error_ingestion_minimal_payload(self, client, db_session):
        """POST with only required 'message' field → AuditLog entry created with defaults."""
        payload = {
            "message": "Minimal error message",
            # name, stack, component_stack, url should default to empty strings
        }

        response = await client.post("/api/v1/monitoring/frontend/errors", json=payload)

        assert response.status_code == 200
        assert response.json() == {"status": "recorded"}

        log_entry = db_session.query(AuditLog).filter(AuditLog.action == "frontend_error").first()
        assert log_entry is not None

        # Verify required fields
        assert log_entry.action == "frontend_error"
        assert log_entry.level == AuditLevel.WARNING
        assert log_entry.category == AuditCategory.SYSTEM
        assert log_entry.actor_type == "system"
        assert log_entry.actor_id == "frontend"
        assert log_entry.success == "N"
        assert "Minimal error message" in log_entry.description

        # Verify optional metadata fields default to schema defaults
        import json
        meta = json.loads(log_entry.metadata_json) if log_entry.metadata_json else {}
        assert meta["name"] == "Error"  # Schema default
        assert meta["stack"] == ""
        assert meta["component_stack"] == ""
        assert meta["url"] == ""

    async def test_frontend_error_ingestion_special_characters(self, client, db_session):
        """POST with Unicode, newlines, quotes → data integrity maintained."""
        payload = {
            "message": "Error: 用户名不能为空 🚫\nLine 1\nLine 2\tTab",
            "name": "ValidationError",
            "stack": "ValidationError: 用户名不能为空 🚫\n    at validate (form.tsx:15)\n    at handleSubmit (form.tsx:42)\n\nCaused by: \"missing field\"",
            "component_stack": "    in Form (at Page.tsx:20)\n    in Page",
            "url": "https://app.example.com/form?param=value&other=test",
        }

        response = await client.post("/api/v1/monitoring/frontend/errors", json=payload)

        assert response.status_code == 200
        assert response.json() == {"status": "recorded"}

        log_entry = db_session.query(AuditLog).filter(AuditLog.action == "frontend_error").first()
        assert log_entry is not None

        # Verify all special characters preserved
        import json
        meta = json.loads(log_entry.metadata_json) if log_entry.metadata_json else {}
        assert meta["name"] == payload["name"]
        assert meta["stack"] == payload["stack"]
        assert meta["component_stack"] == payload["component_stack"]
        assert meta["url"] == payload["url"]

        # Verify description contains the message
        assert "用户名不能为空" in log_entry.description
        assert "🚫" in log_entry.description

    async def test_frontend_error_ingestion_multiple_sequential(self, client, db_session):
        """POST multiple errors in sequence → all entries persisted with correct timestamps."""
        errors = [
            {"message": "Error 1", "name": "Error", "stack": "stack1", "component_stack": "comp1", "url": "https://a.com"},
            {"message": "Error 2", "name": "TypeError", "stack": "stack2", "component_stack": "comp2", "url": "https://b.com"},
            {"message": "Error 3", "name": "ReferenceError", "stack": "stack3", "component_stack": "comp3", "url": "https://c.com"},
        ]

        for payload in errors:
            response = await client.post("/api/v1/monitoring/frontend/errors", json=payload)
            assert response.status_code == 200
            assert response.json() == {"status": "recorded"}

        # Query all entries
        log_entries = db_session.query(AuditLog).filter(AuditLog.action == "frontend_error").order_by(AuditLog.created_at).all()
        assert len(log_entries) == 3

        # Verify each entry
        for i, (entry, payload) in enumerate(zip(log_entries, errors)):
            assert entry.action == "frontend_error"
            assert entry.level == AuditLevel.WARNING
            assert entry.category == AuditCategory.SYSTEM
            assert entry.actor_type == "system"
            assert entry.actor_id == "frontend"
            assert entry.success == "N"
            assert payload["message"] in entry.description
            assert payload["name"] in entry.description

            import json
            meta = json.loads(entry.metadata_json) if entry.metadata_json else {}
            assert meta["stack"] == payload["stack"]
            assert meta["component_stack"] == payload["component_stack"]
            assert meta["url"] == payload["url"]
            assert meta["name"] == payload["name"]

        # Verify timestamps are ordered
        assert log_entries[0].created_at <= log_entries[1].created_at <= log_entries[2].created_at