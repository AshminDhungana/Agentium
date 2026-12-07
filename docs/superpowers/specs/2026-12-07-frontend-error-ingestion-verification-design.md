---
title: Frontend Error Ingestion Pipeline Verification (22.4.1)
date: 2026-12-07
status: draft
author: Claude Code
tags: [verification, monitoring, frontend, audit-log, integration-testing]
---

# Design: 22.4.1 — `POST /monitoring/frontend/errors` Ingestion Pipeline Verification

## Purpose
Verify the complete frontend error reporting pipeline works end-to-end:
1. Frontend `ErrorBoundary` catches a React rendering error
2. `errorReportingApi.report()` posts to `/api/v1/monitoring/frontend/errors`
3. Backend endpoint creates an `AuditLog` entry with correct fields
4. Data persists correctly in the database

## Scope
**In Scope (22.4.1 only):**
- End-to-end integration test of the ingestion pipeline
- Backend API endpoint verification
- AuditLog persistence verification

**Out of Scope (22.4.2):**
- MonitoringPage.tsx Operations tab real-time display verification
- WebSocket real-time updates
- Frontend UI rendering of the metric

## Current Implementation Summary

### Frontend (`frontend/src/services/errorReporting.ts`)
```typescript
export const errorReportingApi = {
    report: async (payload: ErrorReportPayload): Promise<void> => {
        await api.post('/api/v1/monitoring/frontend/errors', payload);
    },
};
```

### Frontend ErrorBoundary (`frontend/src/components/common/ErrorBoundary.tsx`)
- Catches React rendering errors via `componentDidCatch`
- Calls `errorReportingApi.report()` with: message, name, stack, component_stack, url
- Silently fails if telemetry posting fails (avoids endless error loops)

### Backend Endpoint (`backend/api/routes/monitoring_routes.py`)
```python
@router.post("/frontend/errors")
async def report_frontend_error(error_data: FrontendErrorRequest, db: Session = Depends(get_db)):
    metadata = {
        "stack": error_data.stack,
        "component_stack": error_data.component_stack,
        "url": error_data.url,
        "name": error_data.name
    }
    log_entry = AuditLog.log(
        level=AuditLevel.WARNING,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="frontend",
        action="frontend_error",
        description=f"Frontend Error ({error_data.name}): {error_data.message}",
        meta_data=metadata,
        success=False
    )
    db.add(log_entry)
    db.commit()
    return {"status": "recorded"}
```

### Monitoring Service (`backend/services/monitoring_service.py`)
`get_aggregated_metrics()` queries:
```python
frontend_errors_24h = db.query(AuditLog).filter(
    AuditLog.action == "frontend_error",
    AuditLog.created_at >= day_ago,
).count()
```

## Verification Design

### Test File
**New file:** `backend/tests/integration/test_frontend_error_ingestion.py`

### Test Strategy
Use FastAPI `TestClient` with real database session to test the complete HTTP → Database flow.

### Test Cases

#### 1. Happy Path - Full Pipeline Verification
- POST to `/api/v1/monitoring/frontend/errors` with complete payload
- Verify response: `{"status": "recorded"}`
- Query AuditLog table directly
- Verify entry exists with:
  - `action == "frontend_error"`
  - `level == "WARNING"` (AuditLevel.WARNING)
  - `category == "SYSTEM"` (AuditCategory.SYSTEM)
  - `actor_type == "system"`
  - `actor_id == "frontend"`
  - `success == False`
  - `description` contains error name and message
  - `meta_data` contains stack, component_stack, url, name

#### 2. Minimal Payload - Required Fields Only
- POST with only required `message` field (others default to empty strings)
- Verify AuditLog entry created successfully
- Verify optional fields in meta_data are empty strings

#### 3. Special Characters in Payload
- POST with Unicode characters, newlines, quotes in message/stack
- Verify AuditLog entry created and data integrity maintained

#### 4. Multiple Sequential Errors
- POST multiple errors in sequence
- Verify all entries persisted with correct timestamps
- Verify count matches number of requests

### Test Infrastructure
- Uses existing `TestClient` pattern from other integration tests
- Uses test database session fixture (existing `db` fixture)
- No external dependencies (Redis, Celery not required)
- Runs in < 5 seconds

### Success Criteria
- [ ] All test cases pass
- [ ] Tests run in CI without infrastructure dependencies
- [ ] Tests verify actual database persistence (not mocked)
- [ ] Coverage includes edge cases for data integrity

## Implementation Plan

1. **Create test file** `backend/tests/integration/test_frontend_error_ingestion.py`
2. **Implement test cases** using FastAPI TestClient
3. **Run tests locally** to verify
4. **Commit test file**
5. **Verify CI integration** (tests should run in existing pytest workflow)

## Dependencies
- Existing test fixtures: `client`, `db` (from conftest.py)
- AuditLog model and enums (already imported in monitoring_routes.py)
- No new dependencies required

## Risks & Mitigations
| Risk | Mitigation |
|------|------------|
| Test DB not cleaned between tests | Use transaction rollback fixture |
| AuditLog trigger blocks test inserts | Tests use `audit_maintenance_mode` context if needed |
| Frontend not actually tested | This is backend integration test; frontend unit tests already cover ErrorBoundary → errorReportingApi call |

## Future Work (22.4.2)
When 22.4.2 is addressed:
- Add test for `MonitoringPage.tsx` Operations tab displaying `frontend_errors_24h`
- Add WebSocket test for real-time updates
- Add E2E browser test with Playwright/Vitest browser mode