# Agent Step Logging Standardization (22.1.1)

**Date**: 2026-11-18
**Status**: Draft
**Related TODO**: Section 22 — Log & Audit Verification, Item 22.1.1

---

## 1. Current State Audit

### 1.1 `workflow_executor.py` — 6 non-compliant calls using `%` formatting

| Lines | Current Pattern | Missing Fields |
|-------|----------------|----------------|
| 129-133 | `%` formatting: `"Persisted plan for workflow %s (%d subtasks, execution_id=%s)"` | `step`, `status`, `workflow_id`, `subtask_count`, `execution_id` |
| 203-205 | `%` formatting: `"'%s' failed: %s"` | `step`, `status`, `intent`, `error` |
| 254-257 | `%` formatting: `"'%s' succeeded on retry %d/%d"` | `step`, `status`, `intent`, `attempt`, `max_retries` |
| 263-268 | `%` formatting: `"'%s' attempt %d failed (%s), retrying in %.1fs (%d retries left)"` | `step`, `status`, `intent`, `attempt`, `error`, `backoff`, `retries_left` |
| 360-363 | `%` formatting: `"Deferred '%s' enqueued in %ds (celery_id=%s)"` | `step`, `status`, `intent`, `delay`, `celery_task_id` |
| 394 | `%` formatting: `"Workflow %s → %s"` | `step`, `status`, `workflow_id`, `final_status` |

### 1.2 `task_executor.py` — ~50+ non-compliant calls using bare f-strings / `%` without extra kwargs

Key examples:

| Lines | Current Pattern | Missing Fields |
|-------|----------------|----------------|
| 614 | `logger.info("Running daily constitution review")` | `step`, `status` |
| 621 | `logger.info("Constitution review completed")` | `step`, `status` |
| 1402-1405 | `logger.info(f"Auto-escalated task {task.agentium_id} after {elapsed:.0f}s (limit: {timeout}s)")` | `step`, `status`, `task_id`, `elapsed_seconds`, `timeout_seconds` |
| 1531-1534 | `logger.warning(f"Crash detection: {result['detected']} crashed, {result['recovered']} recovered")` | `step`, `status`, `detected`, `recovered` |
| 1591-1592 | `logger.error(f"knowledge_consolidation failed: {e}")` | `step`, `status`, `error` |
| 1742-1746 | `logger.warning(f"SLA breach: {priority} priority at {data['compliance_pct']}% compliance ({data['breached']} breached)")` | `step`, `status`, `priority`, `compliance_pct`, `breached_count` |

### 1.3 `agent_orchestrator.py` — ✅ Mostly compliant

- Uses `StructuredLogger` with extra kwargs consistently
- Passes `task_id`, `agent_id`, `status`, `duration_ms` where appropriate
- Minor audit needed for `step` naming consistency with `timed_step` calls

---

## 2. Standardization Rules

Per `structured_logging.py` (`StructuredFormatter` and `log_structured`), every structured log entry **must** include these correlation fields when contextually available:

| Field | Source | Required For |
|-------|--------|--------------|
| `request_id` | `request_id_var` contextvar (auto-injected) | All calls — cross-service correlation |
| `step` | Explicit `step=` kwarg or `step_name_var` | **All calls** — operation identifier |
| `agent_id` | Explicit `agent_id=` kwarg or `agent_id_var` | Agent-related operations |
| `task_id` | Explicit `task_id=` kwarg or `task_id_var` | Task-related operations |
| `duration_ms` | Explicit `duration_ms=` kwarg | Completion/failure logs (auto-added by `timed_step`) |
| `status` | Explicit `status=` kwarg (`started`/`completed`/`failed`/`retrying`/`escalated`/`breach`/`scheduled`) | **All calls** — lifecycle state |
| `tokens` | Explicit `tokens=` kwarg | LLM/model calls |
| `workflow_id` | Explicit `workflow_id=` kwarg | Workflow operations |
| `intent` | Explicit `intent=` kwarg | Subtask/intent operations |

### 2.1 `step` Naming Convention

- Format: `{verb}_{noun}` — e.g., `execute_task`, `persist_plan`, `dispatch_child`, `check_health`, `enqueue_deferred`, `finalize_workflow`
- Must match `timed_step` context manager names where used
- Use lowercase with underscores

