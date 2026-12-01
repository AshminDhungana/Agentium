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
