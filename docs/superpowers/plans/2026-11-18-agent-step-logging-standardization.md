# Agent Step Logging Standardization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Standardize all logger calls in `workflow_executor.py`, `task_executor.py`, and `agent_orchestrator.py` to emit structured JSON with required correlation fields (`step`, `status`, `request_id`, `task_id`, `agent_id`, `workflow_id`, `duration_ms`) per `structured_logging.py` Section 14.6.

**Architecture:** Targeted fixes on ~60 explicit logger calls across 3 files. No changes to `structured_logging.py` formatter or decorator. Add 4 new unit tests for compliance enforcement. Verify existing integration tests still pass.

**Tech Stack:** Python 3.11+, `logging` module, `contextvars` for correlation IDs, pytest for testing, Celery for task decorators.

## Global Constraints

- All logger calls MUST include `step` and `status` fields (required by `StructuredFormatter`)
- `request_id`, `agent_id`, `task_id`, `session_id` auto-injected from contextvars when `structured_log_context` or `timed_step` active
- `step` naming: `{verb}_{noun}` lowercase with underscores (e.g., `persist_plan`, `execute_subtask`)
- `status` values: `started` | `completed` | `failed` | `retrying` | `escalated` | `breach` | `scheduled`
- No breaking changes to log output format — only adding structured fields
- Existing tests in `test_structured_logging_21_4.py` must continue to pass
- All new tests must pass in CI before merge

---

### Task 1: Fix workflow_executor.py — 6 logger calls

**Files:**
- Modify: `backend/services/workflow_executor.py:129-133,203-205,254-257,263-268,360-363,394`
- Test: `tests/unit/test_workflow_executor_logging.py`

**Interfaces:**
- Consumes: `StructuredLogger` from `backend.services.structured_logging`
- Produces: Compliant log calls with `step`, `status`, and all interpolated variables as kwargs

- [ ] **Step 1.1: Write failing test for workflow_executor logging compliance**

```python
# tests/unit/test_workflow_executor_logging.py
import json
import logging
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.workflow_executor import WorkflowExecutor
from backend.services.structured_logging import StructuredFormatter, get_structured_logger
from backend.services.workflow_planner import WorkflowPlan, SubTaskSpec


EXPECTED_STEPS = {
    "persist_plan",
    "execute_subtask",
    "execute_subtask_retry",
    "enqueue_deferred",
    "finalize_workflow",
}


def test_workflow_executor_logs_have_required_fields(capfd):
    """All workflow_executor log calls must include step and status."""
    # Setup structured logging capture
    logger = get_structured_logger("backend.services.workflow_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    # Create mock plan
    plan = WorkflowPlan(
        workflow_id="wf_test_123",
        original_message="Test workflow",
        subtasks=[
            SubTaskSpec(
                step_index=0,
                intent="test_intent",
                params={},
                depends_on=[],
                max_retries=1,
                schedule_offset_days=0,
            )
        ],
    )

    # Mock dependencies
    with patch("backend.services.workflow_executor.workflow_tools.execute", new_callable=AsyncMock) as mock_execute, \
         patch("backend.services.workflow_executor.execute_deferred_subtask.apply_async") as mock_apply_async, \
         patch("backend.services.workflow_executor.get_db_context") as mock_db_context:

        mock_execute.return_value = {"result": "ok"}
        mock_apply_async.return_value = MagicMock(id="celery_task_123")

        mock_db = MagicMock()
        mock_db.query.return_value.filter_by.return_value.first.return_value = MagicMock(id="exec_123")
        mock_db_context.return_value.__enter__.return_value = mock_db
        mock_db_context.return_value.__exit__.return_value = None

        # Execute
        executor = WorkflowExecutor()
        import asyncio
        asyncio.run(executor.execute(plan, created_by="test_user"))

    # Capture and parse output
    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    # Verify each log entry
    steps_seen = set()
    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry, f"Missing 'step' in: {line}"
        assert "status" in log_entry, f"Missing 'status' in: {line}"
        assert log_entry["step"] in EXPECTED_STEPS, f"Unexpected step: {log_entry['step']}"
        assert log_entry["status"] in ["started", "completed", "failed", "retrying", "scheduled"]
        steps_seen.add(log_entry["step"])

    # Verify all expected steps were logged
    assert steps_seen == EXPECTED_STEPS, f"Missing steps: {EXPECTED_STEPS - steps_seen}"
```