### 2.2 `status` Values

| Value | Meaning |
|-------|---------|
| `started` | Operation beginning (paired with `timed_step` entry) |
| `completed` | Operation finished successfully |
| `failed` | Operation errored |
| `retrying` | Retry attempt in progress |
| `escalated` | Auto-escalation triggered |
| `breach` | SLA/compliance breach detected |
| `scheduled` | Deferred task enqueued |

### 2.3 Implementation Pattern

```python
# Before (non-compliant)
logger.info("Persisted plan for workflow %s (%d subtasks)", workflow_id, count)

# After (compliant)
logger.info(
    "Persisted plan for workflow",
    workflow_id=workflow_id,
    subtask_count=count,
    step="persist_plan",
    status="completed"
)
```

**Special Note:** `request_id`, `agent_id`, `task_id`, `session_id` are **auto-injected** from contextvars if set — no need to pass explicitly when `structured_log_context` or `timed_step` is active. Pass explicitly only when context may not be set.

---

## 3. File-by-File Fix Plan

### 3.1 `workflow_executor.py` — Convert 6 `%` formatting calls

| Lines | Current | Fixed |
|-------|---------|-------|
| 129-133 | `logger.info("[WorkflowExecutor] Persisted plan for workflow %s (%d subtasks, execution_id=%s)", plan.workflow_id, len(plan.subtasks), execution.id)` | `logger.info("Persisted plan for workflow", workflow_id=plan.workflow_id, subtask_count=len(plan.subtasks), execution_id=execution.id, step="persist_plan", status="completed")` |
| 203-205 | `logger.error("[WorkflowExecutor] '%s' failed: %s", st.intent, result)` | `logger.error("Subtask failed", intent=st.intent, error=str(result), step="execute_subtask", status="failed")` |
| 254-257 | `logger.info("[WorkflowExecutor] '%s' succeeded on retry %d/%d", spec.intent, attempt, spec.max_retries)` | `logger.info("Subtask succeeded on retry", intent=spec.intent, attempt=attempt, max_retries=spec.max_retries, step="execute_subtask_retry", status="completed")` |
| 263-268 | `logger.warning("[WorkflowExecutor] '%s' attempt %d failed (%s), retrying in %.1fs (%d retries left)", spec.intent, attempt+1, exc, backoff, attempts-attempt-1)` | `logger.warning("Subtask attempt failed, retrying", intent=spec.intent, attempt=attempt+1, error=str(exc), backoff_seconds=backoff, retries_left=attempts-attempt-1, step="execute_subtask_retry", status="retrying")` |
| 360-363 | `logger.info("[WorkflowExecutor] Deferred '%s' enqueued in %ds (celery_id=%s)", spec.intent, delay, async_result.id)` | `logger.info("Deferred subtask enqueued", intent=spec.intent, delay_seconds=delay, celery_task_id=async_result.id, step="enqueue_deferred", status="scheduled")` |
| 394 | `logger.info("[WorkflowExecutor] Workflow %s → %s", workflow_id, status)` | `logger.info("Workflow finalized", workflow_id=workflow_id, final_status=status, step="finalize_workflow", status="completed")` |

**Rule**: Replace `%` formatting → keyword args; add `step`, `status`, and all interpolated vars as kwargs.

### 3.2 `task_executor.py` — Add extra kwargs to ~50 bare f-strings

**Pattern**: `logger.level(f"Message {var}")` → `logger.level("Message", var=var, step="...", status="...", ...)`

**Key transformations**:

