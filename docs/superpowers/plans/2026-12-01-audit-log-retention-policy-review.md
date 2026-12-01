# AuditLog Retention Policy Review & Append-Only Archive Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Evaluate Agentium's 90-day `AuditLog` retention policy against compliance requirements and implement a two-tier retention architecture (90-day hot operational table + immutable append-only `audit_logs_archive` table for long-term retention), while fixing legacy retention code and API archive filtering.

**Architecture:** Currently, `AUDIT_LOG_RETENTION_DAYS` (90 days) triggers soft-deletion (`is_active = False`, `deleted_at = now`) in `audit_logs` via `DatabaseMaintenanceService._chunked_archive_audit_logs()` under `audit_maintenance_mode`, leaving archived rows in the hot `audit_logs` table indefinitely while `GET /api/v1/sovereign/audit` returns all rows indiscriminately. We will introduce an append-only `audit_logs_archive` table protected by a strict PostgreSQL `BEFORE UPDATE OR DELETE` trigger, copy expired `audit_logs` rows into `audit_logs_archive` before soft-deleting them in `audit_logs`, add `AUDIT_LOG_ARCHIVE_RETENTION_DAYS` (default 365 days) and `AUDIT_LOG_ARCHIVE_ENABLED` config settings, add `include_archived` support to `GET /api/v1/sovereign/audit`, fix the broken `action_details` compression block in `task_executor.py`, and document the compliance evaluation.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.x, Alembic, PostgreSQL PL/pgSQL triggers, Pydantic Settings, pytest.

## Global Constraints

- Preserve existing `audit_logs_immutability_trigger` (`backend/alembic/versions/026_audit_logs_immutability_trigger.py`) and `audit_maintenance_mode` (`backend/core/audit_immutability.py`) behavior; `DELETE` on `audit_logs` remains permanently forbidden.
- Non-PostgreSQL dialects (SQLite in unit tests) must remain supported without executing PostgreSQL-only `SET LOCAL` or PL/pgSQL statements.
- All batch operations in `DatabaseMaintenanceService` must remain chunked inside `SAVEPOINT` (`db.begin_nested()`) and idempotent across restarts.
- Preserve all existing comments and docstrings unrelated to the changes.

---

### Task 1: Document Compliance Evaluation & Retention Policy

**Files:**
- Create: `docs/audits/2026-12-01-audit-log-retention-policy.md`

**Interfaces:**
- Produces: Formal retention policy specification referenced by `backend/core/config.py` and `docs/documents/TODO.md`.

- [ ] **Step 1: Create the retention policy & compliance evaluation document**

Write `docs/audits/2026-12-01-audit-log-retention-policy.md`:

