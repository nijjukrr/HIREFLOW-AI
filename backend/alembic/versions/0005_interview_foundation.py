"""Add Interview Intelligence session, consent, preparation, and question history."""

import sqlalchemy as sa
from alembic import op

revision = "0005_interview_foundation"
down_revision = "0004_evidence_evaluation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    interview_status = sa.Enum(
        "draft", "prepared", "ready", "completed", "cancelled", name="interview_status"
    )
    question_status = sa.Enum("proposed", "approved", "retired", name="interview_question_status")
    source_gap_state = sa.Enum(
        "demonstrated",
        "partially_demonstrated",
        "not_evidenced",
        "requires_human_verification",
        name="interview_source_gap_state",
    )
    op.create_table(
        "interview_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "candidate_id",
            sa.String(36),
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "configuration_id",
            sa.String(36),
            sa.ForeignKey("evaluation_configurations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("stage", sa.String(80), nullable=False),
        sa.Column("status", interview_status, nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True)),
        sa.Column("timezone", sa.String(80), nullable=False),
        sa.Column("duration_minutes", sa.Integer()),
        sa.Column("notes", sa.Text()),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    for column in (
        "organization_id",
        "candidate_id",
        "job_id",
        "configuration_id",
        "resume_version_id",
        "status",
    ):
        op.create_index(f"ix_interview_sessions_{column}", "interview_sessions", [column])
    op.create_table(
        "interview_session_interviewers",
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
            "user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("assignment_role", sa.String(32), nullable=False),
        sa.Column(
            "assigned_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "user_id"),
    )
    for column in ("organization_id", "session_id", "user_id"):
        op.create_index(
            f"ix_interview_session_interviewers_{column}",
            "interview_session_interviewers",
            [column],
        )
    op.create_table(
        "interview_consents",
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
        sa.Column("consent_type", sa.String(80), nullable=False),
        sa.Column("notice_version", sa.String(40), nullable=False),
        sa.Column("confirmation_method", sa.String(80), nullable=False),
        sa.Column(
            "recorded_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("revocation_reason", sa.Text()),
    )
    op.create_index(
        "ix_interview_consents_organization_id", "interview_consents", ["organization_id"]
    )
    op.create_index("ix_interview_consents_session_id", "interview_consents", ["session_id"])
    op.create_table(
        "interview_assessment_runs",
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
        sa.Column(
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_id",
            sa.String(36),
            sa.ForeignKey("candidate_evaluations.id", ondelete="SET NULL"),
        ),
        sa.Column("engine_version", sa.String(80), nullable=False),
        sa.Column("input_checksum", sa.String(64), nullable=False),
        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "session_id", "input_checksum", "engine_version", name="uq_interview_run_input"
        ),
    )
    for column in (
        "organization_id",
        "session_id",
        "configuration_id",
        "resume_version_id",
        "evaluation_id",
    ):
        op.create_index(
            f"ix_interview_assessment_runs_{column}", "interview_assessment_runs", [column]
        )
    op.create_table(
        "interview_questions",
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
            "assessment_run_id",
            sa.String(36),
            sa.ForeignKey("interview_assessment_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "criterion_id",
            sa.String(36),
            sa.ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(40), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("source_gap_state", source_gap_state, nullable=False),
        sa.Column("supporting_evidence_ids", sa.JSON(), nullable=False),
        sa.Column("current_revision_number", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("assessment_run_id", "criterion_id"),
    )
    for column in ("organization_id", "session_id", "assessment_run_id", "criterion_id"):
        op.create_index(f"ix_interview_questions_{column}", "interview_questions", [column])
    op.create_table(
        "interview_question_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.String(36),
            sa.ForeignKey("interview_questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("status", question_status, nullable=False),
        sa.Column("change_note", sa.String(500)),
        sa.Column(
            "edited_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("question_id", "revision_number"),
    )
    for column in ("organization_id", "question_id", "status"):
        op.create_index(
            f"ix_interview_question_revisions_{column}", "interview_question_revisions", [column]
        )


def downgrade() -> None:
    op.drop_table("interview_question_revisions")
    op.drop_table("interview_questions")
    op.drop_table("interview_assessment_runs")
    op.drop_table("interview_consents")
    op.drop_table("interview_session_interviewers")
    op.drop_table("interview_sessions")
    bind = op.get_bind()
    sa.Enum(name="interview_source_gap_state").drop(bind, checkfirst=True)
    sa.Enum(name="interview_question_status").drop(bind, checkfirst=True)
    sa.Enum(name="interview_status").drop(bind, checkfirst=True)
