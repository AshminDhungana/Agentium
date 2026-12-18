# Section 19: Security & Safety

> **Owner**: @security | **Sprint**: 19.x | **Status**: 🟡 Partial (85% done)
> **Depends on**: Sections 2 (Auth), 3 (Database), 4 (API Gateway), 6 (Agent System), 8 (Tool System), 17 (MCP)
> **Blocks**: 21 (Production Readiness)

---

## Progress Dashboard

| Subsection | Total | Done | In Progress | Ready | Blocked | % Complete |
|------------|-------|------|-------------|-------|---------|------------|
| 19.1 Constitutional Guard & Ethos Enforcement | 4 | 4 | 0 | 0 | 0 | 100% |
| 19.2 Prompt Injection Resistance | 4 | 4 | 0 | 0 | 0 | 100% |
| 19.3 PII Scrubbing & Session Isolation | 4 | 4 | 0 | 0 | 0 | 100% |
| 19.4 Agent Tiering & Access Control | 3 | 0 | 0 | 3 | 0 | 0% |
| 19.5 Input Validation & Sanitization | 4 | 0 | 0 | 4 | 0 | 0% |
| 19.6 Execution Safety | 4 | 4 | 0 | 0 | 0 | 100% |
| 19.7 Uncertainty Detection | 3 | 3 | 0 | 0 | 0 | 100% |
| **TOTAL** | **26** | **22** | **0** | **7** | **0** | **85%** |

> **Note**: Subsections 19.1–19.3, 19.6–19.7 complete per original TODO.md and Production Readiness 21.2 verification. Only 19.4 and 19.5 remain.

---

## 19.1 — Constitutional Guard & Ethos Enforcement (✅ COMPLETE)

> **Verified**: 21.2.1 — All 8 test suites passing (66 tests passed, 1 skipped)

| Task ID | Title | Priority | Effort | Status |
|---------|-------|----------|--------|--------|
| 19.1.1 | Constitutional guardrails block prohibited actions | P0 | L | done |
| 19.1.2 | Ethos enforcement adapts agent behavior | P0 | M | done |
| 19.1.3 | Amendment service correctly modifies active rules | P0 | M | done |
| 19.1.4 | Constitution persona guides communication style | P1 | S | done |

---

## 19.2 — Prompt Injection Resistance (✅ COMPLETE)

> **Verified**: 21.2.2 — 36 unit/integration tests passing, 7 injection categories covered

| Task ID | Title | Priority | Effort | Status |
|---------|-------|----------|--------|--------|
| 19.2.1 | User-uploaded documents sanitized | P0 | M | done |
| 19.2.2 | External search results sanitized | P0 | M | done |
| 19.2.3 | Tool output injection prevented | P0 | M | done |
| 19.2.4 | System prompt cannot be overridden by user input | P0 | L | done |

---

## 19.3 — PII Scrubbing & Session Isolation (✅ COMPLETE)

> **Verified**: 21.2.3 — 40 tests passing, 9 PII types, 5 redaction modes, zero cross-session leaks

| Task ID | Title | Priority | Effort | Status |
|---------|-------|----------|--------|--------|
| 19.3.1 | PII detection identifies names, emails, phones, SSNs | P0 | M | done |
| 19.3.2 | PII redacted from agent responses and logs | P0 | M | done |
| 19.3.3 | User session data isolated (no cross-session leakage) | P0 | M | done |
| 19.3.4 | Credential data never logged in plain text | P0 | S | done |

---

## 19.4 — Agent Tiering & Access Control (🟡 INCOMPLETE)

> **Priority**: P0 | **Effort**: L | **Sprint**: 19.4 | **Owner**: @security, @backend
> **Depends on**: 6.1 (Agent CRUD), 8.1 (Tool Registry), 2.4 (RBAC)
> **Blocks**: 21.2.4 (Production Readiness)

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 19.4.1 Tier-based permissions enforced (tools, actions per agent tier) | P0 | L | ready | 6.1, 8.1 | 21.2.4 | `tool_registry.py` tier checks; delegation TTL expiry |
| 19.4.2 Task agents cannot escalate to council without proper flow | P0 | M | ready | 6.2, 10.2 | 21.2.4 | Escalation path validation in `task_executor.py` |
| 19.4.3 RBAC roles map correctly to API endpoint access | P0 | M | ready | 2.4, 4.3 | 21.2.4 | Endpoint-level permission matrix |

---

## 19.5 — Input Validation & Sanitization (🟡 INCOMPLETE)

> **Priority**: P0 | **Effort**: M | **Sprint**: 19.5 | **Owner**: @security, @backend
> **Depends on**: 4.3 (Middleware Stack), 3.1 (Database Init), 8.4 (Tool Execution Safety), 1.4 (MinIO)
> **Blocks**: 21.2 (Production Readiness Safety)

