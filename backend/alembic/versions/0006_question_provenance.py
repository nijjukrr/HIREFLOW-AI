"""Add question generation provider provenance."""

import sqlalchemy as sa
from alembic import op

revision = "0006_question_provenance"
down_revision = "0005_interview_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = "interview_assessment_runs"
    op.add_column(
        table,
        sa.Column(
            "requested_provider", sa.String(40), nullable=False, server_default="deterministic"
        ),
    )
    op.add_column(
        table,
        sa.Column("provider_name", sa.String(40), nullable=False, server_default="deterministic"),
    )
    op.add_column(table, sa.Column("model_name", sa.String(160)))
    op.add_column(
        table,
        sa.Column(
            "prompt_template_version", sa.String(40), nullable=False, server_default="phase-a-v1"
        ),
    )
    op.add_column(
        table,
        sa.Column(
            "output_schema_version", sa.String(40), nullable=False, server_default="question-set-v1"
        ),
    )
    op.add_column(table, sa.Column("output_checksum", sa.String(64)))
    op.add_column(
        table,
        sa.Column("generation_status", sa.String(40), nullable=False, server_default="completed"),
    )
    op.add_column(
        table, sa.Column("validation_status", sa.String(40), nullable=False, server_default="valid")
    )
    op.add_column(table, sa.Column("latency_ms", sa.Integer()))
    op.add_column(table, sa.Column("input_tokens", sa.Integer()))
    op.add_column(table, sa.Column("output_tokens", sa.Integer()))
    op.add_column(table, sa.Column("fallback_reason", sa.String(500)))
    op.add_column(
        "interview_questions",
        sa.Column(
            "expected_evidence_type",
            sa.String(80),
            nullable=False,
            server_default="candidate_explanation",
        ),
    )
    op.add_column(
        "interview_questions",
        sa.Column(
            "purpose",
            sa.Text(),
            nullable=False,
            server_default="Job-relevant interview preparation",
        ),
    )


def downgrade() -> None:
    op.drop_column("interview_questions", "purpose")
    op.drop_column("interview_questions", "expected_evidence_type")
    table = "interview_assessment_runs"
    for column in (
        "fallback_reason",
        "output_tokens",
        "input_tokens",
        "latency_ms",
        "validation_status",
        "generation_status",
        "output_checksum",
        "output_schema_version",
        "prompt_template_version",
        "model_name",
        "provider_name",
        "requested_provider",
    ):
        op.drop_column(table, column)
