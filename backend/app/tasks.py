from celery import Celery

from backend.app.core.config import get_settings

settings = get_settings()
celery_app = Celery("hireflow", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_always_eager=settings.task_always_eager,
    task_eager_propagates=False,
    task_routes={
        "hireflow.transcribe_interview_audio": {"queue": "transcription"},
    },
)


@celery_app.task(name="hireflow.process_resume", bind=True)
def process_resume_task(self, resume_version_id: str) -> dict[str, str]:
    from backend.app.resumes.service import run_worker_attempt

    return run_worker_attempt(resume_version_id, self)


@celery_app.task(name="hireflow.transcribe_interview_audio", bind=True)
def transcribe_interview_audio_task(self, asset_id: str) -> dict[str, str]:
    from backend.app.interviews.transcription import run_transcription_attempt

    result = run_transcription_attempt(asset_id)
    if result.get("status") == "failed":
        countdown = min(60, 2 ** max(0, self.request.retries) * 5)
        raise self.retry(
            exc=RuntimeError("Interview transcription failed"),
            countdown=countdown,
            max_retries=max(0, settings.audio_max_attempts - 1),
        )
    return result


@celery_app.task(name="hireflow.dispatch_invitation_notification", bind=True)
def dispatch_invitation_notification_task(
    self, outbox_id: str, organization_id: str, invitation_url: str
) -> dict[str, str]:
    from backend.app.db.session import SessionLocal
    from backend.app.invitations.notifications import (
        NotificationDeliveryError,
        dispatch_outbox_notification,
    )

    with SessionLocal() as db:
        try:
            return dispatch_outbox_notification(
                db,
                outbox_id=outbox_id,
                organization_id=organization_id,
                invitation_url=invitation_url,
            )
        except NotificationDeliveryError as exc:
            if exc.permanent:
                return {"status": "failed", "outbox_id": outbox_id}
            countdown = min(600, 2 ** max(0, self.request.retries) * 15)
            raise self.retry(
                exc=exc,
                countdown=countdown,
                max_retries=max(0, settings.notification_max_attempts - 1),
            ) from exc