- [ ] **Step 1.2: Run test to verify it fails**

Run: `pytest tests/unit/test_workflow_executor_logging.py::test_workflow_executor_logs_have_required_fields -v`
Expected: FAIL — log entries missing `step` and `status` fields

- [ ] **Step 1.3: Fix logger call at lines 129-133 (persist_plan)**

```python
# BEFORE (lines 129-133):
logger.info(
    "[WorkflowExecutor] Persisted plan for workflow %s "
    "(%d subtasks, execution_id=%s)",
    plan.workflow_id, len(plan.subtasks), execution.id,
)

# AFTER:
logger.info(
    "Persisted plan for workflow",
    workflow_id=plan.workflow_id,
    subtask_count=len(plan.subtasks),
    execution_id=execution.id,
    step="persist_plan",
    status="completed",
)
```

- [ ] **Step 1.4: Fix logger call at lines 203-205 (execute_subtask failed)**

```python
# BEFORE (lines 203-205):
logger.error(
    "[WorkflowExecutor] '%s' failed: %s", st.intent, result
)

# AFTER:
logger.error(
    "Subtask failed",
    intent=st.intent,
    error=str(result),
    step="execute_subtask",
    status="failed",
)
```

- [ ] **Step 1.5: Fix logger call at lines 254-257 (execute_subtask_retry success)**

```python
# BEFORE (lines 254-257):
logger.info(
    "[WorkflowExecutor] '%s' succeeded on retry %d/%d",
    spec.intent, attempt, spec.max_retries,
)

# AFTER:
logger.info(
    "Subtask succeeded on retry",
    intent=spec.intent,
    attempt=attempt,
    max_retries=spec.max_retries,
    step="execute_subtask_retry",
    status="completed",
)
```

- [ ] **Step 1.6: Fix logger call at lines 263-268 (execute_subtask_retry retrying)**

```python
# BEFORE (lines 263-268):
logger.warning(
    "[WorkflowExecutor] '%s' attempt %d failed (%s), "
    "retrying in %.1fs (%d retries left)",
    spec.intent, attempt + 1, exc, backoff,
    attempts - attempt - 1,
)

# AFTER:
logger.warning(
    "Subtask attempt failed, retrying",
    intent=spec.intent,
    attempt=attempt + 1,
    error=str(exc),
    backoff_seconds=backoff,
    retries_left=attempts - attempt - 1,
    step="execute_subtask_retry",
    status="retrying",
)
```

- [ ] **Step 1.7: Fix logger call at lines 360-363 (enqueue_deferred)**

```python
# BEFORE (lines 360-363):
logger.info(
    "[WorkflowExecutor] Deferred '%s' enqueued in %ds (celery_id=%s)",
    spec.intent, delay, async_result.id,
)

# AFTER:
logger.info(
    "Deferred subtask enqueued",
    intent=spec.intent,
    delay_seconds=delay,
    celery_task_id=async_result.id,
    step="enqueue_deferred",
    status="scheduled",
)
```

- [ ] **Step 1.8: Fix logger call at line 394 (finalize_workflow)**

```python
# BEFORE (line 394):
logger.info("[WorkflowExecutor] Workflow %s → %s", workflow_id, status)

# AFTER:
logger.info(
    "Workflow finalized",
    workflow_id=workflow_id,
    final_status=status,
    step="finalize_workflow",
    status="completed",
)
```

- [ ] **Step 1.9: Run test to verify it passes**

Run: `pytest tests/unit/test_workflow_executor_logging.py::test_workflow_executor_logs_have_required_fields -v`
Expected: PASS — all 6 log calls emit `step` and `status`

- [ ] **Step 1.10: Commit**

```bash
git add backend/services/workflow_executor.py tests/unit/test_workflow_executor_logging.py
git commit -m "fix(workflow_executor): standardize 6 logger calls with step/status fields"
```

