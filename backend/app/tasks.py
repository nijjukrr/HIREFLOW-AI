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

    return run_transcription_attempt(asset_id)

