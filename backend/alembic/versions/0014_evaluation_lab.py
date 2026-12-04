"""Add persistent evaluation experiments, runs, and audit events."""

import sqlalchemy as sa
from alembic import op

revision = "0014_evaluation_lab"
down_revision = "0013_scheduling"
branch_labels = None
depends_on = None


def upgrade() -> None:
    status = sa.Enum(
        "draft", "running", "completed", "failed", "cancelled", name="experiment_status"
    )
    op.create_table(
        "evaluation_experiments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("dataset_id", sa.String(80), nullable=False),
        sa.Column("dataset_version", sa.String(80), nullable=False),
        sa.Column("providers", sa.JSON(), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_evaluation_experiments_organization_id", "evaluation_experiments", ["organization_id"]
    )
    op.create_table(
        "evaluation_experiment_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "experiment_id",
            sa.String(36),
            sa.ForeignKey("evaluation_experiments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", status, nullable=False),
        sa.Column("provider_metadata", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON()),
        sa.Column("result_artifact", sa.JSON()),
        sa.Column("reproducibility", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(80)),
        sa.Column("error_message", sa.String(500)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "experiment_id", "status"):
        op.create_index(f"ix_evaluation_experiment_runs_{col}", "evaluation_experiment_runs", [col])
    op.create_table(
        "evaluation_experiment_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "experiment_id",
            sa.String(36),
            sa.ForeignKey("evaluation_experiments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column(
            "actor_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("request_id", sa.String(80)),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "experiment_id", "event_type"):
        op.create_index(
            f"ix_evaluation_experiment_events_{col}", "evaluation_experiment_events", [col]
        )


def downgrade() -> None:
    op.drop_table("evaluation_experiment_events")
    op.drop_table("evaluation_experiment_runs")
    op.drop_table("evaluation_experiments")
    sa.Enum(name="experiment_status").drop(op.get_bind(), checkfirst=True)
