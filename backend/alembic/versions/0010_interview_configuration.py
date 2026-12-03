"""Add explicit interview preparation configuration."""

import sqlalchemy as sa
from alembic import op

revision = "0010_interview_configuration"
down_revision = "0009_interview_summaries"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "interview_sessions",
        sa.Column("interview_type", sa.String(40), nullable=False, server_default="technical"),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="standard"),
    )
    op.add_column(
        "interview_sessions",
        sa.Column("competency_ids", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )
    op.add_column(
        "interview_sessions",
        sa.Column(
            "max_follow_up_questions",
            sa.Integer(),
            nullable=False,
            server_default="3",
        ),
    )


def downgrade() -> None:
    op.drop_column("interview_sessions", "max_follow_up_questions")
    op.drop_column("interview_sessions", "competency_ids")
    op.drop_column("interview_sessions", "difficulty")
    op.drop_column("interview_sessions", "interview_type")