---

### Task 2: Fix task_executor.py — ~50 logger calls (Batch 1: Lines 614-621)

**Files:**
- Modify: `backend/services/tasks/task_executor.py:614,621`
- Test: `tests/unit/test_task_executor_logging.py`

**Interfaces:**
- Consumes: `StructuredLogger` from `backend.services.structured_logging`
- Produces: Compliant log calls with `step`, `status`, and all interpolated variables as kwargs

- [ ] **Step 2.1: Write failing test for task_executor logging compliance (Batch 1)**

```python
# tests/unit/test_task_executor_logging.py (Batch 1: constitution review)
import json
import logging
import pytest
from unittest.mock import MagicMock, patch

from backend.services.tasks.task_executor import TaskExecutor
from backend.services.structured_logging import StructuredFormatter, get_structured_logger


def test_task_executor_constitution_review_logging(capfd):
    """Constitution review log calls must include step and status."""
    logger = get_structured_logger("backend.services.tasks.task_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    executor = TaskExecutor()

    with patch.object(executor, "_run_constitution_review", return_value=None) as mock_review:
        executor.run_daily_constitution_review()

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    steps_seen = set()
    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry, f"Missing 'step' in: {line}"
        assert "status" in log_entry, f"Missing 'status' in: {line}"
        assert log_entry["step"] == "daily_constitution_review"
        assert log_entry["status"] in ["started", "completed"]
        steps_seen.add(log_entry["status"])

    assert steps_seen == {"started", "completed"}
```

- [ ] **Step 2.2: Run test to verify it fails**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_constitution_review_logging -v`
Expected: FAIL

- [ ] **Step 2.3: Fix logger call at line 614 (constitution review start)**

```python
# BEFORE (line 614):
logger.info("Running daily constitution review")

# AFTER:
logger.info(
    "Daily constitution review started",
    step="daily_constitution_review",
    status="started",
)
```

- [ ] **Step 2.4: Fix logger call at line 621 (constitution review complete)**

```python
# BEFORE (line 621):
logger.info("Constitution review completed")

# AFTER:
logger.info(
    "Daily constitution review completed",
    step="daily_constitution_review",
    status="completed",
)
```

- [ ] **Step 2.5: Run test to verify it passes**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_constitution_review_logging -v`
Expected: PASS

- [ ] **Step 2.6: Commit**

```bash
git add backend/services/tasks/task_executor.py tests/unit/test_task_executor_logging.py
git commit -m "fix(task_executor): standardize constitution review logger calls (Batch 1)"
```

---

### Task 3: Fix task_executor.py — ~50 logger calls (Batch 2: Escalation timeout lines 1402-1405)

**Files:**
- Modify: `backend/services/tasks/task_executor.py:1402-1405`
- Test: `tests/unit/test_task_executor_logging.py` (add test)

- [ ] **Step 3.1: Add test for escalation timeout logging**

```python
# In tests/unit/test_task_executor_logging.py
def test_task_executor_escalation_timeout_logging(capfd):
    """Auto-escalation log calls must include step, status, task_id, elapsed, timeout."""
    logger = get_structured_logger("backend.services.tasks.task_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    executor = TaskExecutor()

    # Create mock task with escalation timeout
    mock_task = MagicMock()
    mock_task.agentium_id = "task_123"
    mock_task.escalation_timeout_seconds = 300

    with patch.object(executor, "_get_escalation_candidates", return_value=[mock_task]), \
         patch.object(executor, "_escalate_task") as mock_escalate, \
         patch("backend.services.tasks.task_executor.time.time", side_effect=[1000, 1450]):  # 450s elapsed

        executor.check_escalation_timeouts()

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry
        assert "status" in log_entry
        if log_entry["step"] == "check_escalation_timeouts":
            assert log_entry["status"] == "escalated"
            assert "task_id" in log_entry
            assert "elapsed_seconds" in log_entry
            assert "timeout_seconds" in log_entry
```

- [ ] **Step 3.2: Run test to verify it fails**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_escalation_timeout_logging -v`
Expected: FAIL

- [ ] **Step 3.3: Fix logger call at lines 1402-1405**

```python
# BEFORE (lines 1402-1405):
logger.info(
    f"Auto-escalated task {task.agentium_id} after {elapsed:.0f}s (limit: {timeout}s)"
)

