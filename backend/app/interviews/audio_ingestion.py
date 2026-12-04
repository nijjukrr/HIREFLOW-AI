from collections.abc import Callable

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    InterviewAudioAsset,
    InterviewAudioEvent,
    InterviewAudioStatus,
    InterviewConsent,
    InterviewSession,
    new_id,
)
from backend.app.interviews.audio import ValidatedWavAudio
from backend.app.interviews.transcription import audio_storage_key, enqueue_audio_transcription
from backend.app.resumes.storage import PrivateFileStorage


def persist_audio_upload(
    db: Session,
    *,
    session: InterviewSession,
    consent: InterviewConsent,
    validated: ValidatedWavAudio,
    uploaded_by: str,
    event_message: str,
    before_commit: Callable[[InterviewAudioAsset], None] | None = None,
) -> InterviewAudioAsset:
    """Persist one validated private audio asset and enqueue its transcription."""
    settings = get_settings()
    asset_id = new_id()
    key = audio_storage_key(session.organization_id, session.id, asset_id)
    storage = PrivateFileStorage(settings.private_storage_root)
    storage.save(key, validated.content)
    asset = InterviewAudioAsset(
        id=asset_id,
        organization_id=session.organization_id,
        session_id=session.id,
        consent_id=consent.id,
        original_filename=validated.filename,
        media_type=validated.media_type,
        size_bytes=len(validated.content),
        duration_seconds=validated.duration_seconds,
        sample_rate=validated.sample_rate,
        channels=validated.channels,
        content_hash=validated.content_hash,
        storage_key=key,
        status=InterviewAudioStatus.queued,
        attempt_count=0,
        max_attempts=settings.audio_max_attempts,
        model_name=settings.transcription_model,
        uploaded_by=uploaded_by,
    )
    db.add(asset)
    db.add(
        InterviewAudioEvent(
            organization_id=session.organization_id,
            audio_asset_id=asset.id,
            status=InterviewAudioStatus.queued,
            attempt=0,
            message=event_message,
        )
    )
    if before_commit is not None:
        before_commit(asset)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        storage.delete(key)
        raise HTTPException(
            status_code=409, detail="Duplicate audio file for this session"
        ) from exc
    enqueue_audio_transcription(asset.id, bind=db.get_bind())
    db.refresh(asset)
    return asset