| Task | Priority | Effort | Status | Depends On | Blocks | Notes |
|------|----------|--------|--------|------------|--------|-------|
| 19.5.1 `InputSanitizationMiddleware` strips XSS payloads | P0 | M | ready | 4.3 | 21.2.2 | Verify middleware order; test bypasses |
| 19.5.2 SQL injection attempts are blocked | P0 | M | ready | 3.1, 4.3 | 21.2.2 | Parameterized queries only; no raw SQL |
| 19.5.3 Path traversal in file operations is prevented | P0 | M | ready | 8.4, 1.4 | 21.2.2 | Workspace path resolution; symlink checks |
| 19.5.4 `PayloadSizeLimitMiddleware` rejects oversized requests | P0 | S | ready | 4.3 | 21.2.2 | Configurable limit; 413 response |

---

## 19.6 — Execution Safety (✅ COMPLETE)

> **Verified**: 8.4.1–8.4.4, 21.2.4 — All tests passing

| Task ID | Title | Priority | Effort | Status |
|---------|-------|----------|--------|--------|
| 19.6.1 | `execution_guard.py` blocks dangerous shell commands | P0 | M | done |
| 19.6.2 | Code execution runs in sandboxed environment | P0 | L | done |
| 19.6.3 | File system access restricted to workspace | P0 | M | done |
| 19.6.4 | Network access from sandboxed code is controlled | P0 | M | done |

---

## 19.7 — Uncertainty Detection (✅ COMPLETE)

> **Verified**: 9.4, 21.1.5 — 6 triggers, Task→Lead→Council→Head→Sovereign escalation, MAX_CLARIFICATION_ROUNDS=2

| Task ID | Title | Priority | Effort | Status |
|---------|-------|----------|--------|--------|
| 19.7.1 | `uncertainty_detector.py` identifies low-confidence responses | P0 | M | done |
| 19.7.2 | Agent requests clarification instead of hallucinating | P0 | M | done |
| 19.7.3 | `response_validator.py` checks output against schema | P0 | M | done |

---

## Sprint Plan Summary

| Sprint | Focus | Key Deliverables | Est. Effort |
|--------|-------|------------------|-------------|
| 19.4 | Agent Tiering & Access Control | Tier permissions, escalation flow, RBAC mapping | 3 tasks |
| 19.5 | Input Validation & Sanitization | XSS, SQLi, path traversal, payload limits | 4 tasks |

**Total: 7 tasks across 2 sprints** (all P0, critical for Production Readiness 21.2)

---

## Cross-Section Dependencies

```mermaid
graph TD
    S2[Section 2: Auth] --> S19.4
    S3[Section 3: Database] --> S19.5
    S4[Section 4: API Gateway] --> S19.4 & S19.5
    S6[Section 6: Agent System] --> S19.4
    S8[Section 8: Tool System] --> S19.4 & S19.5
    S17[Section 17: MCP] --> S19.4
    
    S19.4 --> S21.2[Section 21.2: Production Safety]
    S19.5 --> S21.2
```

---

## Machine-Readable Tasks (for TODOV2-index.json)

```json
{
  "section": "19",
  "tasks": [
    {"id": "19.4.1", "section": "19.4", "title": "Tier-based permissions enforced (tools, actions per agent tier)", "priority": "P0", "effort": "L", "status": "ready", "depends_on": ["6.1", "8.1"], "blocks": ["21.2.4"], "owner": "@security", "sprint": "19.4"},
    {"id": "19.4.2", "section": "19.4", "title": "Task agents cannot escalate to council without proper flow", "priority": "P0", "effort": "M", "status": "ready", "depends_on": ["6.2", "10.2"], "blocks": ["21.2.4"], "owner": "@security", "sprint": "19.4"},
    {"id": "19.4.3", "section": "19.4", "title": "RBAC roles map correctly to API endpoint access", "priority": "P0", "effort": "M", "status": "ready", "depends_on": ["2.4", "4.3"], "blocks": ["21.2.4"], "owner": "@security", "sprint": "19.4"},
    {"id": "19.5.1", "section": "19.5", "title": "InputSanitizationMiddleware strips XSS payloads", "priority": "P0", "effort": "M", "status": "ready", "depends_on": ["4.3"], "blocks": ["21.2.2"], "owner": "@security", "sprint": "19.5"},
    {"id": "19.5.2", "section": "19.5", "title": "SQL injection attempts are blocked", "priority": "P0", "effort": "M", "status": "ready", "depends_on": ["3.1", "4.3"], "blocks": ["21.2.2"], "owner": "@security", "sprint": "19.5"},
    {"id": "19.5.3", "section": "19.5", "title": "Path traversal in file operations is prevented", "priority": "P0", "effort": "M", "status": "ready", "depends_on": ["8.4", "1.4"], "blocks": ["21.2.2"], "owner": "@security", "sprint": "19.5"},
    {"id": "19.5.4", "section": "19.5", "title": "PayloadSizeLimitMiddleware rejects oversized requests", "priority": "P0", "effort": "S", "status": "ready", "depends_on": ["4.3"], "blocks": ["21.2.2"], "owner": "@security", "sprint": "19.5"}
  ]
}
```