# AFTER:
logger.info(
    "Task auto-escalated",
    task_id=task.agentium_id,
    elapsed_seconds=elapsed,
    timeout_seconds=timeout,
    step="check_escalation_timeouts",
    status="escalated",
)
```

- [ ] **Step 3.4: Run test to verify it passes**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_escalation_timeout_logging -v`
Expected: PASS

- [ ] **Step 3.5: Commit**

```bash
git add backend/services/tasks/task_executor.py tests/unit/test_task_executor_logging.py
git commit -m "fix(task_executor): standardize escalation timeout logger call (Batch 2)"
```

---

### Task 4: Fix task_executor.py — ~50 logger calls (Batch 3: Crash detection lines 1531-1534)

**Files:**
- Modify: `backend/services/tasks/task_executor.py:1531-1534`
- Test: `tests/unit/test_task_executor_logging.py` (add test)

- [ ] **Step 4.1: Add test for crash detection logging**

```python
# In tests/unit/test_task_executor_logging.py
def test_task_executor_crash_detection_logging(capfd):
    """Crash detection log calls must include step, status, detected, recovered."""
    logger = get_structured_logger("backend.services.tasks.task_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.WARNING)
    logger.logger.propagate = False

    executor = TaskExecutor()

    with patch.object(executor, "_detect_crashed_agents", return_value={"detected": 3, "recovered": 2}) as mock_detect:
        executor.detect_crashed_agents()

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry
        assert "status" in log_entry
        if log_entry["step"] == "detect_crashed_agents":
            assert log_entry["status"] == "completed"
            assert log_entry["detected"] == 3
            assert log_entry["recovered"] == 2
```

- [ ] **Step 4.2: Run test to verify it fails**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_crash_detection_logging -v`
Expected: FAIL

- [ ] **Step 4.3: Fix logger call at lines 1531-1534**

```python
# BEFORE (lines 1531-1534):
logger.warning(
    f"Crash detection: {result['detected']} crashed, {result['recovered']} recovered"
)

# AFTER:
logger.warning(
    "Crash detection completed",
    detected=result['detected'],
    recovered=result['recovered'],
    step="detect_crashed_agents",
    status="completed",
)
```

- [ ] **Step 4.4: Run test to verify it passes**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_crash_detection_logging -v`
Expected: PASS

- [ ] **Step 4.5: Commit**

```bash
git add backend/services/tasks/task_executor.py tests/unit/test_task_executor_logging.py
git commit -m "fix(task_executor): standardize crash detection logger call (Batch 3)"
```

---

### Task 5: Fix task_executor.py — ~50 logger calls (Batch 4: Knowledge consolidation lines 1591-1592)

**Files:**
- Modify: `backend/services/tasks/task_executor.py:1591-1592`
- Test: `tests/unit/test_task_executor_logging.py` (add test)

- [ ] **Step 5.1: Add test for knowledge consolidation logging**

```python
# In tests/unit/test_task_executor_logging.py
def test_task_executor_knowledge_consolidation_logging(capfd):
    """Knowledge consolidation log calls must include step, status, error on failure."""
    logger = get_structured_logger("backend.services.tasks.task_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.ERROR)
    logger.logger.propagate = False

    executor = TaskExecutor()

    with patch.object(executor, "_run_knowledge_consolidation", side_effect=Exception("DB connection failed")):
        try:
            executor.run_knowledge_consolidation()
        except Exception:
            pass

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry
        assert "status" in log_entry
        if log_entry["step"] == "knowledge_consolidation":
            assert log_entry["status"] == "failed"
            assert "error" in log_entry
            assert "DB connection failed" in log_entry["error"]
```

- [ ] **Step 5.2: Run test to verify it fails**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_knowledge_consolidation_logging -v`
Expected: FAIL

- [ ] **Step 5.3: Fix logger call at lines 1591-1592**

```python
# BEFORE (lines 1591-1592):
logger.error(f"knowledge_consolidation failed: {e}")