```markdown
# AuditLog Retention Policy Review (Task 22.2.5)

**Date:** 2026-12-01
**Status:** Approved Design
**Supersedes:** Ad-hoc 90-day hard delete (removed in 22.2.4)

## 1. Current State Assessment

- `AUDIT_LOG_RETENTION_DAYS` defaults to `90` (`backend/core/config.py`).
- Task 22.2.3 added `audit_logs_immutability_trigger` forbidding `DELETE` and immutable-column `UPDATE` on `audit_logs`.
- Task 22.2.4 replaced hard-delete in `DatabaseMaintenanceService.cleanup_stale_data_once()` with `_chunked_archive_audit_logs()`, which sets `is_active = False` and `deleted_at = now` on `audit_logs` rows older than 90 days.
- **Remaining Gaps:**
  1. **Compliance Window:** 90 days is insufficient as a total retention horizon for common compliance standards (SOC 2 Type II: ≥ 1 year; ISO 27001: 1–3 years; HIPAA/PCI-DSS/financial audit trails: 1–7 years).
  2. **Hot Table Bloat:** Soft-deleted rows remain in `audit_logs` indefinitely, degrading operational query and index performance.
  3. **API Filtering:** `GET /api/v1/sovereign/audit` does not filter `is_active` or expose an explicit archive query mode.
  4. **Legacy Defect:** `backend/services/tasks/task_executor.py` (`sovereign_data_retention`, lines 799–810) queries 90-day-old `GOVERNANCE` logs and mutates a non-existent `log.action_details` attribute.

## 2. Two-Tier Retention Policy

| Tier | Table | Default Window | Config Variable | Mutability |
|------|-------|----------------|-----------------|------------|
| **Hot (Operational)** | `audit_logs` | 90 days | `AUDIT_LOG_RETENTION_DAYS=90` | Append-only; soft-delete (`is_active=False`, `deleted_at`) allowed only via `audit_maintenance_mode` |
| **Warm/Cold (Compliance Archive)** | `audit_logs_archive` | 365 days (configurable up to 2555d / 7y, or `0` for indefinite) | `AUDIT_LOG_ARCHIVE_RETENTION_DAYS=365` | Strictly append-only (`UPDATE` and `DELETE` rejected by DB trigger; optional purge only under `app.audit_archive_purge_mode` when retention > 0) |

## 3. Compliance Alignment

- **SOC 2 Type II / ISO 27001:** Satisfied by default (`365` days in `audit_logs_archive` + immutable DB triggers on both tiers).
- **HIPAA / Financial (6–7 years):** Set `AUDIT_LOG_ARCHIVE_RETENTION_DAYS=2555` (or `0` for indefinite retention with external cold backup rotation).
- **GDPR Data Minimization:** PII scrubbing (`backend/core/pii_scrubber.py`) runs at `AuditLog.log()` ingestion time; `AUDIT_LOG_ARCHIVE_RETENTION_DAYS` provides a bounded maximum retention window when set > 0.
```

- [ ] **Step 2: Commit**

```bash
git add docs/audits/2026-12-01-audit-log-retention-policy.md
git commit -m "docs: add AuditLog retention policy compliance evaluation (22.2.5)"
```

---

### Task 2: Add Archive Retention Config Settings

**Files:**
- Modify: `backend/core/config.py:135-140`
- Test: `backend/tests/unit/test_db_maintenance.py`

**Interfaces:**
- Produces: `settings.AUDIT_LOG_ARCHIVE_RETENTION_DAYS: int` (default `365`) and `settings.AUDIT_LOG_ARCHIVE_ENABLED: bool` (default `True`).

- [ ] **Step 1: Write the failing test**

Add to `backend/tests/unit/test_db_maintenance.py`:

```python
def test_audit_log_archive_config_defaults():
    from backend.core.config import settings

    assert settings.AUDIT_LOG_RETENTION_DAYS == 90
    assert settings.AUDIT_LOG_ARCHIVE_RETENTION_DAYS == 365
    assert settings.AUDIT_LOG_ARCHIVE_ENABLED is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/unit/test_db_maintenance.py::test_audit_log_archive_config_defaults -v`
Expected: FAIL with `AttributeError: 'Settings' object has no attribute 'AUDIT_LOG_ARCHIVE_RETENTION_DAYS'`

- [ ] **Step 3: Add config fields to `backend/core/config.py`**

In `backend/core/config.py` right after `AUDIT_LOG_RETENTION_DAYS`:

```python
    AUDIT_LOG_RETENTION_DAYS: int = Field(default=90, env="AUDIT_LOG_RETENTION_DAYS")
    AUDIT_LOG_ARCHIVE_ENABLED: bool = Field(default=True, env="AUDIT_LOG_ARCHIVE_ENABLED")
    AUDIT_LOG_ARCHIVE_RETENTION_DAYS: int = Field(default=365, env="AUDIT_LOG_ARCHIVE_RETENTION_DAYS")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/tests/unit/test_db_maintenance.py::test_audit_log_archive_config_defaults -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/core/config.py backend/tests/unit/test_db_maintenance.py
git commit -m "feat(config): add AUDIT_LOG_ARCHIVE_ENABLED and AUDIT_LOG_ARCHIVE_RETENTION_DAYS"
```

---

### Task 3: Add `AuditLogArchive` Model and Alembic Migration with Append-Only Trigger

