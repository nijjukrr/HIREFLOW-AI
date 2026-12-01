from types import SimpleNamespace
from unittest.mock import Mock

from celery.contrib.testing.worker import start_worker
from sqlalchemy.orm import sessionmaker

from backend.app.db.models import ResumeStatus, ResumeVersion
from backend.app.resumes import service
from backend.app.tasks import celery_app, process_resume_task


def test_non_eager_enqueue_dispatches_background_task(monkeypatch, db):
    dispatch = Mock()
    monkeypatch.setattr(service, "get_settings", lambda: SimpleNamespace(task_always_eager=False))
    service.enqueue_resume_processing(db, "resume-version", dispatch=dispatch)
    dispatch.assert_called_once_with("resume-version")


def test_celery_worker_processes_queued_resume(
    monkeypatch, registered_client, db, synthetic_pdf
):
    client, headers = registered_client
    uploaded = client.post(
        "/api/v1/candidates/resumes",
        headers=headers,
        files={"file": ("worker-resume.pdf", synthetic_pdf, "application/pdf")},
    ).json()
    version = db.get(ResumeVersion, uploaded["resume_version_id"])
    db.delete(version.profiles[0])
    version.status = ResumeStatus.queued
    version.attempt_count = 0
    db.commit()

    worker_sessions = sessionmaker(
        bind=db.get_bind(), autoflush=False, expire_on_commit=False
    )
    monkeypatch.setattr(service, "SessionLocal", worker_sessions)
    celery_app.conf.update(
        broker_url="memory://",
        result_backend="cache+memory://",
        task_always_eager=False,
        task_store_eager_result=True,
    )
    with start_worker(celery_app, pool="solo", perform_ping_check=False):
        result = process_resume_task.apply_async(args=[version.id]).get(timeout=10)
    db.expire_all()
    assert result["status"] == "completed"
    assert db.get(ResumeVersion, version.id).status == ResumeStatus.completed