# AFTER:
logger.error(
    "Knowledge consolidation failed",
    error=str(e),
    step="knowledge_consolidation",
    status="failed",
)
```

- [ ] **Step 5.4: Run test to verify it passes**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_knowledge_consolidation_logging -v`
Expected: PASS

- [ ] **Step 5.5: Commit**

```bash
git add backend/services/tasks/task_executor.py tests/unit/test_task_executor_logging.py
git commit -m "fix(task_executor): standardize knowledge consolidation logger call (Batch 4)"
```

---

### Task 6: Fix task_executor.py — ~50 logger calls (Batch 5: SLA breach lines 1742-1746)

**Files:**
- Modify: `backend/services/tasks/task_executor.py:1742-1746`
- Test: `tests/unit/test_task_executor_logging.py` (add test)

- [ ] **Step 6.1: Add test for SLA breach logging**

```python
# In tests/unit/test_task_executor_logging.py
def test_task_executor_sla_breach_logging(capfd):
    """SLA breach log calls must include step, status, priority, compliance_pct, breached_count."""
    logger = get_structured_logger("backend.services.tasks.task_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.WARNING)
    logger.logger.propagate = False

    executor = TaskExecutor()

    mock_data = {
        "priority": "high",
        "compliance_pct": 65.5,
        "breached": 12,
    }

    with patch.object(executor, "_check_sla_compliance", return_value=mock_data):
        executor.monitor_sla_compliance()

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry
        assert "status" in log_entry
        if log_entry["step"] == "sla_monitor":
            assert log_entry["status"] == "breach"
            assert log_entry["priority"] == "high"
            assert log_entry["compliance_pct"] == 65.5
            assert log_entry["breached_count"] == 12
```

- [ ] **Step 6.2: Run test to verify it fails**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_sla_breach_logging -v`
Expected: FAIL

- [ ] **Step 6.3: Fix logger call at lines 1742-1746**

```python
# BEFORE (lines 1742-1746):
logger.warning(
    f"SLA breach: {priority} priority at {data['compliance_pct']}% compliance ({data['breached']} breached)"
)

# AFTER:
logger.warning(
    "SLA breach detected",
    priority=priority,
    compliance_pct=data['compliance_pct'],
    breached_count=data['breached'],
    step="sla_monitor",
    status="breach",
)
```

- [ ] **Step 6.4: Run test to verify it passes**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_sla_breach_logging -v`
Expected: PASS

- [ ] **Step 6.5: Commit**

```bash
git add backend/services/tasks/task_executor.py tests/unit/test_task_executor_logging.py
git commit -m "fix(task_executor): standardize SLA breach logger call (Batch 5)"
```

---

### Task 7: Fix task_executor.py — Remaining ~40 logger calls (Batch 6: Comprehensive sweep)

**Files:**
- Modify: `backend/services/tasks/task_executor.py` (all remaining non-compliant calls)
- Test: `tests/unit/test_task_executor_logging.py` (comprehensive test)

**Note:** The remaining ~40 calls follow the same pattern. Fix them in a single sweep using the same transformation rule.

- [ ] **Step 7.1: Add comprehensive test for all remaining calls**

```python
# In tests/unit/test_task_executor_logging.py
def test_task_executor_all_logging_compliance(capfd):
    """All task_executor log calls must include step and status."""
    logger = get_structured_logger("backend.services.tasks.task_executor")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.DEBUG)
    logger.logger.propagate = False

    executor = TaskExecutor()

    # Mock all external dependencies to trigger all log paths
    with patch.multiple(
        executor,
        _run_constitution_review=MagicMock(),
        _get_escalation_candidates=MagicMock(return_value=[]),
        _detect_crashed_agents=MagicMock(return_value={"detected": 0, "recovered": 0}),
        _run_knowledge_consolidation=MagicMock(),
        _check_sla_compliance=MagicMock(return_value={"priority": "low", "compliance_pct": 100, "breached": 0}),
        # Add other mock methods as needed
    ):
        executor.run_daily_constitution_review()
        executor.check_escalation_timeouts()
        executor.detect_crashed_agents()
        executor.run_knowledge_consolidation()
        executor.monitor_sla_compliance()
        # Call other public methods that log

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    for line in log_lines:
        log_entry = json.loads(line)
        assert "step" in log_entry, f"Missing 'step' in: {line}"
        assert "status" in log_entry, f"Missing 'status' in: {line}"
        assert log_entry["status"] in ["started", "completed", "failed", "retrying", "escalated", "breach", "scheduled"]
```

