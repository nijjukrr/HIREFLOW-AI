"""Add persistent candidate live-interview progression."""

import sqlalchemy as sa
from alembic import op

revision = "0012_live_orchestration"
down_revision = "0011_candidate_invites"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run_status = sa.Enum(
        "in_progress", "completed", "recovery_required", name="live_interview_status"
    )
    question_state = sa.Enum(
        "pending",
        "active",
        "answered",
        "skipped",
        "recovery_required",
        name="live_question_state",
    )
    op.create_table(
        "interview_live_runs",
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
            "invitation_id",
            sa.String(36),
            sa.ForeignKey("interview_invitations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", run_status, nullable=False),
        sa.Column("current_position", sa.Integer(), nullable=False),
        sa.Column("approved_question_count", sa.Integer(), nullable=False),
        sa.Column("interview_type", sa.String(40), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("competency_ids", sa.JSON(), nullable=False),
        sa.Column("max_follow_up_questions", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("invitation_id", name="uq_live_run_invitation"),
    )
    for column in ("organization_id", "session_id", "invitation_id", "status"):
        op.create_index(f"ix_interview_live_runs_{column}", "interview_live_runs", [column])

    op.create_table(
        "interview_question_progress",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "live_run_id",
            sa.String(36),
            sa.ForeignKey("interview_live_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.String(36),
            sa.ForeignKey("interview_questions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "question_revision_id",
            sa.String(36),
            sa.ForeignKey("interview_question_revisions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("state", question_state, nullable=False),
        sa.Column(
            "audio_asset_id",
            sa.String(36),
            sa.ForeignKey("interview_audio_assets.id", ondelete="SET NULL"),
            unique=True,
        ),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("recovery_reason", sa.String(500)),
        sa.Column("activated_at", sa.DateTime(timezone=True)),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.Column("skipped_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("live_run_id", "question_id", name="uq_live_progress_question"),
        sa.UniqueConstraint("live_run_id", "position", name="uq_live_progress_position"),
    )
    for column in (
        "organization_id",
        "live_run_id",
        "question_id",
        "question_revision_id",
        "state",
        "audio_asset_id",
    ):
        op.create_index(
            f"ix_interview_question_progress_{column}", "interview_question_progress", [column]
        )


def downgrade() -> None:
    op.drop_table("interview_question_progress")
    op.drop_table("interview_live_runs")
    bind = op.get_bind()
    sa.Enum(name="live_question_state").drop(bind, checkfirst=True)
    sa.Enum(name="live_interview_status").drop(bind, checkfirst=True)
