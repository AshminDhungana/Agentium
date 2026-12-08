# Frontend Error Surface Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement backend endpoint, WebSocket broadcast, and frontend UI to fetch and display ingested frontend errors in real time in MonitoringPage.tsx.

**Architecture:** Add GET /api/v1/monitoring/frontend/errors endpoint to query AuditLog, broadcast frontend_error WebSocket event on ingestion, add getFrontendErrors() to monitoringService, add "Frontend Errors" tab to MonitoringPage.tsx with filters, pagination, expandable rows, and real-time WebSocket listener.

**Tech Stack:** FastAPI (backend), SQLAlchemy (AuditLog), React/TypeScript/Vite (frontend), WebSocket manager (existing), React Testing Library + pytest (testing)

## Global Constraints

- Backend: Use existing `AuditLog` model with `action="frontend_error"` filter; extract fields from `meta_data` JSON column
- Backend: Order by `created_at DESC`; apply filters in SQL for performance
- Backend: WebSocket broadcast uses existing `manager.broadcast()` from `backend.api.routes.websocket`
- Frontend: Tab order — Operations → **Frontend Errors** → SLA → Incidents → Chaos → Slow Queries
- Frontend: WebSocket listener uses existing `useWebSocketStore` hook
- Frontend: Types match backend response exactly (`FrontendError`, `FrontendErrorsResponse`)
- Tests: Backend integration tests in `backend/tests/integration/test_frontend_errors_endpoint.py`
- Tests: Frontend unit tests in `frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx`
- TDD: Write failing test first, then implementation, then verify pass
- Commit after each task

---

### Task 1: Backend - Add GET /api/v1/monitoring/frontend/errors endpoint

**Files:**
- Create: `backend/tests/integration/test_frontend_errors_endpoint.py`
- Modify: `backend/api/routes/monitoring_routes.py` (add endpoint after line ~1055)

**Interfaces:**
- Consumes: `AuditLog` model, `get_db` dependency, `get_current_active_user` dependency
- Produces: `get_frontend_errors()` async function — called by frontend `monitoringService.getFrontendErrors()`

- [ ] **Step 1: Write failing integration test for happy path**

