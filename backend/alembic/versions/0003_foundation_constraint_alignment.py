"""Align foundation constraints with the SQLAlchemy model."""

import sqlalchemy as sa
from alembic import op

revision = "0003_foundation_constraint_alignment"
down_revision = "0002_resume_intelligence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("memberships") as batch:
        batch.alter_column("user_id", existing_type=sa.String(36), nullable=False)
        batch.alter_column("organization_id", existing_type=sa.String(36), nullable=False)
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_index("ix_users_email", table_name="users")


def downgrade() -> None:
    op.create_index("ix_users_email", "users", ["email"], unique=False)
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=False)
    with op.batch_alter_table("memberships") as batch:
        batch.alter_column("organization_id", existing_type=sa.String(36), nullable=True)
        batch.alter_column("user_id", existing_type=sa.String(36), nullable=True)

