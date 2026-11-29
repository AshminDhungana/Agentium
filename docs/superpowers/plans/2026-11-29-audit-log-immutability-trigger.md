# AuditLog DB Immutability Trigger (Task 22.2.3) Implementation & Fix Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the existing `audit_logs` PostgreSQL immutability trigger migration, resolve the Alembic multiple-heads conflict, and verify all unit and PostgreSQL integration tests pass.

**Architecture:** Use a `BEFORE UPDATE OR DELETE` PL/pgSQL trigger (`audit_logs_immutability_guard`) on `audit_logs` that rejects all `DELETE` operations and rejects `UPDATE` operations on immutable columns unless `app.audit_maintenance_mode` is `'true'` (via `SET LOCAL` in `audit_maintenance_mode`).

**Tech Stack:** PostgreSQL (PL/pgSQL + `to_jsonb`), Alembic, SQLAlchemy, Pytest + Docker (`docker-compose.test.yml`).

---

### Task 1: Fix Alembic Multiple-Heads Conflict

**Files:**
- Modify: `backend/alembic/versions/026_audit_logs_immutability_trigger.py:10-13`

- [ ] **Step 1: Update `down_revision` in `026_audit_logs_immutability_trigger.py`**

Change `down_revision` from `"025_add_session_id_to_chat_tables"` to `"5b063a5311bd"` so `026_audit_logs_immutability_trigger` sits linearly after `5b063a5311bd_add_channel_metrics_table.py`.

- [ ] **Step 2: Verify single Alembic head**

Run: `cd backend; python -m alembic heads`
Expected: Only `026_audit_logs_immutability_trigger (head)` is listed.

---

### Task 2: Fix PL/pgSQL Trigger Function in Migration 026

**Files:**
- Modify: `backend/alembic/versions/026_audit_logs_immutability_trigger.py:15-54`

- [ ] **Step 1: Fix dynamic column comparison and complete column list**

In `audit_logs_immutability_guard()`:
1. Replace `IF (OLD.col_name IS DISTINCT FROM NEW.col_name)` (which fails in PL/pgSQL because `col_name` is a variable, not a literal column) with JSONB key comparison:
   `IF (to_jsonb(OLD) -> col_name) IS DISTINCT FROM (to_jsonb(NEW) -> col_name) THEN`
2. Ensure `all_cols` (or `immutable_cols` + `maintenance_mutable_cols`) covers **all** `audit_logs` columns (`id`, `agentium_id`, `created_at`, `updated_at`, `deleted_at`, `is_active`, `level`, `category`, `actor_type`, `actor_id`, `action`, `description`, `target_type`, `target_id`, `session_id`, `ip_address`, `before_state`, `after_state`, `metadata_json`, `screenshot_url`, `success`, `result_message`, `error_code`, `error_details`, `parent_audit_id`, `correlation_id`, `duration_ms`, `memory_delta_mb`).
3. In normal mode (`maintenance_mode = FALSE`), reject `UPDATE` on **any** of these columns with `RAISE EXCEPTION 'audit_logs: UPDATE on immutable column "%" is forbidden', col_name;`.
4. In maintenance mode (`maintenance_mode = TRUE`), allow `UPDATE` only on `('deleted_at', 'is_active', 'updated_at', 'description', 'session_id', 'ip_address', 'success', 'result_message', 'error_code', 'error_details', 'screenshot_url')` and reject all other columns.

- [ ] **Step 2: Verify `cleanup_db` compatibility in `tests/conftest.py` (if needed)**

Check `tests/conftest.py:126-140` (`cleanup_db`). If `DELETE FROM audit_logs` fails due to the trigger when non-savepoint tests commit audit rows, handle `audit_logs` via `TRUNCATE TABLE audit_logs CASCADE` in `cleanup_db` (note: row-level `BEFORE DELETE` triggers do not block `TRUNCATE` unless a `TRUNCATE` trigger is added).

---

### Task 3: Run Unit and PostgreSQL Integration Tests

**Files:**
- Test: `tests/unit/models/test_audit_immutability.py`
- Test: `tests/integration/test_audit_immutability_trigger.py`

- [ ] **Step 1: Run unit tests**

Run: `pytest tests/unit/models/test_audit_immutability.py -v`
Expected: 3 passed.

- [ ] **Step 2: Run PostgreSQL integration tests**

Run: `pytest tests/integration/test_audit_immutability_trigger.py -v`
Expected: 7 passed (Docker `agentium-test-postgres` starts, `alembic upgrade head` succeeds, all 7 trigger tests pass).

- [ ] **Step 3: Test migration downgrade & re-upgrade**

Verify `alembic downgrade -1` and `alembic upgrade head` cleanly drop and recreate `audit_logs_immutability_trigger` and `audit_logs_immutability_guard()`.

---

### Task 4: Update `TODO.md` and Commit

**Files:**
- Modify: `docs/documents/TODO.md:1032`

- [ ] **Step 1: Mark `22.2.3` as `[x]` in `docs/documents/TODO.md`**

Update `- [ ] **22.2.3 — AuditLog DB Immutability Trigger**` to `- [x]` with a concise summary of the trigger, `audit_maintenance_mode`, and passing test counts.

- [ ] **Step 2: Commit fixes and integration tests**

Stage and commit `backend/alembic/versions/026_audit_logs_immutability_trigger.py`, `tests/integration/test_audit_immutability_trigger.py`, `docs/documents/TODO.md`, and any `tests/conftest.py` update.
