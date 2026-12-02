"""Add interview summaries and append-only summary revisions."""

import sqlalchemy as sa
from alembic import op

revision = "0009_interview_summaries"
down_revision = "0008_answer_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    summary_status = sa.Enum(
        "proposed",
        "approved",
        "redacted",
        name="interview_summary_status",
    )

    op.create_table(
        "interview_summaries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "answer_evidence_run_id",
            sa.String(36),
            sa.ForeignKey("interview_answer_evidence_runs.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("engine_version", sa.String(80), nullable=False),
        sa.Column("input_checksum", sa.String(64), nullable=False),
        sa.Column("output_checksum", sa.String(64), nullable=False),
        sa.Column("requested_provider", sa.String(40), nullable=False),
        sa.Column("provider_name", sa.String(40), nullable=False),
        sa.Column("model_name", sa.String(160)),
        sa.Column("prompt_template_version", sa.String(40), nullable=False),
        sa.Column("output_schema_version", sa.String(40), nullable=False),
        sa.Column("validation_status", sa.String(40), nullable=False),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("fallback_reason", sa.String(500)),
        sa.Column("current_revision_number", sa.Integer(), nullable=False),
        sa.Column("redacted_at", sa.DateTime(timezone=True)),
        sa.Column("redaction_reason", sa.String(500)),
        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "session_id", "answer_evidence_run_id"):
        op.create_index(f"ix_interview_summaries_{col}", "interview_summaries", [col])

    op.create_table(
        "interview_summary_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "summary_id",
            sa.String(36),
            sa.ForeignKey("interview_summaries.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("structured_payload", sa.JSON(), nullable=False),
        sa.Column("status", summary_status, nullable=False),
        sa.Column("change_note", sa.String(500)),
        sa.Column(
            "edited_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("summary_id", "revision_number"),
    )
    for col in ("organization_id", "summary_id", "status"):
        op.create_index(
            f"ix_interview_summary_revisions_{col}", "interview_summary_revisions", [col]
        )


def downgrade() -> None:
    op.drop_table("interview_summary_revisions")
    op.drop_table("interview_summaries")
    bind = op.get_bind()
    sa.Enum(name="interview_summary_status").drop(bind, checkfirst=True)