**Files:**
- Modify: `backend/models/entities/audit.py`
- Create: `backend/alembic/versions/027_audit_logs_archive_table.py`
- Test: `backend/tests/unit/models/test_audit_immutability.py`
- Test: `backend/tests/integration/test_audit_immutability_trigger.py`

**Interfaces:**
- Consumes: `AuditLog`, `AuditLevel`, `AuditCategory` from `backend/models/entities/audit.py`; `026_audit_logs_immutability_trigger` Alembic revision.
- Produces: `AuditLogArchive` model (`__tablename__ = "audit_logs_archive"`), `from_audit_log(cls, entry: AuditLog, archived_at: datetime, batch_id: str) -> AuditLogArchive`, `audit_archive_purge_mode(db: Session)` context manager in `backend/core/audit_immutability.py`.

- [ ] **Step 1: Write the failing unit test for `AuditLogArchive`**

Add to `backend/tests/unit/models/test_audit_immutability.py`:

```python
def test_audit_log_archive_from_audit_log():
    from datetime import datetime
    from backend.models.entities.audit import AuditLog, AuditLogArchive, AuditLevel, AuditCategory

    entry = AuditLog(
        id="00000000-0000-0000-0000-000000000001",
        level=AuditLevel.INFO,
        category=AuditCategory.SECURITY,
        actor_type="sovereign",
        actor_id="admin",
        action="login_success",
        description="User logged in",
    )
    archived_at = datetime(2026, 12, 1, 12, 0, 0)
    archived = AuditLogArchive.from_audit_log(entry, archived_at=archived_at, batch_id="batch-1")

    assert archived.id == entry.id
    assert archived.agentium_id == entry.agentium_id
    assert archived.level == AuditLevel.INFO
    assert archived.category == AuditCategory.SECURITY
    assert archived.actor_id == "admin"
    assert archived.action == "login_success"
    assert archived.archived_at == archived_at
    assert archived.archive_batch_id == "batch-1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/unit/models/test_audit_immutability.py::test_audit_log_archive_from_audit_log -v`
Expected: FAIL with `ImportError: cannot import name 'AuditLogArchive'`

- [ ] **Step 3: Implement `AuditLogArchive` in `backend/models/entities/audit.py` and `audit_archive_purge_mode` in `backend/core/audit_immutability.py`**

Append `AuditLogArchive` to `backend/models/entities/audit.py`:

```python
class AuditLogArchive(BaseEntity):
    """
    Append-only long-term archive table for expired AuditLog records.
    Protected by PostgreSQL trigger rejecting UPDATE and DELETE.
    """

    __tablename__ = 'audit_logs_archive'

    level = Column(Enum(AuditLevel), default=AuditLevel.INFO, nullable=False, index=True)
    category = Column(Enum(AuditCategory), nullable=False, index=True)
    actor_type = Column(String(20), nullable=False)
    actor_id = Column(String(100), nullable=False, index=True)
    action = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    target_type = Column(String(50), nullable=True)
    target_id = Column(String(36), nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    ip_address = Column(String(45), nullable=True)
    before_state = Column(Text, nullable=True)
    after_state = Column(Text, nullable=True)
    metadata_json = Column(Text, nullable=True)
    screenshot_url = Column(String(500), nullable=True)
    success = Column(String(5), default='Y', nullable=False)
    result_message = Column(Text, nullable=True)
    error_code = Column(String(50), nullable=True)
    error_details = Column(Text, nullable=True)
    parent_audit_id = Column(String(36), nullable=True)
    correlation_id = Column(String(36), nullable=True, index=True)
    duration_ms = Column(Integer, nullable=True)
    memory_delta_mb = Column(Integer, nullable=True)

    archived_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    archive_batch_id = Column(String(36), nullable=True, index=True)

    __table_args__ = (
        Index('idx_audit_archive_created_at', 'created_at'),
        Index('idx_audit_archive_archived_at', 'archived_at'),
        Index('idx_audit_archive_actor_action', 'actor_id', 'action'),
        Index('idx_audit_archive_correlation', 'correlation_id'),
    )

    @classmethod
    def from_audit_log(
        cls,
        entry: AuditLog,
        archived_at: datetime,
        batch_id: str,
    ) -> "AuditLogArchive":
        """Create an AuditLogArchive snapshot from an AuditLog row."""
        return cls(
            id=entry.id,
            agentium_id=entry.agentium_id,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
            is_active=entry.is_active,
            deleted_at=entry.deleted_at,
            level=entry.level,
            category=entry.category,
            actor_type=entry.actor_type,
            actor_id=entry.actor_id,
            action=entry.action,
            description=entry.description,
            target_type=entry.target_type,
            target_id=entry.target_id,
            session_id=entry.session_id,
            ip_address=entry.ip_address,
            before_state=entry.before_state,
            after_state=entry.after_state,
            metadata_json=entry.metadata_json,
            screenshot_url=entry.screenshot_url,
            success=entry.success,
            result_message=entry.result_message,
            error_code=entry.error_code,
            error_details=entry.error_details,
            parent_audit_id=entry.parent_audit_id,
            correlation_id=entry.correlation_id,
            duration_ms=entry.duration_ms,
            memory_delta_mb=entry.memory_delta_mb,
            archived_at=archived_at,
            archive_batch_id=batch_id,
        )
```