```python
# backend/tests/integration/test_frontend_errors_endpoint.py
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.audit_log import AuditLog
from datetime import datetime, timezone

pytestmark = pytest.mark.asyncio

async def test_get_frontend_errors_happy_path(client: AsyncClient, db: AsyncSession, auth_headers: dict):
    """POST an error, then GET list — verify all fields returned."""
    # Arrange: insert a frontend_error AuditLog entry
    log = AuditLog(
        action="frontend_error",
        meta_data={
            "message": "Cannot read property 'x' of undefined",
            "name": "TypeError",
            "stack": "TypeError: Cannot read property 'x' of undefined\n    at Component.render",
            "component_stack": "    in Component (at App.tsx:15)\n    in App",
            "url": "https://app.example.com/dashboard",
        },
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)

    # Act
    resp = await client.get("/api/v1/monitoring/frontend/errors", headers=auth_headers)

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py::test_get_frontend_errors_happy_path -v`
Expected: FAIL with "404 Not Found" (endpoint doesn't exist yet)

- [ ] **Step 3: Implement GET endpoint in monitoring_routes.py**

```python
# backend/api/routes/monitoring_routes.py
# Add after the existing POST /frontend/errors endpoint (around line 1055)

from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session
from backend.models.audit_log import AuditLog
from typing import Optional
from fastapi import Query

@router.get(
    "/frontend/errors",
    summary="Get Frontend Errors",
    description="Fetch paginated frontend errors with filters.",
    responses=build_responses(None),
)
async def get_frontend_errors(
    days: int = Query(default=7, ge=1, le=90, description="Look-back window in days"),
    limit: int = Query(default=50, ge=1, le=200, description="Max errors to return"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
    error_name: Optional[str] = Query(None, description="Filter by error name (e.g., 'TypeError')"),
    url_contains: Optional[str] = Query(None, description="Filter by URL substring"),
    current_user: dict = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Fetch frontend errors from AuditLog with filters and pagination."""
    # Base query: filter by action = 'frontend_error'
    base_query = select(AuditLog).where(AuditLog.action == "frontend_error")
    
    # Time window filter
    from datetime import datetime, timedelta, timezone
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    base_query = base_query.where(AuditLog.created_at >= cutoff)
    
    # Filter by error name (from meta_data JSON)
    if error_name:
        base_query = base_query.where(AuditLog.meta_data["name"].astext == error_name)
    
    # Filter by URL contains (from meta_data JSON)
    if url_contains:
        base_query = base_query.where(AuditLog.meta_data["url"].astext.ilike(f"%{url_contains}%"))
    
    # Order by created_at DESC
    base_query = base_query.order_by(AuditLog.created_at.desc())
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total = db.execute(count_query).scalar()
    
    # Apply pagination
    paginated_query = base_query.limit(limit).offset(offset)
    results = db.execute(paginated_query).scalars().all()
    
    # Transform to response format
    errors = []
    for log in results:
        meta = log.meta_data or {}
        errors.append({
            "id": str(log.id),
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "message": meta.get("message", ""),
            "name": meta.get("name", ""),
            "stack": meta.get("stack", ""),
            "component_stack": meta.get("component_stack", ""),
            "url": meta.get("url", ""),
        })
    
    return {
        "errors": errors,
        "total": total,
        "limit": limit,
        "offset": offset,
        "filters": {
            "days": days,
            "error_name": error_name,
            "url_contains": url_contains,
        }
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py::test_get_frontend_errors_happy_path -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/tests/integration/test_frontend_errors_endpoint.py backend/api/routes/monitoring_routes.py
git commit -m "feat(backend): add GET /monitoring/frontend/errors endpoint with filters and pagination"
```

---

### Task 2: Backend - Add filter and pagination tests

**Files:**
- Modify: `backend/tests/integration/test_frontend_errors_endpoint.py` (add test functions)

**Interfaces:**
- Consumes: `get_frontend_errors()` endpoint from Task 1
- Produces: Additional test coverage for filters and pagination

- [ ] **Step 1: Write failing filter tests**

```python
# Add to backend/tests/integration/test_frontend_errors_endpoint.py

async def test_get_frontend_errors_filters_days(client: AsyncClient, db: AsyncSession, auth_headers: dict):
    """days=1 returns only recent errors."""
    from datetime import datetime, timezone, timedelta
    
    now = datetime.now(timezone.utc)
    old = AuditLog(
        action="frontend_error",
        meta_data={"message": "old", "name": "Error", "stack": "", "component_stack": "", "url": "/old"},
        created_at=now - timedelta(days=10),
    )
    recent = AuditLog(
        action="frontend_error",
        meta_data={"message": "recent", "name": "Error", "stack": "", "component_stack": "", "url": "/recent"},
        created_at=now - timedelta(hours=12),
    )
    db.add_all([old, recent])
    await db.commit()
    
    resp = await client.get("/api/v1/monitoring/frontend/errors?days=1", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["errors"][0]["message"] == "recent"

async def test_get_frontend_errors_filters_error_name(client: AsyncClient, db: AsyncSession, auth_headers: dict):
    """error_name=TypeError filters correctly."""
    err1 = AuditLog(action="frontend_error", meta_data={"message": "m1", "name": "TypeError", "stack": "", "component_stack": "", "url": "/"})
    err2 = AuditLog(action="frontend_error", meta_data={"message": "m2", "name": "ReferenceError", "stack": "", "component_stack": "", "url": "/"})
    db.add_all([err1, err2])
    await db.commit()
    
    resp = await client.get("/api/v1/monitoring/frontend/errors?error_name=TypeError", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["errors"][0]["name"] == "TypeError"

async def test_get_frontend_errors_filters_url_contains(client: AsyncClient, db: AsyncSession, auth_headers: dict):
    """url_contains=dashboard filters correctly."""
    err1 = AuditLog(action="frontend_error", meta_data={"message": "m1", "name": "Error", "stack": "", "component_stack": "", "url": "/dashboard"})
    err2 = AuditLog(action="frontend_error", meta_data={"message": "m2", "name": "Error", "stack": "", "component_stack": "", "url": "/settings"})
    db.add_all([err1, err2])
    await db.commit()
    
    resp = await client.get("/api/v1/monitoring/frontend/errors?url_contains=dashboard", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert "dashboard" in data["errors"][0]["url"]

async def test_get_frontend_errors_pagination(client: AsyncClient, db: AsyncSession, auth_headers: dict):
    """limit=5&offset=0 and offset=5 work."""
    for i in range(12):
        db.add(AuditLog(action="frontend_error", meta_data={"message": f"m{i}", "name": "Error", "stack": "", "component_stack": "", "url": f"/page{i}"}))
    await db.commit()
    
    # Page 1
    resp1 = await client.get("/api/v1/monitoring/frontend/errors?limit=5&offset=0", headers=auth_headers)
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert len(data1["errors"]) == 5
    assert data1["offset"] == 0
    assert data1["total"] == 12
    
    # Page 2
    resp2 = await client.get("/api/v1/monitoring/frontend/errors?limit=5&offset=5", headers=auth_headers)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert len(data2["errors"]) == 5
    assert data2["offset"] == 5
    
    # Page 3
    resp3 = await client.get("/api/v1/monitoring/frontend/errors?limit=5&offset=10", headers=auth_headers)
    assert resp3.status_code == 200
    data3 = resp3.json()
    assert len(data3["errors"]) == 2
    assert data3["offset"] == 10
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py -v -k "filter or pagination"`
Expected: FAIL (tests don't exist yet in file)

- [ ] **Step 3: Tests already pass** (endpoint implementation from Task 1 handles all filters)

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py -v`
Expected: All tests PASS

- [ ] **Step 4: Commit**

```bash
git add backend/tests/integration/test_frontend_errors_endpoint.py
git commit -m "test(backend): add filter and pagination tests for GET /monitoring/frontend/errors"
```

---

### Task 3: Backend - Add WebSocket broadcast on error ingestion

**Files:**
- Modify: `backend/api/routes/monitoring_routes.py` (extend existing `report_frontend_error`)
- Modify: `backend/tests/integration/test_frontend_errors_endpoint.py` (add WebSocket test)

**Interfaces:**
- Consumes: Existing `manager` from `backend.api.routes.websocket`, `report_frontend_error` endpoint
- Produces: WebSocket `frontend_error` event broadcast on every successful POST

- [ ] **Step 1: Write failing WebSocket test**

```python
# Add to backend/tests/integration/test_frontend_errors_endpoint.py

async def test_websocket_broadcast_on_error_ingestion(client: AsyncClient, db: AsyncSession, auth_headers: dict):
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
        resp = await client.post("/api/v1/monitoring/frontend/errors", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py::test_websocket_broadcast_on_error_ingestion -v`
Expected: FAIL (broadcast not implemented yet)

- [ ] **Step 3: Implement WebSocket broadcast in report_frontend_error**

```python
# backend/api/routes/monitoring_routes.py
# In the existing report_frontend_error function, after committing the AuditLog entry:

# Add these imports at top of file if not already present:
from backend.api.routes.websocket import manager
import asyncio
from datetime import datetime

# Inside report_frontend_error, after: db.commit() and db.refresh(log_entry)
# Add:

    # Broadcast to WebSocket clients for real-time UI updates
    ws_payload = {
        "type": "frontend_error",
        "error": {
            "id": str(log_entry.id),
            "created_at": log_entry.created_at.isoformat() if log_entry.created_at else None,
            "message": error_data.message,
            "name": error_data.name,
            "stack": error_data.stack,
            "component_stack": error_data.component_stack,
            "url": error_data.url,
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(manager.broadcast(ws_payload))
    except RuntimeError:
        pass  # No event loop running (e.g., in tests without async context)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py::test_websocket_broadcast_on_error_ingestion -v`
Expected: PASS

- [ ] **Step 5: Run all backend tests**

Run: `cd backend && pytest tests/integration/test_frontend_errors_endpoint.py -v`
Expected: All tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/api/routes/monitoring_routes.py backend/tests/integration/test_frontend_errors_endpoint.py
git commit -m "feat(backend): add WebSocket broadcast on frontend error ingestion"
```

---

### Task 4: Frontend - Add types and getFrontendErrors to monitoringService

**Files:**
- Modify: `frontend/src/services/monitoring.ts` (add interfaces and method)

**Interfaces:**
- Consumes: Backend `GET /api/v1/monitoring/frontend/errors` response
- Produces: `FrontendError`, `FrontendErrorsResponse` types; `monitoringService.getFrontendErrors()` method

- [ ] **Step 1: Write failing unit test for service method**

```typescript
// frontend/src/services/__tests__/monitoring.frontendErrors.test.ts
import { monitoringService } from '../monitoring';
import { api } from '../api';

// Mock the api module
vi.mock('../api', () => ({
  api: {
    get: vi.fn(),
  },
}));

describe('monitoringService.getFrontendErrors', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('calls correct endpoint with params and returns typed response', async () => {
    const mockResponse = {
      data: {
        errors: [
          {
            id: 'uuid-1',
            created_at: '2026-12-08T10:30:00Z',
            message: 'Test error',
            name: 'TypeError',
            stack: 'TypeError: Test error\n    at Component',
            component_stack: 'in Component',
            url: 'https://app.example.com/page',
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
        filters: { days: 7, error_name: null, url_contains: null },
      },
    };
    (api.get as vi.Mock).mockResolvedValue(mockResponse);

    const result = await monitoringService.getFrontendErrors({
      days: 7,
      limit: 50,
      offset: 0,
      error_name: 'TypeError',
      url_contains: 'dashboard',
    });

    expect(api.get).toHaveBeenCalledWith(
      '/api/v1/monitoring/frontend/errors?days=7&limit=50&offset=0&error_name=TypeError&url_contains=dashboard'
    );
    expect(result.errors).toHaveLength(1);
    expect(result.errors[0].name).toBe('TypeError');
    expect(result.total).toBe(1);
  });

  it('omits undefined params from query string', async () => {
    const mockResponse = { data: { errors: [], total: 0, limit: 50, offset: 0, filters: { days: 7, error_name: null, url_contains: null } } };
    (api.get as vi.Mock).mockResolvedValue(mockResponse);

    await monitoringService.getFrontendErrors({ days: 30 });

    expect(api.get).toHaveBeenCalledWith('/api/v1/monitoring/frontend/errors?days=30');
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- src/services/__tests__/monitoring.frontendErrors.test.ts`
Expected: FAIL (method doesn't exist yet)

- [ ] **Step 3: Implement types and method in monitoring.ts**

```typescript
// frontend/src/services/monitoring.ts
// Add after existing imports (around line 2)

export interface FrontendError {
  id: string;
  created_at: string;
  message: string;
  name: string;
  stack: string;
  component_stack: string;
  url: string;
}

export interface FrontendErrorsResponse {
  errors: FrontendError[];
  total: number;
  limit: number;
  offset: number;
  filters: {
    days: number;
    error_name: string | null;
    url_contains: string | null;
  };
}

// Add to monitoringService object (after getSlowQueries method, around line 324):

  /**
   * Fetch paginated frontend errors with optional filters.
   * Maps to GET /api/v1/monitoring/frontend/errors
   */
  getFrontendErrors: async (params?: {
    days?: number;
    limit?: number;
    offset?: number;
    error_name?: string;
    url_contains?: string;
  }): Promise<FrontendErrorsResponse> => {
    const searchParams = new URLSearchParams();
    if (params?.days !== undefined) searchParams.append('days', String(params.days));
    if (params?.limit !== undefined) searchParams.append('limit', String(params.limit));
    if (params?.offset !== undefined) searchParams.append('offset', String(params.offset));
    if (params?.error_name) searchParams.append('error_name', params.error_name);
    if (params?.url_contains) searchParams.append('url_contains', params.url_contains);

    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    const response = await api.get<FrontendErrorsResponse>(
      `/api/v1/monitoring/frontend/errors${query}`
    );
    return response.data;
  },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- src/services/__tests__/monitoring.frontendErrors.test.ts`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/services/monitoring.ts frontend/src/services/__tests__/monitoring.frontendErrors.test.ts
git commit -m "feat(frontend): add getFrontendErrors to monitoringService with types"
```

---

### Task 5: Frontend - Add "Frontend Errors" tab to MonitoringPage.tsx

**Files:**
- Modify: `frontend/src/pages/MonitoringPage.tsx` (add tab type, tab button, tab content)

**Interfaces:**
- Consumes: `monitoringService.getFrontendErrors()`, `FrontendError` type
- Produces: New tab in MonitoringPage UI

- [ ] **Step 1: Write failing test for tab rendering**

```tsx
// frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx
import { render, screen, waitFor } from '@testing-library/react';
import { MonitoringPage } from '../MonitoringPage';
import { monitoringService } from '../../services/monitoring';
import { useWebSocketStore } from '../../stores/websocketStore';

// Mock dependencies
vi.mock('../../services/monitoring');
vi.mock('../../stores/websocketStore');

describe('MonitoringPage - Frontend Errors tab', () => {
  const mockGetFrontendErrors = monitoringService.getFrontendErrors as vi.Mock;
  const mockSubscribe = vi.fn(() => vi.fn());
  
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetFrontendErrors.mockResolvedValue({
      errors: [],
      total: 0,
      limit: 50,
      offset: 0,
      filters: { days: 7, error_name: null, url_contains: null },
    });
    (useWebSocketStore as unknown as vi.Mock).mockReturnValue({ subscribe: mockSubscribe });
  });

  it('renders Frontend Errors tab button', () => {
    render(<MonitoringPage />);
    expect(screen.getByText('Frontend Errors')).toBeInTheDocument();
  });

  it('fetches errors when tab is clicked', async () => {
    render(<MonitoringPage />);
    // Click Operations tab first (default), then Frontend Errors
    const tab = screen.getByText('Frontend Errors');
    tab.click();
    
    await waitFor(() => {
      expect(mockGetFrontendErrors).toHaveBeenCalled();
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx`
Expected: FAIL (tab doesn't exist)

- [ ] **Step 3: Add tab type and button in MonitoringPage.tsx**

```typescript
// frontend/src/pages/MonitoringPage.tsx
// Around line where Tab type is defined (find existing Tab type)

type Tab = 
  | 'dashboard' 
  | 'violations' 
  | 'recovery' 
  | 'operations' 
  | 'frontend_errors'  // ADD THIS
  | 'sla' 
  | 'incidents' 
  | 'chaos' 
  | 'slow_queries';

// In the tab buttons section (find the nav/tab buttons), add:
// Between Operations and SLA tabs

<TabButton 
  tab="frontend_errors" 
  activeTab={activeTab} 
  setActiveTab={setActiveTab} 
  label="Frontend Errors" 
/>

// In the tab content render section, add case for 'frontend_errors':
// Import FrontendErrorsTab component (defined in next task)
import { FrontendErrorsTab } from './MonitoringPage'; // or separate file

// In the render switch/case:
{activeTab === 'frontend_errors' && <FrontendErrorsTab />}
```

- [ ] **Step 4: Run test to verify it passes** (will still fail until FrontendErrorsTab is implemented)

Run: `cd frontend && npm test -- src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx`
Expected: FAIL (FrontendErrorsTab not defined yet)

- [ ] **Step 5: Commit partial work**

```bash
git add frontend/src/pages/MonitoringPage.tsx frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx
git commit -m "feat(frontend): add Frontend Errors tab button to MonitoringPage"
```

---

### Task 6: Frontend - Implement FrontendErrorsTab component

**Files:**
- Modify: `frontend/src/pages/MonitoringPage.tsx` (add FrontendErrorsTab component)

**Interfaces:**
- Consumes: `monitoringService.getFrontendErrors()`, `FrontendError`, `FrontendErrorsResponse`, `useWebSocketStore`
- Produces: Complete tab UI with filters, table, pagination, expandable rows, real-time updates

- [ ] **Step 1: Write failing tests for component behavior**

```tsx
// Add to frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx

describe('FrontendErrorsTab', () => {
  const mockGetFrontendErrors = monitoringService.getFrontendErrors as vi.Mock;
  const mockSubscribe = vi.fn((cb) => {
    // Simulate WebSocket event for testing
    setTimeout(() => cb({ type: 'frontend_error', error: {
      id: 'new-1',
      created_at: new Date().toISOString(),
      message: 'Real-time error',
      name: 'RealtimeError',
      stack: 'stack',
      component_stack: 'component',
      url: '/realtime',
    }}), 0);
    return vi.fn(); // unsubscribe
  });
  
  beforeEach(() => {
    vi.clearAllMocks();
    (useWebSocketStore as unknown as vi.Mock).mockReturnValue({ subscribe: mockSubscribe });
  });

  it('displays error list with timestamp, name, message, url', async () => {
    mockGetFrontendErrors.mockResolvedValue({
      errors: [{
        id: 'err-1',
        created_at: '2026-12-08T10:30:00Z',
        message: 'Cannot read property x',
        name: 'TypeError',
        stack: 'stack',
        component_stack: 'component',
        url: 'https://app.example.com/page',
      }],
      total: 1,
      limit: 50,
      offset: 0,
      filters: { days: 7, error_name: null, url_contains: null },
    });
    
    render(<MonitoringPage />);
    screen.getByText('Frontend Errors').click();
    
    await waitFor(() => {
      expect(screen.getByText('TypeError')).toBeInTheDocument();
      expect(screen.getByText('Cannot read property x')).toBeInTheDocument();
      expect(screen.getByText('https://app.example.com/page')).toBeInTheDocument();
    });
  });

  it('expands row to show full stack and component stack', async () => {
    mockGetFrontendErrors.mockResolvedValue({
      errors: [{
        id: 'err-1',
        created_at: '2026-12-08T10:30:00Z',
        message: 'Error msg',
        name: 'Error',
        stack: 'Full stack trace here',
        component_stack: 'Full component stack here',
        url: '/page',
      }],
      total: 1,
      limit: 50,
      offset: 0,
      filters: { days: 7, error_name: null, url_contains: null },
    });
    
    render(<MonitoringPage />);
    screen.getByText('Frontend Errors').click();
    
    await waitFor(() => {
      // Click the row to expand
      const row = screen.getByText('Error msg').closest('tr');
      fireEvent.click(row);
    });
    
    await waitFor(() => {
      expect(screen.getByText('Full stack trace here')).toBeInTheDocument();
      expect(screen.getByText('Full component stack here')).toBeInTheDocument();
    });
  });

  it('filters by days, error_name, and url_contains', async () => {
    mockGetFrontendErrors.mockResolvedValue({ errors: [], total: 0, limit: 50, offset: 0, filters: { days: 1, error_name: 'TypeError', url_contains: 'dashboard' }});
    
    render(<MonitoringPage />);
    screen.getByText('Frontend Errors').click();
    
    // Change filters
    fireEvent.change(screen.getByDisplayValue('Last 24h'), { target: { value: '1' } });
    fireEvent.change(screen.getByPlaceholderText('Error name (e.g., TypeError)'), { target: { value: 'TypeError' } });
    fireEvent.change(screen.getByPlaceholderText('URL contains...'), { target: { value: 'dashboard' } });
    fireEvent.click(screen.getByText('Apply'));
    
    await waitFor(() => {
      expect(mockGetFrontendErrors).toHaveBeenCalledWith({
        days: 1,
        limit: 50,
        offset: 0,
        error_name: 'TypeError',
        url_contains: 'dashboard',
      });
    });
  });

  it('paginates with Previous/Next buttons', async () => {
    mockGetFrontendErrors
      .mockResolvedValueOnce({ errors: Array(50).fill({id:'1',created_at:'',message:'',name:'',stack:'',component_stack:'',url:''}), total: 120, limit: 50, offset: 0, filters: { days: 7, error_name: null, url_contains: null }})
      .mockResolvedValueOnce({ errors: Array(50).fill({id:'2',created_at:'',message:'',name:'',stack:'',component_stack:'',url:''}), total: 120, limit: 50, offset: 50, filters: { days: 7, error_name: null, url_contains: null }});
    
    render(<MonitoringPage />);
    screen.getByText('Frontend Errors').click();
    
    await waitFor(() => expect(screen.getByText('Showing 1–50 of 120')).toBeInTheDocument());
    
    fireEvent.click(screen.getByText('Next'));
    
    await waitFor(() => expect(screen.getByText('Showing 51–100 of 120')).toBeInTheDocument());
    
    fireEvent.click(screen.getByText('Previous'));
    
    await waitFor(() => expect(screen.getByText('Showing 1–50 of 120')).toBeInTheDocument());
  });

  it('shows empty state when no errors', async () => {
    mockGetFrontendErrors.mockResolvedValue({ errors: [], total: 0, limit: 50, offset: 0, filters: { days: 7, error_name: null, url_contains: null }});
    
    render(<MonitoringPage />);
    screen.getByText('Frontend Errors').click();
    
    await waitFor(() => {
      expect(screen.getByText('No frontend errors found')).toBeInTheDocument();
    });
  });

  it('prepends real-time WebSocket error to list', async () => {
    mockGetFrontendErrors.mockResolvedValue({
      errors: [{ id: 'old-1', created_at: '2026-12-08T10:00:00Z', message: 'Old', name: 'Error', stack: '', component_stack: '', url: '/' }],
      total: 1,
      limit: 50,
      offset: 0,
      filters: { days: 7, error_name: null, url_contains: null },
    });
    
    render(<MonitoringPage />);
    screen.getByText('Frontend Errors').click();
    
    await waitFor(() => expect(screen.getByText('Old')).toBeInTheDocument());
    
    // Wait for WebSocket event (simulated in mockSubscribe)
    await waitFor(() => {
      expect(screen.getByText('Real-time error')).toBeInTheDocument();
      // New error should be first
      const rows = screen.getAllByRole('row');
      expect(rows[1]).toHaveTextContent('Real-time error'); // First data row
    });
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx`
Expected: FAIL (component not implemented)

- [ ] **Step 3: Implement FrontendErrorsTab component in MonitoringPage.tsx**

```typescript
// frontend/src/pages/MonitoringPage.tsx
// Add imports at top
import { ChevronDown } from 'lucide-react';
import { useWebSocketStore } from '../stores/websocketStore';
import { FrontendError, FrontendErrorsResponse } from '../services/monitoring';

// Add component inside MonitoringPage.tsx (before or after the main component)

function FrontendErrorsTab() {
  const [errors, setErrors] = useState<FrontendError[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [filters, setFilters] = useState({
    days: 7,
    error_name: '',
    url_contains: '',
  });
  const [pagination, setPagination] = useState({ limit: 50, offset: 0 });

  const fetchErrors = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await monitoringService.getFrontendErrors({
        ...filters,
        ...pagination,
      });
      setErrors(data.errors);
      setTotal(data.total);
    } catch (err) {
      console.error('Failed to fetch frontend errors:', err);
    } finally {
      setIsLoading(false);
    }
  }, [filters, pagination]);

  // Initial fetch + refetch on filter/pagination change
  useEffect(() => { fetchErrors(); }, [fetchErrors]);

  // WebSocket real-time updates
  useEffect(() => {
    const unsubscribe = useWebSocketStore.getState().subscribe((msg: any) => {
      if (msg?.type === 'frontend_error' && msg.error) {
        setErrors(prev => [msg.error, ...prev].slice(0, pagination.limit));
        setTotal(prev => prev + 1);
      }
    });
    return unsubscribe;
  }, [pagination.limit]);

  return (
    <div className="space-y-4">
      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <select
          value={filters.days}
          onChange={e => setFilters(f => ({ ...f, days: Number(e.target.value) }))}
          className="text-sm border rounded-lg px-3 py-1.5"
        >
          <option value={1}>Last 24h</option>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
        </select>
        <input
          placeholder="Error name (e.g., TypeError)"
          value={filters.error_name}
          onChange={e => setFilters(f => ({ ...f, error_name: e.target.value }))}
          className="text-sm border rounded-lg px-3 py-1.5 flex-1 min-w-[200px]"
        />
        <input
          placeholder="URL contains..."
          value={filters.url_contains}
          onChange={e => setFilters(f => ({ ...f, url_contains: e.target.value }))}
          className="text-sm border rounded-lg px-3 py-1.5 flex-1 min-w-[200px]"
        />
        <button 
          onClick={fetchErrors} 
          disabled={isLoading}
          className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-sm disabled:opacity-50"
        >
          {isLoading ? 'Loading...' : 'Apply'}
        </button>
      </div>

      {/* Error Table */}
      <div className="bg-white dark:bg-[#0f1117] rounded-xl border border-gray-200 dark:border-[#1e2535] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200 dark:border-[#1e2535] text-left text-xs text-gray-600 dark:text-gray-400 bg-gray-50 dark:bg-[#161b27]/50">
                <th className="p-3">Time</th>
                <th className="p-3">Error</th>
                <th className="p-3">Message</th>
                <th className="p-3">URL</th>
                <th className="p-3 w-12"></th>
              </tr>
            </thead>
            <tbody>
              {errors.map(err => (
                <ErrorRow key={err.id} error={err} />
              ))}
              {errors.length === 0 && !isLoading && (
                <tr>
                  <td colSpan={5} className="text-center py-12 text-gray-600 dark:text-gray-400">
                    No frontend errors found
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {total > pagination.limit && (
          <div className="border-t border-gray-200 dark:border-[#1e2535] px-4 py-3 flex items-center justify-between">
            <span className="text-sm text-gray-600 dark:text-gray-400">
              Showing {pagination.offset + 1}–{Math.min(pagination.offset + pagination.limit, total)} of {total}
            </span>
            <div className="flex gap-2">
              <button
                onClick={() => setPagination(p => ({ ...p, offset: Math.max(0, p.offset - p.limit }))}
                disabled={pagination.offset === 0}
                className="px-3 py-1.5 rounded-lg text-sm border disabled:opacity-50"
              >
                Previous
              </button>
              <button
                onClick={() => setPagination(p => ({ ...p, offset: p.offset + p.limit }))}
                disabled={pagination.offset + pagination.limit >= total}
                className="px-3 py-1.5 rounded-lg text-sm border disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// Expandable row component
function ErrorRow({ error }: { error: FrontendError }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <>
      <tr
        onClick={() => setExpanded(!expanded)}
        className="border-b border-gray-100 dark:border-[#1e2535] hover:bg-gray-50 dark:hover:bg-gray-800/50 cursor-pointer"
      >
        <td className="p-3 text-xs text-gray-600 dark:text-gray-400 font-mono">
          {new Date(error.created_at).toLocaleString()}
        </td>
        <td className="p-3"><code className="text-sm">{error.name}</code></td>
        <td className="p-3 max-w-md truncate text-sm text-gray-900 dark:text-gray-100">
          {error.message}
        </td>
        <td className="p-3 max-w-xs truncate text-xs text-gray-600 dark:text-gray-400 font-mono">
          {error.url}
        </td>
        <td className="p-3 text-center">
          <ChevronDown className={`w-4 h-4 mx-auto transition-transform ${expanded ? 'rotate-180' : ''}`} />
        </td>
      </tr>
      {expanded && (
        <tr className="bg-gray-50 dark:bg-[#161b27]">
          <td colSpan={5} className="p-4 font-mono text-xs whitespace-pre-wrap text-gray-800 dark:text-gray-200">
            <div className="mb-2"><strong>Stack:</strong></div>
            <div className="mb-2">{error.stack || '(empty)'}</div>
            <div className="mt-2"><strong>Component Stack:</strong></div>
            <div>{error.component_stack || '(empty)'}</div>
          </td>
        </tr>
      )}
    </>
  );
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx`
Expected: All tests PASS

- [ ] **Step 5: Run all frontend tests**

Run: `cd frontend && npm test`
Expected: All tests PASS (no regressions)

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/MonitoringPage.tsx frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx
git commit -m "feat(frontend): implement FrontendErrorsTab with filters, pagination, expandable rows, real-time updates"
```

---

### Task 7: Integration verification and final checks

**Files:**
- All modified files from Tasks 1-6

**Interfaces:**
- Full pipeline: POST → AuditLog → WebSocket broadcast → GET → UI display

- [ ] **Step 1: Run full backend test suite**

Run: `cd backend && pytest -x`
Expected: All tests PASS

- [ ] **Step 2: Run full frontend test suite**

Run: `cd frontend && npm test`
Expected: All tests PASS

- [ ] **Step 3: Manual smoke test (start both servers)**

```bash
# Terminal 1: Backend
cd backend && uvicorn main:app --reload

# Terminal 2: Frontend  
cd frontend && npm run dev
```

- Navigate to `http://localhost:5173/monitoring`
- Click "Frontend Errors" tab
- Verify: Empty state or existing errors shown
- In browser console, trigger a frontend error:
  ```js
  // This should trigger errorReporting to POST to backend
  throw new Error('Test frontend error from console');
  ```
- Verify: Error appears in "Frontend Errors" tab within 1 second without refresh
- Click row to expand → verify full stack and component stack shown
- Test filters (days, error name, URL) and pagination

- [ ] **Step 4: Verify Operations tab count still works**

- Navigate to Operations tab
- Verify "Frontend Errors (24h)" count updates correctly

- [ ] **Step 5: Commit any final fixes**

```bash
git add -A
git commit -m "fix: any final adjustments from integration testing"
```

---

## Self-Review Checklist

| Spec Section | Covered by Task |
|--------------|-----------------|
| Backend GET endpoint with filters/pagination | Tasks 1, 2 |
| WebSocket broadcast on ingestion | Task 3 |
| Frontend service method + types | Task 4 |
| "Frontend Errors" tab in MonitoringPage | Task 5 |
| FrontendErrorsTab component (filters, table, pagination, expandable rows) | Task 6 |
| Real-time WebSocket updates | Task 6 |
| Backend integration tests | Tasks 1, 2, 3 |
| Frontend unit tests | Tasks 4, 5, 6 |
| Acceptance criteria verification | Task 7 |

**No placeholders found** — every step contains actual code, exact file paths, and exact commands.
**Type consistency verified** — `FrontendError`/`FrontendErrorsResponse` match between backend response and frontend types; WebSocket event type `frontend_error` consistent.
**Scope correct** — only implements 22.4.2 requirements.

---

**Plan complete and saved to `docs/superpowers/plans/2026-12-08-frontend-error-surface-verification.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**