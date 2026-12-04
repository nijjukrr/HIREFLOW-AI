"""Add availability, conflict-safe bookings, and scheduling history."""

import sqlalchemy as sa
from alembic import op

revision = "0013_scheduling"
down_revision = "0012_live_orchestration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    booking_status = sa.Enum(
        "proposed",
        "confirmed",
        "rescheduled",
        "cancelled",
        "completed",
        name="booking_status",
    )
    op.create_table(
        "interview_availability_slots",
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
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(80), nullable=False),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_by", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "organization_id", "session_id", "start_at", "end_at", name="uq_slot_session_time"
        ),
    )
    for column in ("organization_id", "session_id", "start_at", "end_at"):
        op.create_index(
            f"ix_interview_availability_slots_{column}",
            "interview_availability_slots",
            [column],
        )

    op.create_table(
        "interview_bookings",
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
        sa.Column(
            "candidate_id",
            sa.String(36),
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "slot_id",
            sa.String(36),
            sa.ForeignKey("interview_availability_slots.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "replaces_booking_id",
            sa.String(36),
            sa.ForeignKey("interview_bookings.id", ondelete="RESTRICT"),
        ),
        sa.Column("status", booking_status, nullable=False),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(80), nullable=False),
        sa.Column("created_by_source", sa.String(40), nullable=False),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_by_source", sa.String(40)),
        sa.Column("cancelled_by", sa.String(36), sa.ForeignKey("users.id")),
        sa.Column("cancellation_reason", sa.String(500)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in (
        "organization_id",
        "session_id",
        "invitation_id",
        "candidate_id",
        "slot_id",
        "replaces_booking_id",
        "status",
        "scheduled_start",
    ):
        op.create_index(f"ix_interview_bookings_{column}", "interview_bookings", [column])
    active = sa.text("status IN ('proposed', 'confirmed')")
    op.create_index(
        "uq_active_booking_slot",
        "interview_bookings",
        ["slot_id"],
        unique=True,
        postgresql_where=active,
        sqlite_where=active,
    )
    op.create_index(
        "uq_active_booking_session",
        "interview_bookings",
        ["session_id"],
        unique=True,
        postgresql_where=active,
        sqlite_where=active,
    )

    op.create_table(
        "interview_booking_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "organization_id",
            sa.String(36),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "invitation_id",
            sa.String(36),
            sa.ForeignKey("interview_invitations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "booking_id",
            sa.String(36),
            sa.ForeignKey("interview_bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("actor_source", sa.String(40), nullable=False),
        sa.Column("actor_id", sa.String(36)),
        sa.Column("request_id", sa.String(100)),
        sa.Column("idempotency_digest", sa.String(64), unique=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in (
        "organization_id",
        "invitation_id",
        "booking_id",
        "event_type",
        "idempotency_digest",
    ):
        op.create_index(
            f"ix_interview_booking_events_{column}", "interview_booking_events", [column]
        )


def downgrade() -> None:
    op.drop_table("interview_booking_events")
    op.drop_index("uq_active_booking_session", table_name="interview_bookings")
    op.drop_index("uq_active_booking_slot", table_name="interview_bookings")
    op.drop_table("interview_bookings")
    op.drop_table("interview_availability_slots")
    sa.Enum(name="booking_status").drop(op.get_bind(), checkfirst=True)
