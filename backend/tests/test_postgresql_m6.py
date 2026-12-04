import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import get_settings
from backend.app.db.models import (
    Candidate,
    CandidateAccessSession,
    ConsentNotice,
    EvaluationConfiguration,
    InterviewInvitation,
    InterviewSession,
    InvitationStatus,
    Job,
    Membership,
    Organization,
    ResumeDocument,
    ResumeStatus,
    ResumeVersion,
    Role,
    User,
    new_id,
)
from backend.app.invitations.service import (
    create_invitation,
    new_secret,
    redeem_invitation,
    token_digest,
)

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "")
ISOLATED = os.getenv("TEST_POSTGRES_ISOLATED") == "1"
if not POSTGRES_URL or not ISOLATED or "test" not in (make_url(POSTGRES_URL).database or ""):
    pytest.skip(
        "isolated PostgreSQL requires TEST_POSTGRES_URL pointing to a test database and "
        "TEST_POSTGRES_ISOLATED=1",
        allow_module_level=True,
    )

REPO_ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def pg_engine():
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = POSTGRES_URL
    get_settings.cache_clear()
    config = Config(str(REPO_ROOT / "alembic.ini"))
    command.upgrade(config, "head")
    engine = create_engine(POSTGRES_URL, pool_pre_ping=True)
    try:
        yield engine, config
    finally:
        engine.dispose()
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
        get_settings.cache_clear()


def _seed_session(session_factory):
    suffix = new_id()[:8]
    with session_factory() as db:
        organization = Organization(name=f"M6 {suffix}", slug=f"m6-{suffix}")
        user = User(
            email=f"m6-{suffix}@example.com",
            full_name="Synthetic M6 Owner",
            password_hash="not-used",
        )
        db.add_all([organization, user])
        db.flush()
        db.add(Membership(user_id=user.id, organization_id=organization.id, role=Role.owner))
        job = Job(
            organization_id=organization.id,
            title="Synthetic Reliability Engineer",
            location=None,
            description="Synthetic PostgreSQL concurrency fixture",
            created_by=user.id,
        )
        candidate = Candidate(
            organization_id=organization.id,
            display_name="Synthetic Candidate",
            created_by=user.id,
        )
        db.add_all([job, candidate])
        db.flush()
        document = ResumeDocument(organization_id=organization.id, candidate_id=candidate.id)
        configuration = EvaluationConfiguration(
            organization_id=organization.id,
            job_id=job.id,
            version=1,
            checksum=(suffix * 8)[:64],
            created_by=user.id,
        )
        db.add_all([document, configuration])
        db.flush()
        resume = ResumeVersion(
            organization_id=organization.id,
            document_id=document.id,
            candidate_id=candidate.id,
            version_number=1,
            original_filename="synthetic.pdf",
            media_type="application/pdf",
            size_bytes=100,
            content_hash=("a" + suffix * 8)[:64].ljust(64, "0"),
            storage_key=f"synthetic/{suffix}.pdf",
            status=ResumeStatus.completed,
            uploaded_by=user.id,
        )
        db.add(resume)
        db.flush()
        interview = InterviewSession(
            organization_id=organization.id,
            candidate_id=candidate.id,
            job_id=job.id,
            configuration_id=configuration.id,
            resume_version_id=resume.id,
            stage="Synthetic concurrency verification",
            created_by=user.id,
        )
        db.add(interview)
        db.commit()
        return interview.id, organization.id, candidate.id, user.id


def _new_invitation(session_factory, interview_id, organization_id, candidate_id, user_id):
    raw_token = new_secret()
    with session_factory() as db:
        notice = db.scalar(
            select(ConsentNotice).where(ConsentNotice.version == "interview-processing-v1")
        )
        invitation = InterviewInvitation(
            organization_id=organization_id,
            session_id=interview_id,
            candidate_id=candidate_id,
            consent_notice_id=notice.id,
            token_digest=token_digest(raw_token),
            destination_email_normalized="synthetic@example.com",
            destination_email_hash=token_digest("synthetic@example.com"),
            status=InvitationStatus.pending,
            expires_at=__import__("datetime").datetime.now(__import__("datetime").UTC)
            + __import__("datetime").timedelta(hours=1),
            created_by=user_id,
        )
        db.add(invitation)
        db.commit()
        return invitation.id, raw_token


def test_postgresql_migration_chain_upgrade_downgrade_reupgrade(pg_engine):
    engine, config = pg_engine
    inspector = inspect(engine)
    assert inspector.has_table("interview_invitations")
    assert inspector.has_table("candidate_access_sessions")
    assert inspector.has_table("invitation_audit_events")
    assert inspector.has_table("interview_live_runs")
    token_uniques = inspector.get_unique_constraints("interview_invitations")
    assert any("token_digest" in item["column_names"] for item in token_uniques)

    command.downgrade(config, "0010_interview_configuration")
    assert not inspect(engine).has_table("interview_invitations")
    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
            "0015_execution_audit"
        )


def test_postgresql_concurrent_redemption_and_reissue(pg_engine):
    engine, _ = pg_engine
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    interview_id, organization_id, candidate_id, user_id = _seed_session(session_factory)
    invitation_id, raw_token = _new_invitation(
        session_factory, interview_id, organization_id, candidate_id, user_id
    )
    barrier = threading.Barrier(2)

    def redeem_once():
        with session_factory() as db:
            barrier.wait()
            try:
                redeem_invitation(db, raw_token)
                return 200
            except HTTPException as exc:
                db.rollback()
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = sorted([executor.submit(redeem_once), executor.submit(redeem_once)], key=id)
        statuses = sorted(item.result(timeout=10) for item in outcomes)
    assert statuses == [200, 410]
    with session_factory() as db:
        assert (
            db.scalar(
                select(func.count(CandidateAccessSession.id)).where(
                    CandidateAccessSession.invitation_id == invitation_id
                )
            )
            == 1
        )

    second_id, second_token = _new_invitation(
        session_factory, interview_id, organization_id, candidate_id, user_id
    )
    barrier = threading.Barrier(2)

    def redeem_old():
        with session_factory() as db:
            barrier.wait()
            try:
                redeem_invitation(db, second_token)
                return "redeemed"
            except HTTPException:
                db.rollback()
                return "unavailable"

    def replace_old():
        with session_factory() as db:
            interview = db.get(InterviewSession, interview_id)
            barrier.wait()
            _, replacement_token = create_invitation(
                db,
                session=interview,
                actor_id=user_id,
                delivery_email="replacement@example.com",
                expires_in_hours=1,
                notice_version="interview-processing-v1",
            )
            return replacement_token

    with ThreadPoolExecutor(max_workers=2) as executor:
        redeemed = executor.submit(redeem_old)
        replacement = executor.submit(replace_old)
        redeemed.result(timeout=10)
        assert replacement.result(timeout=10)

    with session_factory() as db:
        active_invitations = db.scalars(
            select(InterviewInvitation).where(
                InterviewInvitation.session_id == interview_id,
                InterviewInvitation.status.in_(
                    [InvitationStatus.pending, InvitationStatus.redeemed]
                ),
            )
        ).all()
        assert len(active_invitations) == 1
        old = db.get(InterviewInvitation, second_id)
        assert old.status == InvitationStatus.revoked
        active_sessions = db.scalar(
            select(func.count(CandidateAccessSession.id)).where(
                CandidateAccessSession.invitation_id == second_id,
                CandidateAccessSession.revoked_at.is_(None),
            )
        )
        assert active_sessions == 0