Create `backend/alembic/versions/027_audit_logs_archive_table.py`:

```python
"""Create append-only audit_logs_archive table with immutability trigger.

Task 22.2.5: Long-term compliance archive table for expired audit_logs.
"""

from alembic import op
import sqlalchemy as sa

revision = "027_audit_logs_archive_table"
down_revision = "026_audit_logs_immutability_trigger"
branch_labels = None
depends_on = None

TRIGGER_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_logs_archive_append_only_guard()
RETURNS trigger AS $$
DECLARE
    purge_mode BOOLEAN;
BEGIN
    purge_mode := COALESCE(current_setting('app.audit_archive_purge_mode', true), 'false') = 'true';

    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION 'audit_logs_archive: UPDATE operations are permanently forbidden (append-only archive)';
    END IF;

    IF TG_OP = 'DELETE' THEN
        IF purge_mode THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'audit_logs_archive: DELETE operations are forbidden outside retention purge';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
"""

TRIGGER_CREATE = """
CREATE TRIGGER audit_logs_archive_append_only_trigger
BEFORE UPDATE OR DELETE ON audit_logs_archive
FOR EACH ROW EXECUTE FUNCTION audit_logs_archive_append_only_guard();
"""


def upgrade() -> None:
    op.create_table(
        "audit_logs_archive",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("agentium_id", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("level", sa.String(20), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("actor_id", sa.String(100), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("target_type", sa.String(50), nullable=True),
        sa.Column("target_id", sa.String(36), nullable=True),
        sa.Column("session_id", sa.String(100), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("before_state", sa.Text(), nullable=True),
        sa.Column("after_state", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("screenshot_url", sa.String(500), nullable=True),
        sa.Column("success", sa.String(5), nullable=False, server_default="Y"),
        sa.Column("result_message", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(50), nullable=True),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column("parent_audit_id", sa.String(36), nullable=True),
        sa.Column("correlation_id", sa.String(36), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("memory_delta_mb", sa.Integer(), nullable=True),
        sa.Column("archived_at", sa.DateTime(), nullable=False),
        sa.Column("archive_batch_id", sa.String(36), nullable=True),
    )
    op.create_index("idx_audit_archive_created_at", "audit_logs_archive", ["created_at"])
    op.create_index("idx_audit_archive_archived_at", "audit_logs_archive", ["archived_at"])
    op.create_index("idx_audit_archive_actor_action", "audit_logs_archive", ["actor_id", "action"])
    op.create_index("idx_audit_archive_correlation", "audit_logs_archive", ["correlation_id"])
    op.execute(TRIGGER_FUNCTION)
    op.execute(TRIGGER_CREATE)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_logs_archive_append_only_trigger ON audit_logs_archive;")
    op.execute("DROP FUNCTION IF EXISTS audit_logs_archive_append_only_guard();")
    op.drop_table("audit_logs_archive")
```

