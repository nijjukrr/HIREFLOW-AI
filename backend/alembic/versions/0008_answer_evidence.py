"""Add interview answer evidence runs, findings, and reviews."""

import sqlalchemy as sa
from alembic import op

revision = "0008_answer_evidence"
down_revision = "0007_interview_audio"
branch_labels = None
depends_on = None


def upgrade() -> None:
    finding_state = sa.Enum(
        "direct_evidence",
        "related_evidence",
        "requires_human_verification",
        "not_evidenced",
        name="answer_finding_state",
    )
    review_decision = sa.Enum(
        "accepted",
        "rejected",
        "corrected",
        name="answer_review_decision",
    )

    op.create_table(
        "interview_answer_evidence_runs",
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
            "configuration_id",
            sa.String(36),
            sa.ForeignKey("evaluation_configurations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("engine_version", sa.String(80), nullable=False),
        sa.Column("input_checksum", sa.String(64), nullable=False),
        sa.Column("requested_provider", sa.String(40), nullable=False),
        sa.Column("provider_name", sa.String(40), nullable=False),
        sa.Column("model_name", sa.String(160)),
        sa.Column("prompt_template_version", sa.String(40), nullable=False),
        sa.Column("output_schema_version", sa.String(40), nullable=False),
        sa.Column("output_checksum", sa.String(64)),
        sa.Column("validation_status", sa.String(40), nullable=False),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("fallback_reason", sa.String(500)),
        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "session_id", "configuration_id"):
        op.create_index(
            f"ix_interview_answer_evidence_runs_{col}",
            "interview_answer_evidence_runs",
            [col],
        )

    op.create_table(
        "interview_answer_findings",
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
            "run_id",
            sa.String(36),
            sa.ForeignKey("interview_answer_evidence_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.String(36),
            sa.ForeignKey("interview_questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "criterion_id",
            sa.String(36),
            sa.ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("finding_state", finding_state, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("matched_terms", sa.JSON(), nullable=False),
        sa.Column("matched_related_terms", sa.JSON(), nullable=False),
        sa.Column("missing_terms", sa.JSON(), nullable=False),
        sa.Column("similarity", sa.Float()),
        sa.Column("uncertainty", sa.Float(), nullable=False),
        sa.Column("supporting_segment_ids", sa.JSON(), nullable=False),
        sa.Column("redacted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("run_id", "question_id"),
    )
    for col in (
        "organization_id",
        "session_id",
        "run_id",
        "question_id",
        "criterion_id",
        "finding_state",
    ):
        op.create_index(
            f"ix_interview_answer_findings_{col}",
            "interview_answer_findings",
            [col],
        )

    op.create_table(
        "interview_answer_finding_reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "finding_id",
            sa.String(36),
            sa.ForeignKey("interview_answer_findings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reviewer_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("decision", review_decision, nullable=False),
        sa.Column("corrected_state", finding_state),
        sa.Column("corrected_summary", sa.Text()),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "finding_id"):
        op.create_index(
            f"ix_interview_answer_finding_reviews_{col}",
            "interview_answer_finding_reviews",
            [col],
        )


def downgrade() -> None:
    op.drop_table("interview_answer_finding_reviews")
    op.drop_table("interview_answer_findings")
    op.drop_table("interview_answer_evidence_runs")
    bind = op.get_bind()
    sa.Enum(name="answer_review_decision").drop(bind, checkfirst=True)
    sa.Enum(name="answer_finding_state").drop(bind, checkfirst=True)
