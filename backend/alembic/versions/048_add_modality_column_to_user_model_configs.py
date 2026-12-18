"""Add modality column to user_model_configs

Revision ID: 048_add_modality_column
Revises: 027_audit_logs_archive_table
Create Date: 2026-12-18 10:45:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '048_add_modality_column'
down_revision = '027_audit_logs_archive_table'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add modality column to user_model_configs table
    op.add_column('user_model_configs',
        sa.Column('modality', sa.String(length=20), nullable=False,
                  server_default='text', comment='Generation modality: text, video, audio'))


def downgrade() -> None:
    # Remove modality column
    op.drop_column('user_model_configs', 'modality')