"""Add PostgreSQL trigger to enforce audit_logs immutability.

Task 22.2.3: Database-level guard rejecting UPDATE/DELETE on audit_logs.
Maintenance mode (soft-delete/archival) allowed via session variable.
"""

from alembic import op
import sqlalchemy as sa

revision = "026_audit_logs_immutability_trigger"
down_revision = "025_add_session_id_to_chat_tables"
branch_labels = None
depends_on = None

TRIGGER_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_logs_immutability_guard()
RETURNS trigger AS $$
DECLARE
    maintenance_mode BOOLEAN;
    immutable_cols TEXT[] := ARRAY[
        'id', 'agentium_id', 'created_at', 'level', 'category',
        'actor_type', 'actor_id', 'action', 'target_type', 'target_id',
        'before_state', 'after_state', 'metadata_json', 'parent_audit_id',
        'correlation_id', 'duration_ms', 'memory_delta_mb'
    ];
    col_name TEXT;
BEGIN
    maintenance_mode := current_setting('app.audit_maintenance_mode', true) = 'true';

    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'audit_logs: DELETE operations are permanently forbidden (immutability guarantee)';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        FOREACH col_name IN ARRAY immutable_cols LOOP
            IF (OLD.col_name IS DISTINCT FROM NEW.col_name) THEN
                IF maintenance_mode AND col_name IN ('deleted_at', 'is_active', 'updated_at') THEN
                    CONTINUE;
                ELSIF maintenance_mode AND col_name IN (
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