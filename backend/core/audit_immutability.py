"""Context manager for audit_logs maintenance operations.

Enables controlled soft-delete/archival of audit_log entries via
transaction-scoped session variable.
"""

from contextlib import contextmanager
from typing import Generator
from sqlalchemy.orm import Session
from sqlalchemy import text


@contextmanager
def audit_maintenance_mode(db: Session) -> Generator[None, None, None]:
    """
    Enable maintenance mode for audit_logs mutations.

    Usage:
        with audit_maintenance_mode(db):
            audit_entry.deleted_at = datetime.utcnow()
            audit_entry.is_active = False
            db.commit()

    The session variable is transaction-scoped (SET LOCAL),
    so it auto-resets on commit/rollback.
    """
    dialect_name = getattr(getattr(getattr(db, "bind", None), "dialect", None), "name", None)
    use_pg_setting = not (isinstance(dialect_name, str) and dialect_name != "postgresql")

    if use_pg_setting:
        db.execute(text("SET LOCAL app.audit_maintenance_mode = 'true'"))
    try:
        yield
    finally:
        # If the transaction is already aborted/rolled back, SET LOCAL has
        # already been reverted; skip executing on an inactive session.
        if use_pg_setting and getattr(db, "is_active", True):
            try:
                db.execute(text("SET LOCAL app.audit_maintenance_mode = 'false'"))
            except Exception:
                pass


@contextmanager
def audit_archive_purge_mode(db: Session) -> Generator[None, None, None]:
    """
    Enable retention-purge mode for audit_logs_archive DELETE operations.

    The session variable is transaction-scoped (SET LOCAL), so it auto-resets
    on commit/rollback.
    """
    dialect_name = getattr(getattr(getattr(db, "bind", None), "dialect", None), "name", None)
    use_pg_setting = not (isinstance(dialect_name, str) and dialect_name != "postgresql")

    if use_pg_setting:
        db.execute(text("SET LOCAL app.audit_archive_purge_mode = 'true'"))
    try:
        yield
    finally:
        if use_pg_setting and getattr(db, "is_active", True):
            try:
                db.execute(text("SET LOCAL app.audit_archive_purge_mode = 'false'"))
            except Exception:
                pass