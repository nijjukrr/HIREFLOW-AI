"""Add interview audio assets, transcript segments, revisions, links, and events."""

import sqlalchemy as sa
from alembic import op

revision = "0007_interview_audio"
down_revision = "0006_question_provenance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    audio_status = sa.Enum(
        "queued",
        "processing",
        "completed",
        "failed",
        "purged_on_revocation",
        name="interview_audio_status",
    )
    audio_event_status = sa.Enum(
        "queued",
        "processing",
        "completed",
        "failed",
        "purged_on_revocation",
        name="interview_audio_event_status",
    )
    transcript_status = sa.Enum(
        "proposed",
        "approved",
        "redacted",
        name="interview_transcript_status",
    )

    op.create_table(
        "interview_audio_assets",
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
            "consent_id",
            sa.String(36),
            sa.ForeignKey("interview_consents.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("media_type", sa.String(120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("duration_seconds", sa.Float()),
        sa.Column("sample_rate", sa.Integer()),
        sa.Column("channels", sa.Integer()),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(500)),
        sa.Column("status", audio_status, nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(80)),
        sa.Column("last_error", sa.String(500)),
        sa.Column("model_name", sa.String(160), nullable=False),
        sa.Column("engine_version", sa.String(80), nullable=False),
        sa.Column("language", sa.String(16)),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column(
            "uploaded_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.Column("purged_at", sa.DateTime(timezone=True)),
        sa.Column("purge_reason", sa.String(500)),
        sa.UniqueConstraint(
            "organization_id", "session_id", "content_hash", name="uq_audio_org_sess_hash"
        ),
    )
    for col in ("organization_id", "session_id", "consent_id", "content_hash", "status"):
        op.create_index(f"ix_interview_audio_assets_{col}", "interview_audio_assets", [col])

    op.create_table(
        "interview_audio_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "audio_asset_id",
            sa.String(36),
            sa.ForeignKey("interview_audio_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", audio_event_status, nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "audio_asset_id"):
        op.create_index(f"ix_interview_audio_events_{col}", "interview_audio_events", [col])

    op.create_table(
        "interview_transcript_segments",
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
            "audio_asset_id",
            sa.String(36),
            sa.ForeignKey("interview_audio_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("start_seconds", sa.Float(), nullable=False),
        sa.Column("end_seconds", sa.Float(), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("speaker_label", sa.String(40)),
        sa.Column("uncertainty", sa.Float()),
        sa.Column("current_revision_number", sa.Integer(), nullable=False),
        sa.Column("redacted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("audio_asset_id", "segment_index"),
    )
    for col in ("organization_id", "session_id", "audio_asset_id"):
        op.create_index(
            f"ix_interview_transcript_segments_{col}", "interview_transcript_segments", [col]
        )

    op.create_table(
        "interview_transcript_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "segment_id",
            sa.String(36),
            sa.ForeignKey("interview_transcript_segments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", transcript_status, nullable=False),
        sa.Column("change_note", sa.String(500)),
        sa.Column(
            "edited_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("segment_id", "revision_number"),
    )
    for col in ("organization_id", "segment_id", "status"):
        op.create_index(
            f"ix_interview_transcript_revisions_{col}", "interview_transcript_revisions", [col]
        )

    op.create_table(
        "interview_transcript_links",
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
            "segment_id",
            sa.String(36),
            sa.ForeignKey("interview_transcript_segments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.String(36),
            sa.ForeignKey("interview_questions.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "criterion_id",
            sa.String(36),
            sa.ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "linked_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("note", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ("organization_id", "session_id", "segment_id", "question_id", "criterion_id"):
        op.create_index(
            f"ix_interview_transcript_links_{col}", "interview_transcript_links", [col]
        )


def downgrade() -> None:
    op.drop_table("interview_transcript_links")
    op.drop_table("interview_transcript_revisions")
    op.drop_table("interview_transcript_segments")
    op.drop_table("interview_audio_events")
    op.drop_table("interview_audio_assets")
    bind = op.get_bind()
    sa.Enum(name="interview_transcript_status").drop(bind, checkfirst=True)
    sa.Enum(name="interview_audio_event_status").drop(bind, checkfirst=True)
    sa.Enum(name="interview_audio_status").drop(bind, checkfirst=True)