| Lines | Current | Fixed |
|-------|---------|-------|
| 614 | `logger.info("Running daily constitution review")` | `logger.info("Daily constitution review started", step="daily_constitution_review", status="started")` |
| 621 | `logger.info("Constitution review completed")` | `logger.info("Daily constitution review completed", step="daily_constitution_review", status="completed")` |
| 1402-1405 | `logger.info(f"Auto-escalated task {task.agentium_id} after {elapsed:.0f}s (limit: {timeout}s)")` | `logger.info("Task auto-escalated", task_id=task.agentium_id, elapsed_seconds=elapsed, timeout_seconds=timeout, step="check_escalation_timeouts", status="escalated")` |
| 1531-1534 | `logger.warning(f"Crash detection: {result['detected']} crashed, {result['recovered']} recovered")` | `logger.warning("Crash detection completed", detected=result['detected'], recovered=result['recovered'], step="detect_crashed_agents", status="completed")` |
| 1591-1592 | `logger.error(f"knowledge_consolidation failed: {e}")` | `logger.error("Knowledge consolidation failed", error=str(e), step="knowledge_consolidation", status="failed")` |
| 1742-1746 | `logger.warning(f"SLA breach: {priority} priority at {data['compliance_pct']}% compliance ({data['breached']} breached)")` | `logger.warning("SLA breach detected", priority=priority, compliance_pct=data['compliance_pct'], breached_count=data['breached'], step="sla_monitor", status="breach")` |

**Full list**: All ~50 calls in `task_executor.py` follow this pattern — add `step`, `status`, and every interpolated variable as a keyword argument.

### 3.3 `agent_orchestrator.py` — Verification Pass Only

- Audit ~40 logger calls for `step`/`status` consistency with `timed_step` names
- Ensure `duration_ms` present on completion logs (handled by `timed_step`)
- No code changes expected unless inconsistencies found

### 3.4 `@structured_task` Decorator Audit (Scope: TODO 22.1.1)

Per `structured_logging.py:293-359`, the decorator already:
- Sets `request_id`, `task_id`, `agent_id` via `structured_log_context`
- Logs `step=func.__name__`, `status="started"/"completed"/"failed"`
- Logs `duration_ms` on completion/failure

**Verify**: All Celery tasks using `@structured_task` produce compliant logs. No changes needed unless gaps found.

---

## 4. Validation Strategy

### 4.1 Manual Verification (Development Loop)

Run each modified component; capture stdout → verify JSON structure:

```json
{
  "timestamp": "2026-11-18T14:32:15.123Z",
  "level": "INFO",
  "logger": "backend.services.workflow_executor",
  "message": "Persisted plan for workflow",
  "request_id": "abc12345",
  "step": "persist_plan",
  "status": "completed",
  "workflow_id": "wf_7f9a2b1c",
  "subtask_count": 5,
  "execution_id": "exec_3d8e4f1a"
}
```

**Checklist per file**:
- [ ] `workflow_executor.py` — All 6 fixed calls emit `step`, `status`, `workflow_id`, `intent`
- [ ] `task_executor.py` — All ~50 fixed calls emit `step`, `status`, `task_id`/`agent_id` where applicable
- [ ] `agent_orchestrator.py` — Spot-check 10 calls for `step`/`status` consistency

### 4.2 Automated Compliance Test (New)

Add `tests/unit/test_structured_logging_compliance.py`:

```python
import logging
from backend.services.structured_logging import StructuredFormatter, get_structured_logger

def test_workflow_executor_logging_fields():
    """Verify all converted calls emit required fields."""
    logger = get_structured_logger("test.workflow_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.addHandler(handler)
    logger.logger.setLevel(logging.INFO)
    
    # Trigger each log call (import and call the methods)
    # Assert JSON output contains: step, status, workflow_id, intent
    ...

def test_task_executor_logging_fields():
    """Verify fixed calls emit required fields."""
    ...

def test_agent_orchestrator_logging_audit():
    """Spot-check compliance."""
    ...

def test_structured_formatter_requires_step_status():
    """Formatter-level: any log missing step/status → test fails."""
    formatter = StructuredFormatter()
    record = logging.LogRecord(
        name="test", level=logging.INFO, pathname="", lineno=0,
        msg="Test message", args=(), exc_info=None
    )
    # No step/status in extra
    output = formatter.format(record)
    # Should still work but log warning? Or we enforce via test assertion?
    ...
```

**Enforcement**: CI gate — any logger call missing `step` or `status` fails the test.

### 4.3 Integration Test Compatibility

Existing test `tests/unit/test_structured_logging_21_4.py` validates:
- Correlation ID propagation (HTTP → Celery → WebSocket)
- `request_id` auto-injection via contextvars
- `timed_step` duration logging