- [ ] **Step 7.2: Run test to verify it fails**

Run: `pytest tests/unit/test_task_executor_logging.py::test_task_executor_all_logging_compliance -v`
Expected: FAIL — multiple calls missing `step`/`status`

- [ ] **Step 7.3: Fix all remaining logger calls in task_executor.py**

Apply the transformation pattern to every non-compliant call:
1. Convert f-string / `%` formatting → keyword arguments
2. Extract all interpolated variables as kwargs
3. Add `step="verb_noun"` and `status="started|completed|failed|..."`

**Example pattern for each call:**
```python
# BEFORE: logger.info(f"Message {var1} {var2}")
# AFTER:
logger.info(
    "Message",
    var1=var1,
    var2=var2,
    step="appropriate_step_name",
    status="appropriate_status",
)
```

- [ ] **Step 7.4: Run test to verify it passes**

Run: `pytest tests/unit/test_task_executor_logging.py -v`
Expected: PASS — all tests pass

- [ ] **Step 7.5: Commit**

```bash
git add backend/services/tasks/task_executor.py tests/unit/test_task_executor_logging.py
git commit -m "fix(task_executor): standardize all remaining logger calls (Batch 6)"
```

---

### Task 8: Audit agent_orchestrator.py — Verification pass

**Files:**
- Modify: `backend/services/agent_orchestrator.py` (only if inconsistencies found)
- Test: `tests/unit/test_agent_orchestrator_logging_audit.py`

- [ ] **Step 8.1: Write audit test**

```python
# tests/unit/test_agent_orchestrator_logging_audit.py
import json
import logging
import pytest
from unittest.mock import MagicMock, patch

from backend.services.agent_orchestrator import AgentOrchestrator
from backend.services.structured_logging import StructuredFormatter, get_structured_logger


def test_agent_orchestrator_logging_step_status_consistency(capfd):
    """Spot-check agent_orchestrator log calls for step/status consistency with timed_step."""
    logger = get_structured_logger("backend.services.agent_orchestrator")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    orchestrator = AgentOrchestrator()

    # Trigger a few key operations that use timed_step
    with patch.multiple(
        orchestrator,
        _execute_task=AsyncMock(return_value={"result": "ok"}),
        _persist_task=MagicMock(),
        _dispatch_child=AsyncMock(),
        # Add other mocks
    ):
        import asyncio
        asyncio.run(orchestrator.execute_task(
            task_id="task_123",
            agent_id="agent_456",
            intent="test_intent",
            params={},
        ))

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    for line in log_lines:
        log_entry = json.loads(line)
        # All calls should have step and status
        assert "step" in log_entry, f"Missing 'step' in: {line}"
        assert "status" in log_entry, f"Missing 'status' in: {line}"
        # step should match timed_step names (verb_noun format)
        assert "_" in log_entry["step"], f"step not in verb_noun format: {log_entry['step']}"
        assert log_entry["status"] in ["started", "completed", "failed", "retrying"]
```

- [ ] **Step 8.2: Run test to verify current state**

Run: `pytest tests/unit/test_agent_orchestrator_logging_audit.py -v`
Expected: PASS (mostly compliant) — fix any failures found

- [ ] **Step 8.3: Fix any inconsistencies found**

If test reveals missing `step`/`status` or naming mismatches, fix those specific calls.

- [ ] **Step 8.4: Run test to verify it passes**

Run: `pytest tests/unit/test_agent_orchestrator_logging_audit.py -v`
Expected: PASS

- [ ] **Step 8.5: Commit**

```bash
git add backend/services/agent_orchestrator.py tests/unit/test_agent_orchestrator_logging_audit.py
git commit -m "fix(agent_orchestrator): verify and fix logging consistency"
```

