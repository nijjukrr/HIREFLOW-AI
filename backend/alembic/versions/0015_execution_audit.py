"""Add organization-scoped workflow execution records and timelines."""

import sqlalchemy as sa
from alembic import op

revision = "0015_execution_audit"
down_revision = "0014_evaluation_lab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    state = sa.Enum(
        "queued", "running", "succeeded", "failed", "retrying", "cancelled", name="execution_status"
    )
    op.create_table(
        "workflow_executions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("workflow_type", sa.String(80), nullable=False),
        sa.Column("workflow_name", sa.String(160), nullable=False),
        sa.Column("status", state, nullable=False),
        sa.Column("actor_type", sa.String(30), nullable=False),
        sa.Column("actor_id", sa.String(36)),
        sa.Column("related_entities", sa.JSON(), nullable=False),
        sa.Column("correlation_id", sa.String(100)),
        sa.Column(
            "parent_execution_id",
            sa.String(36),
            sa.ForeignKey("workflow_executions.id", ondelete="SET NULL"),
        ),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("provider_name", sa.String(80)),
        sa.Column("model_name", sa.String(160)),
        sa.Column("failure_category", sa.String(80)),
        sa.Column("error_summary", sa.String(500)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in (
        "organization_id",
        "workflow_type",
        "status",
        "actor_id",
        "correlation_id",
        "parent_execution_id",
        "created_at",
    ):
        op.create_index(f"ix_workflow_executions_{col}", "workflow_executions", [col])
    op.create_table(
        "workflow_execution_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "execution_id",
            sa.String(36),
            sa.ForeignKey("workflow_executions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("actor_type", sa.String(30), nullable=False),
        sa.Column("actor_id", sa.String(36)),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("safe_details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "execution_id", "event_type"):
        op.create_index(f"ix_workflow_execution_events_{col}", "workflow_execution_events", [col])


def downgrade() -> None:
    op.drop_table("workflow_execution_events")
    op.drop_table("workflow_executions")
    sa.Enum(name="execution_status").drop(op.get_bind(), checkfirst=True)
