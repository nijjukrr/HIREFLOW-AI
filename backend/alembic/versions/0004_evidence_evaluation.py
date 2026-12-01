"""Add versioned job criteria, evaluations, evidence snapshots, and reviews."""

import sqlalchemy as sa
from alembic import op

revision = "0004_evidence_evaluation"
down_revision = "0003_foundation_constraint_alignment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    criterion_category = sa.Enum(
        "skill",
        "experience",
        "education",
        "project",
        "technical",
        "domain",
        name="criterion_category",
    )
    evidence_state = sa.Enum(
        "demonstrated",
        "partially_demonstrated",
        "not_evidenced",
        "requires_human_verification",
        name="evidence_state",
    )
    corrected_state = sa.Enum(
        "demonstrated",
        "partially_demonstrated",
        "not_evidenced",
        "requires_human_verification",
        name="corrected_evidence_state",
    )
    op.create_table(
        "evaluation_configurations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("job_id", "version", name="uq_evaluation_config_job_version"),
    )
    op.create_index(
        "ix_evaluation_configurations_organization_id",
        "evaluation_configurations",
        ["organization_id"],
    )
    op.create_index("ix_evaluation_configurations_job_id", "evaluation_configurations", ["job_id"])
    op.create_table(
        "evaluation_criteria",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "configuration_id",
            sa.String(36),
            sa.ForeignKey("evaluation_configurations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("criterion_key", sa.String(36), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", criterion_category, nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.Column("terms", sa.JSON(), nullable=False),
        sa.Column("related_terms", sa.JSON(), nullable=False),
        sa.Column("minimum_years", sa.Float()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("configuration_id", "criterion_key", name="uq_config_criterion_key"),
    )
    op.create_index(
        "ix_evaluation_criteria_organization_id", "evaluation_criteria", ["organization_id"]
    )
    op.create_index(
        "ix_evaluation_criteria_configuration_id", "evaluation_criteria", ["configuration_id"]
    )
    op.create_index(
        "ix_evaluation_criteria_criterion_key", "evaluation_criteria", ["criterion_key"]
    )
    op.create_table(
        "candidate_evaluations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id", sa.String(36), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "candidate_id",
            sa.String(36),
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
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
        sa.Column("engine_version", sa.String(80), nullable=False),
        sa.Column("embedding_model", sa.String(120), nullable=False),
        sa.Column("total_score", sa.Float()),
        sa.Column("evidence_coverage", sa.Float(), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("quality_metrics", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "candidate_id",
            "job_id",
            "configuration_id",
            "resume_version_id",
            "engine_version",
            name="uq_reproducible_candidate_evaluation",
        ),
    )
    for column in (
        "organization_id",
        "job_id",
        "candidate_id",
        "configuration_id",
        "resume_version_id",
    ):
        op.create_index(f"ix_candidate_evaluations_{column}", "candidate_evaluations", [column])
    op.create_table(
        "criterion_assessments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_id",
            sa.String(36),
            sa.ForeignKey("candidate_evaluations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "criterion_id",
            sa.String(36),
            sa.ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("original_state", evidence_state, nullable=False),
        sa.Column("original_score", sa.Float()),
        sa.Column("uncertainty", sa.Float(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("match_method", sa.String(80), nullable=False),
        sa.Column("semantic_similarity", sa.Float()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("evaluation_id", "criterion_id", name="uq_evaluation_criterion"),
    )
    for column in ("organization_id", "evaluation_id", "criterion_id"):
        op.create_index(f"ix_criterion_assessments_{column}", "criterion_assessments", [column])
    op.create_table(
        "assessment_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assessment_id",
            sa.String(36),
            sa.ForeignKey("criterion_assessments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "evidence_span_id",
            sa.String(36),
            sa.ForeignKey("evidence_spans.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("field_path", sa.String(200), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("snippet", sa.String(500), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("match_type", sa.String(40), nullable=False),
        sa.Column("similarity", sa.Float()),
    )
    for column in ("organization_id", "assessment_id", "evidence_span_id", "resume_version_id"):
        op.create_index(f"ix_assessment_evidence_{column}", "assessment_evidence", [column])
    op.create_table(
        "assessment_reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assessment_id",
            sa.String(36),
            sa.ForeignKey("criterion_assessments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reviewer_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("corrected_state", corrected_state),
        sa.Column("corrected_score", sa.Float()),
        sa.Column("marked_for_verification", sa.Boolean(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("organization_id", "assessment_id", "reviewer_id"):
        op.create_index(f"ix_assessment_reviews_{column}", "assessment_reviews", [column])


def downgrade() -> None:
    op.drop_table("assessment_reviews")
    op.drop_table("assessment_evidence")
    op.drop_table("criterion_assessments")
    op.drop_table("candidate_evaluations")
    op.drop_table("evaluation_criteria")
    op.drop_table("evaluation_configurations")
    bind = op.get_bind()
    sa.Enum(name="corrected_evidence_state").drop(bind, checkfirst=True)
    sa.Enum(name="evidence_state").drop(bind, checkfirst=True)
    sa.Enum(name="criterion_category").drop(bind, checkfirst=True)