---

### Task 9: Verify @structured_task decorator compliance

**Files:**
- Test: `tests/unit/test_structured_task_decorator.py`
- Verify: All Celery tasks using `@structured_task` produce compliant logs

- [ ] **Step 9.1: Write decorator compliance test**

```python
# tests/unit/test_structured_task_decorator.py
import json
import logging
import pytest
from unittest.mock import MagicMock, patch

from backend.services.structured_logging import (
    StructuredFormatter, get_structured_logger, structured_task
)
from backend.services.tasks.workflow_tasks import execute_deferred_subtask


def test_structured_task_decorator_emits_compliant_logs(capfd):
    """@structured_task decorator must emit step, status, duration_ms, request_id."""
    logger = get_structured_logger("test.structured_task")
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.logger.handlers = [handler]
    logger.logger.setLevel(logging.INFO)
    logger.logger.propagate = False

    # Test the actual decorated task
    with patch("backend.services.tasks.workflow_tools.execute") as mock_execute, \
         patch("backend.services.tasks.workflow_tasks.get_db_context") as mock_db_context:

        mock_execute.return_value = {"result": "ok"}
        mock_db = MagicMock()
        mock_db_context.return_value.__enter__.return_value = mock_db
        mock_db_context.return_value.__exit__.return_value = None

        # Call the decorated task directly
        result = execute_deferred_subtask(
            workflow_id="wf_123",
            intent="test_intent",
            params={},
            _request_id="req_abc123",
        )

    captured = capfd.readouterr().out
    log_lines = [line for line in captured.strip().split('\n') if line]

    # Should have at least 2 log entries: started and completed
    assert len(log_lines) >= 2

    started_log = None
    completed_log = None
    for line in log_lines:
        log_entry = json.loads(line)
        if log_entry.get("status") == "started":
            started_log = log_entry
        elif log_entry.get("status") == "completed":
            completed_log = log_entry

    assert started_log is not None, "Missing 'started' log"
    assert completed_log is not None, "Missing 'completed' log"

    # Verify started log
    assert started_log["step"] == "execute_deferred_subtask"
    assert started_log["status"] == "started"
    assert started_log["request_id"] == "req_abc123"

    # Verify completed log
    assert completed_log["step"] == "execute_deferred_subtask"
    assert completed_log["status"] == "completed"
    assert "duration_ms" in completed_log
    assert completed_log["duration_ms"] > 0
```

- [ ] **Step 9.2: Run test to verify compliance**

Run: `pytest tests/unit/test_structured_task_decorator.py -v`
Expected: PASS — decorator already compliant

- [ ] **Step 9.3: If failures, fix decorator in structured_logging.py**

Only if test reveals gaps (unlikely per design doc).

- [ ] **Step 9.4: Commit**

```bash
git add tests/unit/test_structured_task_decorator.py
git commit -m "test: add structured_task decorator compliance verification"
```

---

### Task 10: Create formatter compliance test

**Files:**
- Create: `tests/unit/test_structured_formatter_compliance.py`

- [ ] **Step 10.1: Write formatter compliance test**

```python
# tests/unit/test_structured_formatter_compliance.py
import logging
import json
import pytest

from backend.services.structured_logging import StructuredFormatter


def test_formatter_includes_step_and_status_when_provided():
    """StructuredFormatter includes step and status from extra fields."""
    formatter = StructuredFormatter()

    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="Test message",
        args=(),
        exc_info=None,
    )
    record.step = "test_step"
    record.status = "completed"
    record.workflow_id = "wf_123"

    output = formatter.format(record)
    log_entry = json.loads(output)

    assert log_entry["step"] == "test_step"
    assert log_entry["status"] == "completed"
    assert log_entry["workflow_id"] == "wf_123"
    assert log_entry["message"] == "Test message"


def test_formatter_auto_injects_request_id_from_context():
    """StructuredFormatter auto-injects request_id from contextvar."""
    from backend.services.structured_logging import request_id_var, StructuredFormatter

    formatter = StructuredFormatter()
    request_id_var.set("req_test_123")

    try:
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        output = formatter.format(record)
        log_entry = json.loads(output)

        assert log_entry["request_id"] == "req_test_123"
    finally:
        request_id_var.set(None)


def test_formatter_redacts_pii_from_message_and_extra():
    """StructuredFormatter redacts PII from message and extra fields."""
    from backend.services.structured_logging import StructuredFormatter

    formatter = StructuredFormatter()

    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="User email is john@example.com and phone is 555-1234",
        args=(),
        exc_info=None,
    )
    record.user_email = "jane@example.com"  # extra field with PII

    output = formatter.format(record)
    log_entry = json.loads(output)

    # PII should be masked
    assert "john@example.com" not in log_entry["message"]
    assert "***" in log_entry["message"] or "MASKED" in log_entry["message"]
    assert "jane@example.com" not in str(log_entry.get("user_email", ""))
```

