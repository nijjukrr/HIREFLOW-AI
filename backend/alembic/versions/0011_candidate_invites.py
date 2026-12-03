"""Add candidate invitations, access sessions, notices, and explicit consent decisions."""

import hashlib
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0011_candidate_invites"
down_revision = "0010_interview_configuration"
branch_labels = None
depends_on = None

NOTICE_ID = "00000000-0000-4000-8000-000000000011"
NOTICE_VERSION = "interview-processing-v1"
NOTICE_TITLE = "Interview recording and AI processing consent"
NOTICE_BODY = (
    "HireFlow may record interview audio, transcribe speech, analyze answer evidence, and generate "
    "an interview summary for authorized recruiters. Declining does not automatically reject you. "
    "You may revoke consent; future processing stops and existing audio and derived interview "
    "content is deleted or redacted according to the product's existing revocation process."
)
NOTICE_PURPOSES = [
    "audio_recording",
    "speech_transcription",
    "ai_answer_evidence",
    "interview_summary",
    "authorized_recruiter_review",
]


def upgrade() -> None:
    invitation_status = sa.Enum(
        "pending",
        "redeemed",
        "accepted",
        "declined",
        "revoked",
        "expired",
        name="invitation_status",
    )
    consent_decision = sa.Enum("accepted", "declined", "revoked", name="consent_decision")
    consent_source = sa.Enum("candidate_self_service", "recruiter_attested", name="consent_source")
    notification_status = sa.Enum("queued", "sent", "failed", name="notification_status")

    op.create_table(
        "consent_notices",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("version", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("purposes", sa.JSON(), nullable=False),
        sa.Column("content_checksum", sa.String(64), nullable=False, unique=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_consent_notices_version", "consent_notices", ["version"])

    op.create_table(
        "interview_invitations",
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
            "candidate_id",
            sa.String(36),
            sa.ForeignKey("candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "consent_notice_id",
            sa.String(36),
            sa.ForeignKey("consent_notices.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("destination_email_normalized", sa.String(320), nullable=False),
        sa.Column("destination_email_hash", sa.String(64), nullable=False),
        sa.Column("status", invitation_status, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("redeemed_at", sa.DateTime(timezone=True)),
        sa.Column("invitation_accepted_at", sa.DateTime(timezone=True)),
        sa.Column("invitation_declined_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("revocation_reason", sa.String(500)),
        sa.Column(
            "created_by",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in (
        "organization_id",
        "session_id",
        "candidate_id",
        "consent_notice_id",
        "token_digest",
        "destination_email_hash",
        "status",
        "expires_at",
    ):
        op.create_index(f"ix_interview_invitations_{column}", "interview_invitations", [column])

    op.create_table(
        "candidate_access_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "invitation_id",
            sa.String(36),
            sa.ForeignKey("interview_invitations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("session_token_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_token_digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("invitation_id", "session_token_digest", "expires_at"):
        op.create_index(
            f"ix_candidate_access_sessions_{column}", "candidate_access_sessions", [column]
        )

    op.create_table(
        "notification_outbox",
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
        sa.Column("destination_email", sa.String(320), nullable=False),
        sa.Column("template_name", sa.String(80), nullable=False),
        sa.Column("safe_payload", sa.JSON(), nullable=False),
        sa.Column("status", notification_status, nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
    )
    for column in ("organization_id", "invitation_id", "status"):
        op.create_index(f"ix_notification_outbox_{column}", "notification_outbox", [column])

    op.create_table(
        "invitation_audit_events",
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
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("actor_source", sa.String(40), nullable=False),
        sa.Column("actor_id", sa.String(36)),
        sa.Column("request_id", sa.String(100)),
        sa.Column("notice_version", sa.String(40)),
        sa.Column("notice_checksum", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("organization_id", "invitation_id", "event_type"):
        op.create_index(f"ix_invitation_audit_events_{column}", "invitation_audit_events", [column])

    checksum = hashlib.sha256(
        (
            NOTICE_VERSION
            + "\n"
            + NOTICE_TITLE
            + "\n"
            + NOTICE_BODY
            + "\n"
            + "\n".join(NOTICE_PURPOSES)
        ).encode()
    ).hexdigest()
    now = datetime.now(UTC)
    op.bulk_insert(
        sa.table(
            "consent_notices",
            sa.column("id", sa.String),
            sa.column("version", sa.String),
            sa.column("title", sa.String),
            sa.column("body", sa.Text),
            sa.column("purposes", sa.JSON),
            sa.column("content_checksum", sa.String),
            sa.column("effective_at", sa.DateTime(timezone=True)),
            sa.column("created_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": NOTICE_ID,
                "version": NOTICE_VERSION,
                "title": NOTICE_TITLE,
                "body": NOTICE_BODY,
                "purposes": NOTICE_PURPOSES,
                "content_checksum": checksum,
                "effective_at": now,
                "created_at": now,
            }
        ],
    )

    bind = op.get_bind()
    consent_decision.create(bind, checkfirst=True)
    consent_source.create(bind, checkfirst=True)

    with op.batch_alter_table("interview_consents") as batch:
        batch.add_column(
            sa.Column("decision", consent_decision, nullable=False, server_default="accepted")
        )
        batch.add_column(
            sa.Column("source", consent_source, nullable=False, server_default="recruiter_attested")
        )
        batch.add_column(sa.Column("notice_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("invitation_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("candidate_attested_at", sa.DateTime(timezone=True)))
        batch.alter_column("recorded_by", existing_type=sa.String(36), nullable=True)
        batch.create_foreign_key("fk_consent_notice", "consent_notices", ["notice_id"], ["id"])
        batch.create_foreign_key(
            "fk_consent_invitation", "interview_invitations", ["invitation_id"], ["id"]
        )
        batch.create_index("ix_interview_consents_notice_id", ["notice_id"])
        batch.create_index("ix_interview_consents_invitation_id", ["invitation_id"])


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE interview_consents SET recorded_by = "
            "(SELECT created_by FROM interview_sessions "
            "WHERE interview_sessions.id = interview_consents.session_id) "
            "WHERE recorded_by IS NULL"
        )
    )
    with op.batch_alter_table("interview_consents") as batch:
        batch.drop_index("ix_interview_consents_invitation_id")
        batch.drop_index("ix_interview_consents_notice_id")
        batch.drop_constraint("fk_consent_invitation", type_="foreignkey")
        batch.drop_constraint("fk_consent_notice", type_="foreignkey")
        batch.drop_column("candidate_attested_at")
        batch.drop_column("invitation_id")
        batch.drop_column("notice_id")
        batch.drop_column("source")
        batch.drop_column("decision")
        batch.alter_column("recorded_by", existing_type=sa.String(36), nullable=False)
    op.drop_table("invitation_audit_events")
    op.drop_table("notification_outbox")
    op.drop_table("candidate_access_sessions")
    op.drop_table("interview_invitations")
    op.drop_table("consent_notices")
    bind = op.get_bind()
    for name in ("notification_status", "consent_source", "consent_decision", "invitation_status"):
        sa.Enum(name=name).drop(bind, checkfirst=True)