- [ ] **Step 4: Run unit test to verify it passes**

Run: `pytest backend/tests/unit/models/test_audit_immutability.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/models/entities/audit.py backend/alembic/versions/027_audit_logs_archive_table.py backend/tests/unit/models/test_audit_immutability.py
git commit -m "feat(audit): add AuditLogArchive model and append-only migration 027"
```

---

### Task 4: Two-Tier Archival in `DatabaseMaintenanceService`

**Files:**
- Modify: `backend/services/db_maintenance.py:78-155,586-626`
- Modify: `backend/core/audit_immutability.py` (add `audit_archive_purge_mode`)
- Test: `backend/tests/unit/test_db_maintenance.py`

**Interfaces:**
- Consumes: `AuditLog`, `AuditLogArchive` from `backend.models.entities.audit`; `settings.AUDIT_LOG_ARCHIVE_ENABLED`, `settings.AUDIT_LOG_ARCHIVE_RETENTION_DAYS`.
- Produces: `_chunked_archive_audit_logs()` copies rows to `audit_logs_archive` (idempotently skipping already-archived IDs) before soft-deleting in `audit_logs`; `cleanup_stale_data_once()` returns `"audit_logs_archived"` and `"audit_logs_archive_purged"`.

- [ ] **Step 1: Write the failing test**

Add to `backend/tests/unit/test_db_maintenance.py`:

```python
@pytest.mark.asyncio
async def test_chunked_archive_copies_to_archive_table_idempotently(db):
    from datetime import datetime, timedelta
    from backend.models.entities.audit import AuditLog, AuditLogArchive, AuditLevel, AuditCategory
    from backend.services.db_maintenance import DatabaseMaintenanceService

    old_entry = AuditLog(
        level=AuditLevel.INFO,
        category=AuditCategory.SYSTEM,
        actor_type="system",
        actor_id="00000",
        action="old_event",
        created_at=datetime.utcnow() - timedelta(days=120),
    )
    db.add(old_entry)
    db.commit()

    cutoff = datetime.utcnow() - timedelta(days=90)
    archived_count = await DatabaseMaintenanceService._chunked_archive_audit_logs(
        db=db, cutoff=cutoff, batch_size=10, sleep_ms=0
    )
    assert archived_count >= 1

    archive_row = db.query(AuditLogArchive).filter(AuditLogArchive.id == old_entry.id).first()
    assert archive_row is not None
    assert archive_row.action == "old_event"
    assert archive_row.archived_at is not None

    # Re-running is idempotent
    second_count = await DatabaseMaintenanceService._chunked_archive_audit_logs(
        db=db, cutoff=cutoff, batch_size=10, sleep_ms=0
    )
    assert second_count == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/unit/test_db_maintenance.py::test_chunked_archive_copies_to_archive_table_idempotently -v`
Expected: FAIL (`archive_row` is `None`)

- [ ] **Step 3: Update `DatabaseMaintenanceService._chunked_archive_audit_logs` and `get_maintenance_report`**

In `backend/services/db_maintenance.py`:
1. Import `uuid` and `AuditLogArchive`.
2. In `_chunked_archive_audit_logs()`:
   - Query the batch of eligible `AuditLog` rows (`created_at < cutoff`, `is_active.is_(True)`, `deleted_at.is_(None)`).
   - If `settings.AUDIT_LOG_ARCHIVE_ENABLED`: check which `id`s already exist in `AuditLogArchive`, insert `AuditLogArchive.from_audit_log(row, archived_at=now, batch_id=batch_id)` for missing ones, and `db.flush()`.
   - Then soft-delete those IDs in `AuditLog` (`is_active = False`, `deleted_at = now`, `updated_at = now`) inside `audit_maintenance_mode(db)`.
3. In `get_maintenance_report(db)`: add `"audit_logs_archived_total": db.query(AuditLogArchive).count()` and include `"audit_log_archive_enabled"` / `"audit_log_archive_days"` under `"retention_config"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/unit/test_db_maintenance.py backend/tests/unit/test_db_maintenance_batched_delete.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/services/db_maintenance.py backend/core/audit_immutability.py backend/tests/unit/test_db_maintenance.py
git commit -m "feat(maintenance): copy AuditLog rows to append-only archive table before soft-delete"
```

