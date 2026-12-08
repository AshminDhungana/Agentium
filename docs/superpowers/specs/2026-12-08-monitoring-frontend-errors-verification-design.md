---
title: "22.4.2 — MonitoringPage.tsx Error Surface Verification Design"
date: 2026-12-08
status: draft
author: Claude Code
tags: [monitoring, frontend-errors, verification, websocket]
---

# 22.4.2 — MonitoringPage.tsx Error Surface Verification Design

## Overview

This design specifies the implementation and verification of the frontend error display in `MonitoringPage.tsx`. The goal is to verify that the monitoring UI fetches and displays ingested frontend errors in real time, building on the ingestion pipeline completed in 22.4.1.

**Current state (22.4.1 complete):**
- Frontend `errorReporting.ts` posts errors to `POST /api/v1/monitoring/frontend/errors`
- Backend writes to `AuditLog` with `action="frontend_error"`
- Operations tab shows "Frontend Errors (24h)" count via aggregated metrics

**Missing (22.4.2):**
- No endpoint to fetch error details (message, stack, component stack, URL)
- No dedicated UI to display error details
- No real-time WebSocket updates when new errors arrive

---

## 1. Backend API

### 1.1 New Endpoint: `GET /api/v1/monitoring/frontend/errors`

**File:** `backend/api/routes/monitoring_routes.py`

```python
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
```

**Query Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | int | 7 | Look-back window (1–90) |
| `limit` | int | 50 | Max results per page (1–200) |
| `offset` | int | 0 | Pagination offset |
| `error_name` | string | — | Filter by error name (e.g., "TypeError") |
| `url_contains` | string | — | Filter by URL substring |

**Response (200):**
```json
{
  "errors": [
    {
      "id": "uuid",
      "created_at": "2026-12-08T10:30:00Z",
      "message": "Cannot read property 'x' of undefined",
      "name": "TypeError",
      "stack": "TypeError: Cannot read property 'x' of undefined\n    at Component.render...",
      "component_stack": "    in Component (at App.tsx:15)\n    in App",
      "url": "https://app.example.com/dashboard",
      "level": "WARNING",
      "category": "SYSTEM"
    }
  ],
  "total": 142,
  "limit": 50,
  "offset": 0,
  "filters": { "days": 7, "error_name": null, "url_contains": null }
}
```

**Implementation notes:**
- Query `AuditLog` where `action = 'frontend_error'`
- Extract error fields from `meta_data` JSON column
- Order by `created_at DESC`
- Apply filters in SQL for performance

---

### 1.2 WebSocket Broadcast on Error Ingestion

**File:** `backend/api/routes/monitoring_routes.py` — extend existing `report_frontend_error`

After committing the AuditLog entry, broadcast:

```python
from backend.api.routes.websocket import manager
import asyncio

payload = {
    "type": "frontend_error",
    "error": {
        "id": str(log_entry.id),
        "created_at": log_entry.created_at.isoformat(),
        "message": error_data.message,
        "name": error_data.name,
        "stack": error_data.stack,
        "component_stack": error_data.component_stack,
        "url": error_data.url
    },
    "timestamp": datetime.utcnow().isoformat()
}
try:
    loop = asyncio.get_running_loop()
    loop.create_task(manager.broadcast(payload))
except RuntimeError:
    pass
```

**Event type:** `frontend_error`
**Payload includes:** Full error details for immediate UI update

---

## 2. Frontend Implementation

### 2.1 Service Method

**File:** `frontend/src/services/monitoring.ts`

```typescript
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

// Add to monitoringService:
getFrontendErrors: async (params?: {
  days?: number;
  limit?: number;
  offset?: number;
  error_name?: string;
  url_contains?: string;
}): Promise<FrontendErrorsResponse> => {
  const searchParams = new URLSearchParams();
  if (params?.days) searchParams.append('days', String(params.days));
  if (params?.limit) searchParams.append('limit', String(params.limit));
  if (params?.offset) searchParams.append('offset', String(params.offset));
  if (params?.error_name) searchParams.append('error_name', params.error_name);
  if (params?.url_contains) searchParams.append('url_contains', params.url_contains);

  const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
  const response = await api.get<FrontendErrorsResponse>(
    `/api/v1/monitoring/frontend/errors${query}`
  );
  return response.data;
}
```

---

### 2.2 New Tab: "Frontend Errors"

**File:** `frontend/src/pages/MonitoringPage.tsx`

**Tab order:** Operations → **Frontend Errors** → SLA → Incidents → Chaos → Slow Queries

```typescript
type Tab = 'dashboard' | 'violations' | 'recovery' | 'operations' | 'frontend_errors' | 'sla' | 'incidents' | 'chaos' | 'slow_queries';
```

---

### 2.3 FrontendErrorsTab Component

**Location:** Inside `MonitoringPage.tsx` (or separate component file if large)

**Features:**
- **Filters**: Time range (1d/7d/30d), error name input, URL contains input
- **Table**: Timestamp, Error name, Message (truncated), URL (truncated), Expand chevron
- **Expandable rows**: Click row → shows full stack trace + component stack
- **Pagination**: Previous/Next with page numbers, respects `limit`/`offset`
- **Real-time**: WebSocket listener prepends new errors on `frontend_error` event

