"""Add the admin flag to users.

Revision ID: 0002_add_user_admin_flag
Revises: 0001_create_users
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_add_user_admin_flag"
down_revision = "0001_create_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("users", "is_admin")