---

### Task 5: Update `GET /api/v1/sovereign/audit` & Fix Legacy `task_executor.py` Retention Bug

**Files:**
- Modify: `backend/api/sovereign.py:323-352`
- Modify: `backend/services/tasks/task_executor.py:799-811`
- Test: `backend/tests/unit/test_audit_sovereign_routes.py` (new or existing audit route test)

**Interfaces:**
- Consumes: `AuditLog`, `AuditLogArchive` from `backend.models.entities.audit`.
- Produces: `get_audit_logs(..., include_archived: bool = False)` filtering `AuditLog.is_active.is_(True)` by default and querying `AuditLogArchive` when `include_archived=True`.

- [ ] **Step 1: Write the failing test**

Create `backend/tests/unit/test_audit_sovereign_routes.py` testing that `get_audit_logs` excludes soft-deleted `AuditLog` rows when `include_archived=False` and includes `AuditLogArchive` rows when `include_archived=True`.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/unit/test_audit_sovereign_routes.py -v`
Expected: FAIL (`include_archived` parameter not accepted / archived rows returned by default)

- [ ] **Step 3: Update `backend/api/sovereign.py` and `backend/services/tasks/task_executor.py`**

1. In `backend/api/sovereign.py:329-351`, add `include_archived: bool = False` to `get_audit_logs`:
   - Filter `AuditLog.is_active.is_(True)` when `not include_archived`.
   - When `include_archived` is `True`, also query `AuditLogArchive` with the same `actor_id`, `level`, `start_time`, `end_time` filters, merge and sort by `created_at` descending up to `limit`.
2. In `backend/services/tasks/task_executor.py:799-810`:
   - Replace the broken `log.action_details` mutation (which references a non-existent column on `AuditLog` and hardcodes `90` days) with a clean delegation/no-op log noting that `DatabaseMaintenanceService._chunked_archive_audit_logs()` handles `AuditLog` archival using `settings.AUDIT_LOG_RETENTION_DAYS`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/unit/test_audit_sovereign_routes.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/api/sovereign.py backend/services/tasks/task_executor.py backend/tests/unit/test_audit_sovereign_routes.py
git commit -m "fix(audit): add include_archived filter to sovereign audit endpoint and remove broken action_details compression"
```

---

### Task 6: PostgreSQL Integration Test & TODO Update

**Files:**
- Modify: `backend/tests/integration/test_audit_immutability_trigger.py`
- Modify: `docs/documents/TODO.md:1034`

- [ ] **Step 1: Add PostgreSQL integration test for `audit_logs_archive` append-only trigger**

Add test in `backend/tests/integration/test_audit_immutability_trigger.py` verifying:
1. `INSERT` into `audit_logs_archive` succeeds.
2. `UPDATE` on `audit_logs_archive` raises `audit_logs_archive: UPDATE operations are permanently forbidden`.
3. `DELETE` on `audit_logs_archive` raises `audit_logs_archive: DELETE operations are forbidden outside retention purge`.

- [ ] **Step 2: Run full audit & maintenance test suite**

Run: `pytest backend/tests/unit/test_db_maintenance.py backend/tests/unit/test_db_maintenance_batched_delete.py backend/tests/unit/models/test_audit_immutability.py backend/tests/unit/test_audit_sovereign_routes.py -v`
Expected: All tests PASS.

- [ ] **Step 3: Mark Task 22.2.5 complete in `docs/documents/TODO.md`**

Update line 1034 of `docs/documents/TODO.md` with `- [x]` and a summary of the policy doc, `audit_logs_archive` migration/trigger, config settings, and test results.

- [ ] **Step 4: Commit**

```bash
git add backend/tests/integration/test_audit_immutability_trigger.py docs/documents/TODO.md
git commit -m "test(audit): verify audit_logs_archive trigger and complete TODO 22.2.5"
```