```typescript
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
        <button onClick={fetchErrors} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-sm">
          Apply
        </button>
        {isLoading && <LoadingSpinner size="sm" />}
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

// Expandable row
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

---

## 3. Data Flow

```
┌─────────────────┐     POST /frontend/errors     ┌──────────────────┐
│  Frontend       │ ─────────────────────────────► │  Backend         │
│  (errorReporting)│                                │  (monitoring_    │
└─────────────────┘                                │  routes.py)      │
                                                   └────────┬─────────┘
                                                            │
                                              ┌─────────────┴─────────────┐
                                              ▼                           ▼
                                    ┌─────────────────┐         ┌─────────────────┐
                                    │  AuditLog       │         │  WebSocket      │
                                    │  (persisted)    │         │  Broadcast      │
                                    └─────────────────┘         └────────┬────────┘
                                                                         │
                                                                         ▼
┌─────────────────┐     GET /frontend/errors      ┌──────────────────┐
│  Frontend       │ ◄───────────────────────────── │  Backend         │
│  (Monitoring    │                                │  (monitoring_    │
│   Page)         │                                │  routes.py)      │
└────────┬────────┘                                └──────────────────┘
         │
         │  WebSocket: frontend_error event
         ▼
┌─────────────────┐
│  Frontend       │
│  (Monitoring    │
│   Page)         │
└─────────────────┘
```

---

## 4. Verification Plan

### 4.1 Backend Integration Tests

**File:** `backend/tests/integration/test_frontend_errors_endpoint.py`

| Test | Description |
|------|-------------|
| `test_get_frontend_errors_happy_path` | POST error → GET list → verify all fields |
| `test_get_frontend_errors_filters_days` | `days=1` returns only recent errors |
| `test_get_frontend_errors_filters_error_name` | `error_name=TypeError` filters correctly |
| `test_get_frontend_errors_filters_url_contains` | `url_contains=dashboard` filters correctly |
| `test_get_frontend_errors_pagination` | `limit=5&offset=0` and `offset=5` work |
| `test_websocket_broadcast_on_error_ingestion` | WebSocket `frontend_error` event fires on POST |

### 4.2 Frontend Unit Tests

**File:** `frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx`

| Test | Description |
|------|-------------|
| Tab renders and fetches errors on mount |
| Filters (days, error_name, url_contains) update list |
| Pagination loads next/previous page |
| Row expansion shows full stack + component stack |
| Real-time WebSocket event prepends new error |
| Empty state displays correctly |

### 4.3 End-to-End Verification Checklist

- [ ] Backend: `GET /monitoring/frontend/errors` returns 200 with correct schema
- [ ] Backend: Filters (days, error_name, url_contains) work correctly
- [ ] Backend: Pagination (limit, offset) works correctly
- [ ] Backend: WebSocket `frontend_error` event broadcast on POST
- [ ] Frontend: "Frontend Errors" tab appears in MonitoringPage
- [ ] Frontend: Tab loads and displays error list on mount
- [ ] Frontend: Filters update the displayed list
- [ ] Frontend: Pagination navigates pages
- [ ] Frontend: Row expansion shows full stack + component stack
- [ ] Frontend: Real-time WebSocket updates prepend new errors
- [ ] Integration: Full pipeline POST → GET → UI display works

---

## 5. Implementation Order

1. **Backend**: Add `GET /monitoring/frontend/errors` endpoint
2. **Backend**: Add WebSocket broadcast in `POST /monitoring/frontend/errors`
3. **Backend**: Write integration tests
4. **Frontend**: Add `getFrontendErrors` to `monitoringService`
5. **Frontend**: Add "Frontend Errors" tab to `MonitoringPage.tsx`
6. **Frontend**: Implement `FrontendErrorsTab` component
7. **Frontend**: Add WebSocket listener for `frontend_error` events
8. **Frontend**: Write unit tests
9. **Verify**: Run full test suite, manual smoke test

---

## 6. Files to Modify

| File | Changes |
|------|---------|
| `backend/api/routes/monitoring_routes.py` | Add GET endpoint + WebSocket broadcast |
| `backend/tests/integration/test_frontend_errors_endpoint.py` | New integration test file |
| `frontend/src/services/monitoring.ts` | Add types + `getFrontendErrors` method |
| `frontend/src/pages/MonitoringPage.tsx` | Add tab + `FrontendErrorsTab` component |
| `frontend/src/pages/__tests__/MonitoringPage.frontendErrors.test.tsx` | New test file |

---

## 7. Acceptance Criteria

**22.4.2 is complete when:**
1. A user can navigate to Monitoring → Frontend Errors tab
2. The tab displays a paginated, filterable list of ingested frontend errors
3. Clicking an error row expands to show full stack trace and component stack
4. When a new frontend error occurs (anywhere in the app), it appears in the list within 1 second without page refresh
5. All backend and frontend tests pass
6. The existing "Frontend Errors (24h)" count in Operations tab continues to work