- [ ] **Step 10.2: Run test to verify it passes**

Run: `pytest tests/unit/test_structured_formatter_compliance.py -v`
Expected: PASS

- [ ] **Step 10.3: Commit**

```bash
git add tests/unit/test_structured_formatter_compliance.py
git commit -m "test: add structured_formatter compliance tests"
```

---

### Task 11: Run existing integration tests — No regression

**Files:**
- Test: `tests/unit/test_structured_logging_21_4.py`

- [ ] **Step 11.1: Run existing structured logging tests**

Run: `pytest tests/unit/test_structured_logging_21_4.py -v`
Expected: ALL PASS — correlation ID propagation, contextvars, timed_step still work

- [ ] **Step 11.2: Run full test suite for affected modules**

Run: `pytest tests/unit/test_workflow_executor.py tests/unit/test_task_executor.py tests/unit/test_agent_orchestrator.py -v`
Expected: ALL PASS — no functional regressions

- [ ] **Step 11.3: Commit if all pass**

```bash
git commit -m "test: verify no regression in existing structured logging tests"
```

---

### Task 12: Add CI integration for logging compliance

**Files:**
- Modify: `.github/workflows/ci.yml`

- [ ] **Step 12.1: Add logging compliance test step to CI**

```yaml
# In .github/workflows/ci.yml, add to test job:
- name: Run logging compliance tests
  run: |
    pytest tests/unit/test_*_logging*.py -v
    pytest tests/unit/test_structured_formatter_compliance.py -v
    pytest tests/unit/test_structured_task_decorator.py -v
```

- [ ] **Step 12.2: Verify CI passes locally**

Run: `pytest tests/unit/test_*_logging*.py tests/unit/test_structured_formatter_compliance.py tests/unit/test_structured_task_decorator.py -v`
Expected: ALL PASS

- [ ] **Step 12.3: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: add logging compliance test step"
```

---

### Task 13: Final verification and acceptance criteria check

**Files:**
- All modified files

- [ ] **Step 13.1: Verify all acceptance criteria**

Run manual verification:
1. ✅ All logger calls in 3 target files emit `step` and `status`
2. ✅ All interpolated variables appear as JSON keys
3. ✅ `request_id`, `agent_id`, `task_id`, `workflow_id` propagate via contextvars
4. ✅ New unit tests pass in CI
5. ✅ Existing `test_structured_logging_21_4.py` passes
6. ✅ Valid JSON output, no PII leakage

- [ ] **Step 13.2: Final commit**

```bash
git add -A
git commit -m "feat(logging): complete agent step logging standardization (22.1.1)"
```

---

## Summary

| Task | Component | Tests Added |
|------|-----------|-------------|
| 1 | workflow_executor.py (6 calls) | test_workflow_executor_logging.py |
| 2-7 | task_executor.py (~50 calls, 6 batches) | test_task_executor_logging.py (6 tests) |
| 8 | agent_orchestrator.py (audit) | test_agent_orchestrator_logging_audit.py |
| 9 | @structured_task decorator | test_structured_task_decorator.py |
| 10 | StructuredFormatter | test_structured_formatter_compliance.py |
| 11 | Regression tests | (existing) |
| 12 | CI integration | (workflow config) |
| 13 | Final verification | — |

**Total: ~13 tasks, 9 new test files, ~60 logger calls fixed**