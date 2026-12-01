# AuditLog Retention Policy Review (Task 22.2.5)

**Date:** 2026-12-01
**Status:** Implemented
**Supersedes:** Ad-hoc 90-day hard delete (removed in 22.2.4)

## 1. Current State Assessment

- `AUDIT_LOG_RETENTION_DAYS` defaults to `90` (`backend/core/config.py`).
- Task 22.2.3 added `audit_logs_immutability_trigger` forbidding `DELETE` and immutable-column `UPDATE` on `audit_logs`.
- Task 22.2.4 replaced hard-delete in `DatabaseMaintenanceService.cleanup_stale_data_once()` with `_chunked_archive_audit_logs()`, which sets `is_active = False` and `deleted_at = now` on `audit_logs` rows older than 90 days.
- **Gaps Identified & Addressed:**
  1. **Compliance Window:** 90 days is insufficient as a total retention horizon for common compliance standards (SOC 2 Type II: >= 1 year; ISO 27001: 1-3 years; HIPAA/PCI-DSS/financial audit trails: 1-7 years).
  2. **Hot Table Bloat:** Soft-deleted rows remained in `audit_logs` without a dedicated append-only archive table.
  3. **API Filtering:** `GET /api/v1/sovereign/audit` did not filter `is_active` or expose an explicit `include_archived` mode.
  4. **Legacy Defect:** `backend/services/tasks/task_executor.py` (`sovereign_data_retention`) queried 90-day-old `GOVERNANCE` logs and mutated a non-existent `log.action_details` attribute.

## 2. Two-Tier Retention Policy

| Tier | Table | Default Window | Config Variable | Mutability |
|------|-------|----------------|-----------------|------------|
| **Hot (Operational)** | `audit_logs` | 90 days | `AUDIT_LOG_RETENTION_DAYS=90` | Append-only; soft-delete (`is_active=False`, `deleted_at`) allowed only via `audit_maintenance_mode` |
| **Warm/Cold (Compliance Archive)** | `audit_logs_archive` | 365 days (configurable up to 2555d / 7y, or `0` for indefinite) | `AUDIT_LOG_ARCHIVE_RETENTION_DAYS=365` | Strictly append-only (`UPDATE` forbidden; `DELETE` forbidden outside explicit retention purge mode) |

## 3. Compliance Alignment

- **SOC 2 Type II / ISO 27001:** Satisfied by default (`365` days in `audit_logs_archive` + immutable DB triggers on both tiers).
- **HIPAA / Financial (6-7 years):** Set `AUDIT_LOG_ARCHIVE_RETENTION_DAYS=2555` (or `0` for indefinite retention with external cold backup rotation).
- **GDPR Data Minimization:** PII scrubbing (`backend/core/pii_scrubber.py`) runs at `AuditLog.log()` ingestion time; `AUDIT_LOG_ARCHIVE_RETENTION_DAYS` provides a bounded maximum retention window when set > 0.
