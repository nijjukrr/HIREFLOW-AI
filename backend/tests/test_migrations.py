import ast
import hashlib
import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from backend.app.core.config import get_settings
from backend.app.db.migration_compat import normalize_legacy_revisions

REPO_ROOT = Path(__file__).resolve().parents[2]
VERSIONS_DIR = Path(__file__).parents[1] / "alembic" / "versions"


def _migration_metadata() -> list[tuple[str, str | None]]:
    migrations = []
    for migration_path in sorted(VERSIONS_DIR.glob("*.py")):
        tree = ast.parse(migration_path.read_text(encoding="utf-8"))
        values: dict[str, str | None] = {}
        for node in tree.body:
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in {"revision", "down_revision"}:
                values[target.id] = ast.literal_eval(node.value)
        migrations.append((values["revision"], values["down_revision"]))
    return migrations


def test_revision_ids_fit_alembic_version_column_and_form_valid_chain():
    migrations = _migration_metadata()
    revisions = [revision for revision, _ in migrations]

    assert all(len(revision) <= 32 for revision in revisions)
    assert len(revisions) == len(set(revisions))
    assert sum(down_revision is None for _, down_revision in migrations) == 1
    assert all(
        down_revision is None or down_revision in revisions for _, down_revision in migrations
    )

    script = ScriptDirectory.from_config(Config(str(REPO_ROOT / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1
    walked = [rev.revision for rev in script.walk_revisions()]
    assert all(len(revision) <= 32 for revision in walked)
    assert set(walked) == set(revisions)


def test_released_long_revision_is_remapped_for_existing_databases():
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
            connection.execute(
                text("INSERT INTO alembic_version VALUES (:revision)"),
                {"revision": "0003_foundation_constraint_alignment"},
            )
            connection.commit()

            normalize_legacy_revisions(connection)

            assert not connection.in_transaction()
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "0003_constraint_alignment"
            )
    finally:
        engine.dispose()


def test_compatibility_check_leaves_new_database_outside_transaction():
    engine = create_engine("sqlite://")
    try:
        with engine.connect() as connection:
            normalize_legacy_revisions(connection)

            assert not connection.in_transaction()
    finally:
        engine.dispose()


def test_alembic_upgrade_head_commits_schema_and_version(tmp_path, monkeypatch):
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    get_settings.cache_clear()
    try:
        command.upgrade(Config(str(REPO_ROOT / "alembic.ini")), "head")
        engine = create_engine(db_url)
        try:
            with engine.connect() as connection:
                assert inspect(connection).has_table("alembic_version")
                assert inspect(connection).has_table("organizations")
                assert inspect(connection).has_table("assessment_reviews")
                assert inspect(connection).has_table("interview_audio_assets")
                assert inspect(connection).has_table("interview_transcript_segments")
                assert inspect(connection).has_table("interview_answer_evidence_runs")
                assert inspect(connection).has_table("interview_answer_findings")
                assert inspect(connection).has_table("interview_summaries")
                assert inspect(connection).has_table("interview_summary_revisions")
                assert inspect(connection).has_table("interview_invitations")
                assert inspect(connection).has_table("candidate_access_sessions")
                assert inspect(connection).has_table("consent_notices")
                assert inspect(connection).has_table("notification_outbox")
                assert inspect(connection).has_table("invitation_audit_events")
                assert inspect(connection).has_table("interview_live_runs")
                assert inspect(connection).has_table("interview_question_progress")
                assert inspect(connection).has_table("interview_availability_slots")
                assert inspect(connection).has_table("interview_bookings")
                assert inspect(connection).has_table("interview_booking_events")
                assert inspect(connection).has_table("evaluation_experiments")
                assert inspect(connection).has_table("evaluation_experiment_runs")
                assert inspect(connection).has_table("evaluation_experiment_events")
                assert inspect(connection).has_table("workflow_executions")
                assert inspect(connection).has_table("workflow_execution_events")
                invitation_columns = {
                    item["name"]: item
                    for item in inspect(connection).get_columns("interview_invitations")
                }
                assert invitation_columns["organization_id"]["nullable"] is False
                assert invitation_columns["token_digest"]["nullable"] is False
                assert invitation_columns["revoked_at"]["nullable"] is True
                invitation_indexes = {
                    item["name"]
                    for item in inspect(connection).get_indexes("interview_invitations")
                }
                assert "ix_interview_invitations_status" in invitation_indexes
                assert "ix_interview_invitations_expires_at" in invitation_indexes
                notice = (
                    connection.execute(
                        text(
                            "SELECT version, title, body, purposes, content_checksum "
                            "FROM consent_notices WHERE version = :version"
                        ),
                        {"version": "interview-processing-v1"},
                    )
                    .mappings()
                    .one()
                )
                purposes = json.loads(notice["purposes"])
                expected_checksum = hashlib.sha256(
                    (
                        notice["version"]
                        + "\n"
                        + notice["title"]
                        + "\n"
                        + notice["body"]
                        + "\n"
                        + "\n".join(purposes)
                    ).encode()
                ).hexdigest()
                assert notice["content_checksum"] == expected_checksum
                assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                    "0015_execution_audit"
                )
                assert inspect(connection).has_table("interview_sessions")
                assert inspect(connection).has_table("interview_question_revisions")
            command.downgrade(Config(str(REPO_ROOT / "alembic.ini")), "0011_candidate_invites")
            with engine.connect() as connection:
                assert not inspect(connection).has_table("interview_live_runs")
                assert not inspect(connection).has_table("interview_question_progress")
                assert inspect(connection).has_table("interview_invitations")
                assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                    "0011_candidate_invites"
                )
            command.downgrade(
                Config(str(REPO_ROOT / "alembic.ini")), "0010_interview_configuration"
            )
            with engine.connect() as connection:
                assert not inspect(connection).has_table("interview_invitations")
                assert not inspect(connection).has_table("invitation_audit_events")
                assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                    "0010_interview_configuration"
                )
        finally:
            engine.dispose()
    finally:
        get_settings.cache_clear()