**Verify**: All existing tests still pass after changes.

### 4.4 Log Sampling in CI

Add a CI step that:
1. Runs the test suite with structured logging enabled
2. Samples 100 log lines from stdout
3. Asserts 100% have `step` and `status` fields
4. Fails if any line lacks required fields

---

## 5. Testing Additions

### 5.1 New Unit Tests

| Test File | Purpose | Coverage |
|-----------|---------|----------|
| `tests/unit/test_workflow_executor_logging.py` | Verify all 6 converted calls | `step`, `status`, `workflow_id`, `intent`, `attempt`, `delay_seconds`, `celery_task_id` |
| `tests/unit/test_task_executor_logging.py` | Verify ~50 fixed calls | `step`, `status`, `task_id`, `agent_id`, `elapsed_seconds`, `compliance_pct`, `detected`, `recovered` |
| `tests/unit/test_agent_orchestrator_logging_audit.py` | Spot-check 10 calls | `step`/`status` consistency with `timed_step` names |
| `tests/unit/test_structured_formatter_compliance.py` | Formatter-level enforcement | Any log missing `step`/`status` → test fails |

### 5.2 Test Implementation Pattern

```python
# tests/unit/test_workflow_executor_logging.py
import json
import logging
from backend.services.workflow_executor import WorkflowExecutor
from backend.services.structured_logging import StructuredFormatter, get_structured_logger

def test_workflow_executor_logs_have_required_fields(capfd):
    """All workflow_executor log calls must include step and status."""
    # Setup structured logging capture
    logger = get_structured_logger("backend.services.workflow_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False
    
    # Execute workflow (or mock the methods that log)
    executor = WorkflowExecutor()
    # ... trigger the 6 log calls ...
    
    # Capture and parse output
    captured = capfd.readouterr().out
    for line in captured.strip().split('\n'):
        if line:
            log_entry = json.loads(line)
            assert "step" in log_entry, f"Missing 'step' in: {line}"
            assert "status" in log_entry, f"Missing 'status' in: {line}"
            assert log_entry["step"] in EXPECTED_STEPS
            assert log_entry["status"] in ["started", "completed", "failed", "retrying", "scheduled"]
```

### 5.3 Test Data Requirements

- Use existing test fixtures (mock workflows, tasks, agents)
- No new database fixtures needed — leverage existing `seeded_db` pattern
- Mock external calls (`workflow_tools.execute`, Celery `apply_async`)

### 5.4 CI Integration

Add to `.github/workflows/ci.yml`:
```yaml
- name: Run logging compliance tests
  run: |
    pytest tests/unit/test_*_logging*.py -v
    pytest tests/unit/test_structured_formatter_compliance.py -v
```

### 5.5 Backward Compatibility

- **No breaking changes** — only adding fields to log output
- Existing log parsers (if any) will see additional keys, not lose existing ones
- `StructuredFormatter` already includes all `extra` fields — no formatter changes needed

---

## 6. Implementation Approach

**Selected: Option A — Targeted Fix on explicit logger calls + decorator audit**

- Fix the ~60 non-compliant logger calls directly
- Verify `@structured_task` decorator compliance
- No architectural changes to `structured_logging.py`
- Minimal risk, maximum compliance coverage

---

## 7. Scope Boundaries

**In Scope**:
- All explicit `logger.*` calls in `workflow_executor.py`, `task_executor.py`, `agent_orchestrator.py`
- `@structured_task` decorator behavior verification
- New unit tests for compliance enforcement

**Out of Scope**:
- Other service files (handled in 22.1.2)
- Log aggregation / visualization changes
- PII redaction changes (already implemented in `StructuredFormatter`)
- Formatter changes (already compliant)

---

## 8. Acceptance Criteria

1. All logger calls in the three target files emit `step` and `status` fields
2. All interpolated variables appear as structured JSON keys (not embedded in message string)
3. `request_id`, `agent_id`, `task_id`, `workflow_id` propagate correctly via contextvars
4. New unit tests pass in CI
5. Existing tests in `test_structured_logging_21_4.py` continue to pass
5. No regression in log output format (valid JSON, no PII leakage)