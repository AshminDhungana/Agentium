"""
Database Maintenance and Backup Service for Agentium (Phase 9)
Handles audit log archival, task history cleanup, constitution version cleanup,
vector DB optimization, backup rotation, and triggers basic snapshot logical backups.
"""

from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import text, and_

import asyncio
import os
import glob
import subprocess
import time
import uuid

from backend.models.database import get_db_context
from backend.models.entities.audit import AuditLog, AuditLogArchive
from backend.models.entities.task import Task
from backend.models.entities.constitution import Constitution
from backend.services.alert_manager import AlertManager
from backend.models.entities.monitoring import MonitoringAlert, ViolationSeverity
from backend.core.audit_immutability import audit_maintenance_mode, audit_archive_purge_mode
from backend.core.config import settings
from backend.models.database import get_system_agent_id

from backend.services.structured_logging import get_structured_logger
logger = get_structured_logger(__name__)
class DatabaseMaintenanceService:
    """Handles routine database cleanup, archival, and trigger for backups."""

    @staticmethod
    async def _chunked_delete(
        db: Session,
        model: type,
        filter_factory,
        batch_size: int = 1000,
        sleep_ms: int = 50,
    ) -> int:
        """Delete matching rows in chunks; sleep between chunks.

        `filter_factory` is a callable returning the filter clause; it is
        re-evaluated each chunk so newly-eligible rows are also caught.
        Each chunk runs inside a SAVEPOINT so a chunk-level error does
        not poison the outer transaction. Each chunk commits before
        sleeping, so partial progress persists across restarts.

        SQLAlchemy 2.x refuses `.limit().delete()` because LIMIT semantics
        on UPDATE/DELETE differ across dialects. We do a bounded SELECT
        of IDs (the LIMIT applies here) then a DELETE WHERE id IN (...) —
        the bound on rows-deleted-per-statement is preserved.

        Returns the total number of rows deleted across all chunks.
        """
        total = 0
        while True:
            with db.begin_nested():
                ids_subq = (
                    db.query(model.id)
                    .filter(filter_factory())
                    .limit(batch_size)
                    .subquery()
                )
                count = (
                    db.query(model)
                    .filter(model.id.in_(ids_subq))
                    .delete(synchronize_session="fetch")
                )
            if count == 0:
                break
            total += count
            db.commit()
            if sleep_ms > 0:
                await asyncio.sleep(sleep_ms / 1000)
        return total

    @staticmethod
    async def _chunked_archive_audit_logs(
        db: Session,
        cutoff: datetime,
        batch_size: int = 1000,
        sleep_ms: int = 50,
    ) -> int:
        """Copy expired AuditLog rows to `audit_logs_archive` and soft-delete in `audit_logs`.

        Audit logs are immutable at the DB level (DELETE is forbidden by
        `audit_logs_immutability_trigger`). When `AUDIT_LOG_ARCHIVE_ENABLED` is
        True, rows older than `cutoff` are first copied idempotently into the
        append-only `audit_logs_archive` table, then soft-deleted (`is_active = False`,
        `deleted_at = now`) inside `audit_maintenance_mode(db)` per chunk so
        `SET LOCAL` applies to each committed batch.
        """
        total = 0
        batch_id = str(uuid.uuid4())
        while True:
            now = datetime.utcnow()
            with db.begin_nested():
                rows = (
                    db.query(AuditLog)
                    .filter(
                        AuditLog.created_at < cutoff,
                        AuditLog.is_active.is_(True),
                        AuditLog.deleted_at.is_(None),
                    )
                    .limit(batch_size)
                    .all()
                )
                if not rows:
                    count = 0
                else:
                    row_ids = [r.id for r in rows]
                    if settings.AUDIT_LOG_ARCHIVE_ENABLED:
                        existing_ids = {
                            r[0]
                            for r in db.query(AuditLogArchive.id)
                            .filter(AuditLogArchive.id.in_(row_ids))
                            .all()
                        }
                        for row in rows:
                            if row.id not in existing_ids:
                                db.add(
                                    AuditLogArchive.from_audit_log(
                                        row, archived_at=now, batch_id=batch_id
                                    )
                                )
                        db.flush()

                    with audit_maintenance_mode(db):
                        count = (
                            db.query(AuditLog)
                            .filter(AuditLog.id.in_(row_ids))
                            .update(
                                {
                                    AuditLog.is_active: False,
                                    AuditLog.deleted_at: now,
                                    AuditLog.updated_at: now,
                                },
                                synchronize_session="fetch",
                            )
                        )
            if count == 0:
                break
            total += count
            db.commit()
            if sleep_ms > 0:
                await asyncio.sleep(sleep_ms / 1000)
        return total

    @staticmethod
    async def _chunked_purge_expired_archive(
        db: Session,
        archive_cutoff: datetime,
        batch_size: int = 1000,
        sleep_ms: int = 50,
    ) -> int:
        """Purge `audit_logs_archive` rows older than `archive_cutoff` under purge mode."""
        total = 0
        while True:
            with db.begin_nested():
                with audit_archive_purge_mode(db):
                    ids_subq = (
                        db.query(AuditLogArchive.id)
                        .filter(AuditLogArchive.created_at < archive_cutoff)
                        .limit(batch_size)
                        .subquery()
                    )
                    count = (
                        db.query(AuditLogArchive)
                        .filter(AuditLogArchive.id.in_(ids_subq))
                        .delete(synchronize_session="fetch")
                    )
            if not isinstance(count, int) or count <= 0:
                break
            total += count
            db.commit()
            if sleep_ms > 0:
                await asyncio.sleep(sleep_ms / 1000)
        return total

    @staticmethod
    async def cleanup_stale_data_once() -> dict:
        """Run a single pass of audit log archival / task / constitution cleanup.

        Async because it `await`s chunked maintenance helpers. Tests
        drive one tick at a time without spinning the 24-hour sleep loop.

        Audit logs are copied to `audit_logs_archive` and soft-deleted under
        `audit_maintenance_mode` rather than hard-deleted, preserving the
        immutable audit trail.
        """
        with get_db_context() as db:
            report = {
                "audit_logs_archived": 0,
                "audit_logs_archive_purged": 0,
                "tasks_deleted": 0,
                "constitution_versions_pruned": 0,
            }

            # 1. Archive (copy to archive table + soft-delete) Audit Logs older than configured retention
            audit_cutoff = datetime.utcnow() - timedelta(
                days=settings.AUDIT_LOG_RETENTION_DAYS
            )
            report["audit_logs_archived"] = (
                await DatabaseMaintenanceService._chunked_archive_audit_logs(
                    db=db,
                    cutoff=audit_cutoff,
                )
            )

            # 1b. Purge expired archive rows if bounded archive retention (> 0 days) is configured
            if settings.AUDIT_LOG_ARCHIVE_ENABLED and settings.AUDIT_LOG_ARCHIVE_RETENTION_DAYS > 0:
                archive_cutoff = datetime.utcnow() - timedelta(
                    days=settings.AUDIT_LOG_ARCHIVE_RETENTION_DAYS
                )
                report["audit_logs_archive_purged"] = (
                    await DatabaseMaintenanceService._chunked_purge_expired_archive(
                        db=db,
                        archive_cutoff=archive_cutoff,
                    )
                )

            # 2. Archive completed/cancelled/failed tasks older than
            #    configured archive period
            task_cutoff = datetime.utcnow() - timedelta(
                days=settings.TASK_ARCHIVE_DAYS
            )
            report["tasks_deleted"] = (
                await DatabaseMaintenanceService._chunked_delete(
                    db=db,
                    model=Task,
                    filter_factory=lambda: Task.status.in_(
                        ["completed", "cancelled", "failed"]
                    ) & (Task.updated_at < task_cutoff),
                )
            )

            # 3. Constitution version cleanup
            #    Keep last N versions, NEVER delete version 1
            report["constitution_versions_pruned"] = (
                await DatabaseMaintenanceService._prune_constitution_versions_chunked(
                    db
                )
            )

            db.commit()

            total = sum(report.values())
            if total > 0:
                logger.info(
                    f"DB Maintenance: {report['audit_logs_archived']} "
                    f"audit logs archived, {report['tasks_deleted']} tasks, "
                    f"{report['constitution_versions_pruned']} "
                    f"constitution versions cleaned up."
                )
            return report

    @staticmethod
    async def _prune_constitution_versions_chunked(db: Session) -> int:
        """Keep the latest N constitution versions plus version 1
        (original). Routes the actual DELETEs through `_chunked_delete`
        so single-statement lock hold is bounded.

        The legacy `_prune_constitution_versions` is kept (no external
        callers, but the symbol remains importable).
        """
        all_versions = (
            db.query(Constitution)
            .order_by(Constitution.version.desc())
            .all()
        )
        if len(all_versions) <= settings.CONSTITUTION_MAX_VERSIONS:
            return 0

        keep_ids = set()
        for v in all_versions[: settings.CONSTITUTION_MAX_VERSIONS]:
            keep_ids.add(v.id)
        for v in all_versions:
            if v.version_number == 1:
                keep_ids.add(v.id)
                break

        return await DatabaseMaintenanceService._chunked_delete(
            db=db,
            model=Constitution,
            filter_factory=lambda: Constitution.id.notin_(keep_ids),
            batch_size=100,
            sleep_ms=50,
        )

    @staticmethod
    async def cleanup_stale_data():
        """Background task: Daily cleanup of audit logs, tasks, and
        constitutions. Phase 9.2: Memory Management Requirement.
        Delegates a single tick to `cleanup_stale_data_once` so the same
        body is exercised by tests and the production loop."""
        while True:
            try:
                await DatabaseMaintenanceService.cleanup_stale_data_once()
            except Exception as e:
                logger.error(f"Error in DB cleanup routine: {e}")
            await asyncio.sleep(86400)  # Sleep 24 hours

    @staticmethod
    def _prune_constitution_versions(db: Session) -> int:
        """
        Keep the latest N constitution versions plus version 1 (original).
        Returns the number of pruned versions.
        Phase 9.2 requirement: NEVER delete original constitution.
        """
        all_versions = (
            db.query(Constitution)
            .order_by(Constitution.version.desc())
            .all()
        )

        if len(all_versions) <= settings.CONSTITUTION_MAX_VERSIONS:
            return 0

        # Versions to keep: the latest N + version 1
        keep_ids = set()
        for v in all_versions[: settings.CONSTITUTION_MAX_VERSIONS]:
            keep_ids.add(v.id)

        # Always keep version 1 (original). v.version_number is the
        # Integer; v.version is the String display label ("v1.0.0").
        for v in all_versions:
            if v.version_number == 1:
                keep_ids.add(v.id)
                break

        # Delete the rest
        pruned = 0
        for v in all_versions:
            if v.id not in keep_ids:
                db.delete(v)
                pruned += 1

        return pruned

    @staticmethod
    def _batch_delete(db: Session, model, filter_criterion, batch_size: int = None, sleep: float = None) -> int:
        """
        Delete rows matching filter_criterion in batches to avoid long locks.

        Args:
            db: Database session
            model: SQLAlchemy model class (e.g., AuditLog, Task)
            filter_criterion: SQLAlchemy filter expression (e.g., AuditLog.created_at < cutoff)
            batch_size: Rows per batch (default from settings)
            sleep: Seconds to sleep between batches (default from settings)

        Returns:
            Total rows deleted
        """
        if batch_size is None:
            batch_size = settings.DB_MAINTENANCE_BATCH_SIZE
        if sleep is None:
            sleep = settings.DB_MAINTENANCE_BATCH_SLEEP

        total = 0
        while True:
            # Fetch IDs to delete in this batch
            ids_to_delete = db.query(model.id).filter(filter_criterion).limit(batch_size).all()
            if not ids_to_delete:
                break

            id_list = [row[0] for row in ids_to_delete]
            deleted = db.query(model).filter(model.id.in_(id_list)).delete(synchronize_session=False)
            db.commit()
            total += deleted

            if deleted < batch_size:
                break

            time.sleep(sleep)  # Yield to other transactions

        return total

    @staticmethod
    async def vector_db_optimization():
        """
        Background task: Weekly vector DB optimization.
        Removes duplicate embeddings from ChromaDB collections.
        Phase 9.2 requirement.
        """
        while True:
            try:
                # Import from the correct module path.
                # vector_store.py lives at backend.services.vector_store and
                # exposes VectorStore + get_vector_store().
                from backend.core.vector_store import get_vector_store
                vs = get_vector_store()
                optimized_count = 0

                # Iterate over canonical collection keys defined in
                # VectorStore.COLLECTIONS so this list never drifts out of sync.
                for collection_key, collection_name in vs.COLLECTIONS.items():
                    try:
                        col = vs.client.get_or_create_collection(
                            name=collection_name
                        )
                        if col.count() == 0:
                            continue

                        # Fetch all docs and remove exact-text duplicates
                        all_docs = col.get(include=["documents"])
                        if not all_docs or not all_docs.get("ids"):
                            continue

                        seen: dict = {}
                        to_delete: list = []
                        for i, doc in enumerate(
                            all_docs.get("documents", [])
                        ):
                            if doc in seen:
                                to_delete.append(all_docs["ids"][i])
                            else:
                                seen[doc] = all_docs["ids"][i]

                        if to_delete:
                            col.delete(ids=to_delete)
                            optimized_count += len(to_delete)

                    except Exception as col_err:
                        logger.warning(
                            "Vector optimization skipped '%s': %s",
                            collection_name, col_err,
                        )

                if optimized_count > 0:
                    logger.info(
                        "Vector DB optimization: removed %d duplicate entries.",
                        optimized_count,
                    )
                else:
                    logger.debug("Vector DB optimization: no duplicates found.")

            except ImportError as e:
                # ChromaDB or sentence-transformers not installed — skip silently.
                logger.warning(
                    f"Vector DB optimization skipped (missing dependency): {e}"
                )
            except Exception as e:
                logger.error(f"Error in vector_db_optimization: {e}")

            await asyncio.sleep(604800)  # Weekly

    @staticmethod
    async def index_maintenance():
        """
        Background task: Weekly REINDEX and ANALYZE on key tables.
        Phase 9.2 requirement.

        Table list is read from db_maintenance_config so it stays in sync
        with schema changes.  Falls back to a hardcoded default if the config
        row is absent (e.g. during initial setup).

        Each ANALYZE runs in its own autocommit connection so that a failure
        on one table never aborts the remaining tables.
        """
        while True:
            try:
                from backend.models.database import engine

                # --- resolve table list from config, with safe fallback ---
                default_tables = [
                    "agents", "tasks", "audit_logs", "individual_votes",
                    "constitutions", "monitoring_alerts",
                ]
                try:
                    with engine.connect() as cfg_conn:
                        row = cfg_conn.execute(text(
                            "SELECT config_value FROM db_maintenance_config "
                            "WHERE config_key = 'analyze_tables'"
                        )).fetchone()
                    import json as _json
                    key_tables = _json.loads(row[0]) if row else default_tables
                except Exception as cfg_err:
                    logger.warning(
                        f"Could not read analyze_tables config, "
                        f"using defaults: {cfg_err}"
                    )
                    key_tables = default_tables

                # --- run each ANALYZE in its own autocommit connection so a
                #     single failure cannot abort the remaining tables.
                #     ANALYZE is DDL and cannot run inside a transaction;
                #     using isolation_level="AUTOCOMMIT" is the correct fix —
                #     the previous bare COMMIT on a connection with no open
                #     transaction was causing the PG warning
                #     "there is no transaction in progress". ----------
                analyzed, skipped = [], []
                for table in key_tables:
                    try:
                        with engine.connect().execution_options(
                            isolation_level="AUTOCOMMIT"
                        ) as conn:
                            conn.execute(text(f"ANALYZE {table}"))
                        analyzed.append(table)
                    except Exception as tbl_err:
                        skipped.append(table)
                        logger.warning(
                            f"ANALYZE skipped for {table}: {tbl_err}"
                        )

                logger.info(
                    f"Index maintenance: ANALYZE completed "
                    f"({len(analyzed)} tables). "
                    + (f"Skipped: {skipped}" if skipped else "")
                )
            except Exception as e:
                logger.error(f"Error in index_maintenance: {e}")

            await asyncio.sleep(604800)  # Weekly

    @staticmethod
    async def trigger_pg_dump():
        """
        Triggers a local pg_dump backup script with rotation.
        Keeps last 7 daily backups, deletes older ones.
        Phase 9.3: Backup & Disaster Recovery
        """
        while True:
            try:
                db_url = os.getenv("DATABASE_URL")
                backup_dir = os.getenv(
                    "BACKUP_DIR", "/tmp/agentium_backups"
                )

                if db_url and "postgresql" in db_url:
                    if not os.path.exists(backup_dir):
                        os.makedirs(backup_dir, exist_ok=True)

                    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                    backup_file = os.path.join(
                        backup_dir, f"backup_{timestamp}.sql"
                    )

                    command = f"pg_dump {db_url} > {backup_file}"

                    process = await asyncio.create_subprocess_shell(
                        command,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )

                    stdout, stderr = await process.communicate()

                    if process.returncode == 0:
                        logger.info(
                            f"Database backup successful: {backup_file}"
                        )
                        # Rotate: keep last 7 backups
                        DatabaseMaintenanceService._rotate_backups(
                            backup_dir, keep=7
                        )
                    else:
                        logger.error(
                            f"Database backup failed: {stderr.decode()}"
                        )
                        with get_db_context() as db:
                            am = AlertManager(db)
                            alert = MonitoringAlert(
                                alert_type="backup_failure",
                                severity=ViolationSeverity.CRITICAL,
                                detected_by_agent_id=get_system_agent_id(db),
                                affected_agent_id=None,
                                message=(
                                    f"Daily PostgreSQL backup failed: "
                                    f"{stderr.decode()}"
                                ),
                            )
                            db.add(alert)
                            db.commit()
                            await am.dispatch_alert(alert)

            except Exception as e:
                logger.error(f"Error triggering pg_dump: {e}")

            await asyncio.sleep(86400)  # Daily Backups

    @staticmethod
    def _rotate_backups(backup_dir: str, keep: int = 7):
        """
        Keep only the most recent `keep` backup files, delete older ones.
        Phase 9.3 requirement.
        """
        pattern = os.path.join(backup_dir, "backup_*.sql")
        files = sorted(glob.glob(pattern), reverse=True)
        for old_file in files[keep:]:
            try:
                os.remove(old_file)
                logger.info(f"Rotated old backup: {old_file}")
            except OSError as e:
                logger.warning(f"Failed to remove old backup {old_file}: {e}")

    @staticmethod
    async def vector_db_snapshot():
        """
        Background task: Weekly ChromaDB data directory backup.
        Phase 9.3 requirement.
        """
        while True:
            try:
                chroma_dir = settings.CHROMA_PERSIST_DIR
                backup_dir = os.getenv(
                    "BACKUP_DIR", "/tmp/agentium_backups"
                )
                if os.path.exists(chroma_dir):
                    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                    snapshot_file = os.path.join(
                        backup_dir, f"chromadb_{timestamp}.tar.gz"
                    )
                    os.makedirs(backup_dir, exist_ok=True)

                    process = await asyncio.create_subprocess_shell(
                        f"tar -czf {snapshot_file} -C {chroma_dir} .",
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )
                    stdout, stderr = await process.communicate()

                    if process.returncode == 0:
                        logger.info(
                            f"ChromaDB snapshot successful: {snapshot_file}"
                        )
                        # Keep last 4 weekly snapshots
                        DatabaseMaintenanceService._rotate_vector_snapshots(
                            backup_dir, keep=4
                        )
                    else:
                        logger.error(
                            f"ChromaDB snapshot failed: {stderr.decode()}"
                        )
            except Exception as e:
                logger.error(f"Error in vector_db_snapshot: {e}")

            await asyncio.sleep(604800)  # Weekly

    @staticmethod
    def _rotate_vector_snapshots(backup_dir: str, keep: int = 4):
        """Keep only the most recent `keep` ChromaDB snapshots."""
        pattern = os.path.join(backup_dir, "chromadb_*.tar.gz")
        files = sorted(glob.glob(pattern), reverse=True)
        for old_file in files[keep:]:
            try:
                os.remove(old_file)
                logger.info(f"Rotated old vector snapshot: {old_file}")
            except OSError as e:
                logger.warning(
                    f"Failed to remove old snapshot {old_file}: {e}"
                )

    @staticmethod
    def get_maintenance_report(db: Session) -> dict:
        """
        Returns summary of last cleanup operations.
        Phase 9.2 utility.
        """
        audit_cutoff = datetime.utcnow() - timedelta(
            days=settings.AUDIT_LOG_RETENTION_DAYS
        )
        task_cutoff = datetime.utcnow() - timedelta(
            days=settings.TASK_ARCHIVE_DAYS
        )

        return {
            "audit_logs_eligible_for_cleanup": (
                db.query(AuditLog)
                .filter(
                    AuditLog.created_at < audit_cutoff,
                    AuditLog.is_active.is_(True),
                    AuditLog.deleted_at.is_(None),
                )
                .count()
            ),
            "audit_logs_archived_total": db.query(AuditLogArchive).count(),
            "tasks_eligible_for_archive": (
                db.query(Task)
                .filter(
                    Task.status.in_(["completed", "cancelled", "failed"]),
                    Task.updated_at < task_cutoff,
                )
                .count()
            ),
            "constitution_versions": (
                db.query(Constitution).count()
            ),
            "max_kept_versions": settings.CONSTITUTION_MAX_VERSIONS,
            "retention_config": {
                "audit_log_days": settings.AUDIT_LOG_RETENTION_DAYS,
                "audit_log_archive_enabled": settings.AUDIT_LOG_ARCHIVE_ENABLED,
                "audit_log_archive_days": settings.AUDIT_LOG_ARCHIVE_RETENTION_DAYS,
                "task_archive_days": settings.TASK_ARCHIVE_DAYS,
            },
        }

    @classmethod
    def start_maintenance_monitors(cls):
        """Starts all detached asynchronous maintenance loops (Phase 9)."""
        asyncio.create_task(cls.cleanup_stale_data())
        asyncio.create_task(cls.trigger_pg_dump())
        asyncio.create_task(cls.vector_db_optimization())
        asyncio.create_task(cls.index_maintenance())
        asyncio.create_task(cls.vector_db_snapshot())