"""Add PostgreSQL trigger to enforce audit_logs immutability.

Task 22.2.3: Database-level guard rejecting UPDATE/DELETE on audit_logs.
Maintenance mode (soft-delete/archival) allowed via session variable.
"""

from alembic import op
import sqlalchemy as sa

revision = "026_audit_logs_immutability_trigger"
down_revision = "5b063a5311bd"
branch_labels = None
depends_on = None

TRIGGER_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_logs_immutability_guard()
RETURNS trigger AS $$
DECLARE
    maintenance_mode BOOLEAN;
    old_json JSONB;
    new_json JSONB;
    col_name TEXT;
BEGIN
    maintenance_mode := COALESCE(current_setting('app.audit_maintenance_mode', true), 'false') = 'true';

    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'audit_logs: DELETE operations are permanently forbidden (immutability guarantee)';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        old_json := to_jsonb(OLD);
        new_json := to_jsonb(NEW);

        FOR col_name IN SELECT jsonb_object_keys(new_json) LOOP
            IF (old_json -> col_name) IS DISTINCT FROM (new_json -> col_name) THEN
                IF maintenance_mode AND col_name IN (
                    'deleted_at', 'is_active', 'updated_at',
                    'description', 'session_id', 'ip_address',
                    'success', 'result_message', 'error_code', 'error_details', 'screenshot_url'
                ) THEN
                    CONTINUE;
                ELSE
                    RAISE EXCEPTION 'audit_logs: UPDATE on immutable column "%" is forbidden', col_name;
                END IF;
            END IF;
        END LOOP;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
"""

TRIGGER_CREATE = """
CREATE TRIGGER audit_logs_immutability_trigger
BEFORE UPDATE OR DELETE ON audit_logs
FOR EACH ROW EXECUTE FUNCTION audit_logs_immutability_guard();
"""

TRIGGER_DROP = "DROP TRIGGER IF EXISTS audit_logs_immutability_trigger ON audit_logs;"
FUNCTION_DROP = "DROP FUNCTION IF EXISTS audit_logs_immutability_guard();"

def upgrade() -> None:
    op.execute(TRIGGER_FUNCTION)
    op.execute(TRIGGER_CREATE)

def downgrade() -> None:
    op.execute(TRIGGER_DROP)
    op.execute(FUNCTION_DROP)