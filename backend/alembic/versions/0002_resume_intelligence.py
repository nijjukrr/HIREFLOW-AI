"""Add candidates, resume versions, profiles, evidence, and processing history."""

import sqlalchemy as sa
from alembic import op

revision = "0002_resume_intelligence"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    resume_status = sa.Enum(
        "queued", "processing", "completed", "failed", name="resume_status"
    )
    event_status = sa.Enum(
        "queued", "processing", "completed", "failed", name="resume_event_status"
    )
    op.create_table(
        "candidates",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_candidates_organization_id", "candidates", ["organization_id"])
    op.create_table(
        "resume_documents",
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
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_resume_documents_organization_id", "resume_documents", ["organization_id"]
    )
    op.create_index("ix_resume_documents_candidate_id", "resume_documents", ["candidate_id"])
    op.create_table(
        "resume_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            sa.String(36),
            sa.ForeignKey("resume_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "candidate_id",
            sa.String(36),
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("media_type", sa.String(120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("status", resume_status, nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer()),
        sa.Column("error_code", sa.String(80)),
        sa.Column("last_error", sa.String(500)),
        sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("organization_id", "content_hash", name="uq_resume_org_hash"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_resume_document_version"),
    )
    op.create_index("ix_resume_versions_organization_id", "resume_versions", ["organization_id"])
    op.create_index("ix_resume_versions_document_id", "resume_versions", ["document_id"])
    op.create_index("ix_resume_versions_candidate_id", "resume_versions", ["candidate_id"])
    op.create_index("ix_resume_versions_content_hash", "resume_versions", ["content_hash"])
    op.create_index("ix_resume_versions_status", "resume_versions", ["status"])
    op.create_table(
        "candidate_profile_versions",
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
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.String(32), nullable=False),
        sa.Column("extractor_name", sa.String(80), nullable=False),
        sa.Column("profile_data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "resume_version_id", "schema_version", name="uq_profile_resume_schema"
        ),
    )
    op.create_index(
        "ix_candidate_profile_versions_organization_id",
        "candidate_profile_versions",
        ["organization_id"],
    )
    op.create_index(
        "ix_candidate_profile_versions_candidate_id",
        "candidate_profile_versions",
        ["candidate_id"],
    )
    op.create_index(
        "ix_candidate_profile_versions_resume_version_id",
        "candidate_profile_versions",
        ["resume_version_id"],
    )
    op.create_table(
        "evidence_spans",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "profile_id",
            sa.String(36),
            sa.ForeignKey("candidate_profile_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("field_path", sa.String(200), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("snippet", sa.String(500), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("uncertainty", sa.Float(), nullable=False),
    )
    op.create_index("ix_evidence_spans_organization_id", "evidence_spans", ["organization_id"])
    op.create_index("ix_evidence_spans_resume_version_id", "evidence_spans", ["resume_version_id"])
    op.create_index("ix_evidence_spans_profile_id", "evidence_spans", ["profile_id"])
    op.create_table(
        "resume_processing_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", event_status, nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_resume_processing_events_organization_id",
        "resume_processing_events",
        ["organization_id"],
    )
    op.create_index(
        "ix_resume_processing_events_resume_version_id",
        "resume_processing_events",
        ["resume_version_id"],
    )


def downgrade() -> None:
    op.drop_table("resume_processing_events")
    op.drop_table("evidence_spans")
    op.drop_table("candidate_profile_versions")
    op.drop_table("resume_versions")
    op.drop_table("resume_documents")
    op.drop_table("candidates")
    bind = op.get_bind()
    sa.Enum(name="resume_event_status").drop(bind, checkfirst=True)
    sa.Enum(name="resume_status").drop(bind, checkfirst=True)

