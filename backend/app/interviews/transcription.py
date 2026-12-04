import io
import threading
import time
import wave
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import get_settings
from backend.app.db import session as db_session
from backend.app.db.models import (
    ConsentDecision,
    InterviewAudioAsset,
    InterviewAudioEvent,
    InterviewAudioStatus,
    InterviewConsent,
    InterviewSession,
    InterviewSummaryRevision,
    InterviewSummaryStatus,
    InterviewTranscriptRevision,
    InterviewTranscriptSegment,
    InterviewTranscriptStatus,
)
from backend.app.resumes.storage import PrivateFileStorage

REDACTED_PLACEHOLDER = "[REDACTED]"
TRANSCRIPTION_ENGINE_VERSION = "whisper-transcript-v1"


@dataclass(frozen=True)
class TranscriptChunk:
    start_seconds: float
    end_seconds: float
    text: str
    uncertainty: float | None = None


@dataclass(frozen=True)
class TranscriptionOutput:
    language: str | None
    segments: list[TranscriptChunk]
    latency_ms: int
    model_name: str


def decode_wav_to_float32_16k(wav_bytes: bytes) -> tuple[np.ndarray, float]:
    """Decode uncompressed PCM WAV bytes to mono 16kHz float32 samples using stdlib wave."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())

    if sampwidth == 1:
        audio = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        audio = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth}")

    if channels == 2:
        audio = audio.reshape(-1, 2).mean(axis=1)

    duration = len(audio) / float(sample_rate) if sample_rate > 0 else 0.0
    if sample_rate != 16000 and len(audio) > 0:
        target_len = max(1, int(round(len(audio) * 16000.0 / float(sample_rate))))
        x_old = np.linspace(0.0, 1.0, num=len(audio), endpoint=False)
        x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
        audio = np.interp(x_new, x_old, audio).astype(np.float32)

    return audio, duration


class WhisperTinyTranscriber:
    """Speech-to-text only adapter for openai/whisper-tiny on CPU."""

    def __init__(self, model_name: str = "openai/whisper-tiny", device: str = "cpu") -> None:
        self.model_name = model_name
        self.device = device
        self._pipeline = None
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()

    def _get_pipeline(self):
        if self._pipeline is not None:
            return self._pipeline
        with self._load_lock:
            if self._pipeline is not None:
                return self._pipeline
            from transformers import pipeline

            self._pipeline = pipeline(
                "automatic-speech-recognition",
                model=self.model_name,
                device=self.device,
            )
            return self._pipeline

    def transcribe_wav(self, wav_bytes: bytes) -> TranscriptionOutput:
        started = time.perf_counter()
        audio_16k, duration = decode_wav_to_float32_16k(wav_bytes)
        asr = self._get_pipeline()
        with self._infer_lock:
            result = asr(
                {"array": audio_16k, "sampling_rate": 16000},
                return_timestamps=True,
            )
        latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        chunks: list[TranscriptChunk] = []
        raw_chunks = result.get("chunks") if isinstance(result, dict) else None
        if raw_chunks:
            for item in raw_chunks:
                text = str(item.get("text") or "").strip()
                if not text:
                    continue
                ts = item.get("timestamp") or (0.0, duration)
                start = float(ts[0] if ts[0] is not None else 0.0)
                end = float(ts[1] if len(ts) > 1 and ts[1] is not None else duration)
                chunks.append(
                    TranscriptChunk(start_seconds=start, end_seconds=max(start, end), text=text)
                )
        else:
            full_text = str(result.get("text") if isinstance(result, dict) else result).strip()
            if full_text:
                chunks.append(
                    TranscriptChunk(start_seconds=0.0, end_seconds=duration, text=full_text)
                )

        return TranscriptionOutput(
            language=None,
            segments=chunks,
            latency_ms=latency_ms,
            model_name=self.model_name,
        )


_transcriber_instance: WhisperTinyTranscriber | None = None


def default_transcriber() -> WhisperTinyTranscriber:
    global _transcriber_instance
    settings = get_settings()
    if (
        _transcriber_instance is None
        or _transcriber_instance.model_name != settings.transcription_model
    ):
        _transcriber_instance = WhisperTinyTranscriber(
            model_name=settings.transcription_model,
            device=settings.transcription_device,
        )
    return _transcriber_instance


def active_consent_for_session(
    db: Session, *, session_id: str, organization_id: str
) -> InterviewConsent | None:
    latest = db.scalar(
        select(InterviewConsent)
        .where(
            InterviewConsent.session_id == session_id,
            InterviewConsent.organization_id == organization_id,
        )
        .order_by(InterviewConsent.consented_at.desc(), InterviewConsent.id.desc())
    )
    if (
        latest is None
        or latest.decision != ConsentDecision.accepted
        or latest.revoked_at is not None
    ):
        return None
    return latest


def audio_storage_key(organization_id: str, session_id: str, asset_id: str) -> str:
    return f"audio/{organization_id}/{session_id}/{asset_id}.wav"


def purge_session_audio_and_redact_transcripts(
    db: Session,
    session: InterviewSession,
    *,
    actor_id: str,
    reason: str,
    storage: PrivateFileStorage,
) -> None:
    """Delete raw audio files and irreversibly redact transcript text on consent revocation."""
    now = datetime.now(UTC)
    for asset in session.audio_assets:
        if asset.storage_key:
            storage.delete(asset.storage_key)
            asset.storage_key = None
        if asset.status != InterviewAudioStatus.purged_on_revocation:
            asset.status = InterviewAudioStatus.purged_on_revocation
            asset.purged_at = now
            asset.purge_reason = reason[:500]
            db.add(
                InterviewAudioEvent(
                    organization_id=session.organization_id,
                    audio_asset_id=asset.id,
                    status=InterviewAudioStatus.purged_on_revocation,
                    attempt=asset.attempt_count,
                    message="Raw audio deleted and transcripts redacted upon consent revocation.",
                )
            )

    for segment in session.transcript_segments:
        segment.original_text = REDACTED_PLACEHOLDER
        segment.speaker_label = None
        if segment.redacted_at is None:
            segment.redacted_at = now
        for rev in segment.revisions:
            rev.text = REDACTED_PLACEHOLDER
            rev.status = InterviewTranscriptStatus.redacted
        next_rev = segment.current_revision_number + 1
        segment.current_revision_number = next_rev
        db.add(
            InterviewTranscriptRevision(
                organization_id=session.organization_id,
                segment_id=segment.id,
                revision_number=next_rev,
                text=REDACTED_PLACEHOLDER,
                status=InterviewTranscriptStatus.redacted,
                change_note=f"Consent revoked: {reason[:400]}",
                edited_by=actor_id,
            )
        )

    for finding in session.answer_findings:
        finding.summary = REDACTED_PLACEHOLDER
        finding.supporting_segment_ids = []
        finding.matched_terms = []
        finding.matched_related_terms = []
        finding.missing_terms = []
        if finding.redacted_at is None:
            finding.redacted_at = now

    for summary in session.summaries:
        if summary.redacted_at is None:
            summary.redacted_at = now
            summary.redaction_reason = reason[:500]
        for rev in summary.revisions:
            rev.summary_text = REDACTED_PLACEHOLDER
            rev.structured_payload = {}
            rev.status = InterviewSummaryStatus.redacted
        next_rev = summary.current_revision_number + 1
        summary.current_revision_number = next_rev
        db.add(
            InterviewSummaryRevision(
                organization_id=session.organization_id,
                summary_id=summary.id,
                revision_number=next_rev,
                summary_text=REDACTED_PLACEHOLDER,
                structured_payload={},
                status=InterviewSummaryStatus.redacted,
                change_note=f"Consent revoked: {reason[:400]}",
                edited_by=actor_id,
            )
        )


def enqueue_audio_transcription(asset_id: str, *, bind=None) -> None:
    from backend.app.tasks import transcribe_interview_audio_task

    settings = get_settings()
    if settings.task_always_eager:
        factory = (
            sessionmaker(bind=bind, autoflush=False, expire_on_commit=False)
            if bind is not None
            else None
        )
        run_transcription_attempt(asset_id, session_factory=factory)
        return
    transcribe_interview_audio_task.apply_async(args=[asset_id], queue="transcription")


def run_transcription_attempt(
    asset_id: str,
    transcriber: WhisperTinyTranscriber | None = None,
    session_factory: sessionmaker | None = None,
) -> dict[str, str]:
    """Execute one transcription attempt with pre-run and pre-persist consent guards."""
    settings = get_settings()
    storage = PrivateFileStorage(settings.private_storage_root)
    make_session = session_factory or db_session.SessionLocal

    with make_session() as db:
        asset = db.get(InterviewAudioAsset, asset_id)
        if asset is None:
            return {"status": "missing"}

        # Guard 1: Verify active consent before reading audio or invoking Whisper
        consent = active_consent_for_session(
            db, session_id=asset.session_id, organization_id=asset.organization_id
        )
        if consent is None or asset.status == InterviewAudioStatus.purged_on_revocation:
            if asset.storage_key:
                storage.delete(asset.storage_key)
                asset.storage_key = None
            asset.status = InterviewAudioStatus.purged_on_revocation
            asset.purged_at = datetime.now(UTC)
            asset.purge_reason = "Consent revoked before transcription started"
            db.add(
                InterviewAudioEvent(
                    organization_id=asset.organization_id,
                    audio_asset_id=asset.id,
                    status=InterviewAudioStatus.purged_on_revocation,
                    attempt=asset.attempt_count,
                    message="Transcription aborted: consent was revoked prior to processing.",
                )
            )
            db.commit()
            return {"status": "purged_on_revocation"}

        if asset.status == InterviewAudioStatus.completed:
            return {"status": "completed"}

        if not asset.storage_key:
            asset.status = InterviewAudioStatus.failed
            asset.error_code = "missing_audio_file"
            asset.last_error = "Audio file is unavailable in private storage."
            db.commit()
            return {"status": "failed"}

        asset.status = InterviewAudioStatus.processing
        asset.attempt_count += 1
        db.add(
            InterviewAudioEvent(
                organization_id=asset.organization_id,
                audio_asset_id=asset.id,
                status=InterviewAudioStatus.processing,
                attempt=asset.attempt_count,
                message="Started local Whisper Tiny transcription.",
            )
        )
        db.commit()
        storage_key = asset.storage_key
        org_id = asset.organization_id
        sess_id = asset.session_id
        uploader_id = asset.uploaded_by

    try:
        wav_bytes = storage.read(storage_key)
        output = (transcriber or default_transcriber()).transcribe_wav(wav_bytes)
    except Exception as exc:
        with make_session() as db:
            asset = db.get(InterviewAudioAsset, asset_id)
            if asset is not None and asset.status != InterviewAudioStatus.purged_on_revocation:
                asset.status = InterviewAudioStatus.failed
                asset.error_code = "transcription_failed"
                asset.last_error = str(exc)[:500]
                db.add(
                    InterviewAudioEvent(
                        organization_id=asset.organization_id,
                        audio_asset_id=asset.id,
                        status=InterviewAudioStatus.failed,
                        attempt=asset.attempt_count,
                        message=f"Transcription failed: {str(exc)[:400]}",
                    )
                )
                db.commit()
        return {"status": "failed"}

    # Guard 2 (CRITICAL RACE CONDITION): Re-check active consent before persisting transcript
    with make_session() as db:
        db.expire_all()
        asset = db.get(InterviewAudioAsset, asset_id)
        if asset is None:
            return {"status": "missing"}
        consent = active_consent_for_session(db, session_id=sess_id, organization_id=org_id)
        if consent is None or asset.status == InterviewAudioStatus.purged_on_revocation:
            if asset.storage_key:
                storage.delete(asset.storage_key)
                asset.storage_key = None
            asset.status = InterviewAudioStatus.purged_on_revocation
            asset.purged_at = datetime.now(UTC)
            asset.purge_reason = "Consent revoked during transcription"
            db.add(
                InterviewAudioEvent(
                    organization_id=org_id,
                    audio_asset_id=asset.id,
                    status=InterviewAudioStatus.purged_on_revocation,
                    attempt=asset.attempt_count,
                    message=(
                        "Transcript discarded: consent revoked while transcription was running."
                    ),
                )
            )
            db.commit()
            return {"status": "purged_on_revocation"}

        for idx, chunk in enumerate(output.segments):
            seg = InterviewTranscriptSegment(
                organization_id=org_id,
                session_id=sess_id,
                audio_asset_id=asset.id,
                segment_index=idx,
                start_seconds=chunk.start_seconds,
                end_seconds=chunk.end_seconds,
                original_text=chunk.text,
                uncertainty=chunk.uncertainty,
                current_revision_number=1,
            )
            db.add(seg)
            db.flush()
            db.add(
                InterviewTranscriptRevision(
                    organization_id=org_id,
                    segment_id=seg.id,
                    revision_number=1,
                    text=chunk.text,
                    status=InterviewTranscriptStatus.proposed,
                    change_note="Initial Whisper Tiny transcription",
                    edited_by=uploader_id,
                )
            )

        asset.status = InterviewAudioStatus.completed
        asset.model_name = output.model_name
        asset.engine_version = TRANSCRIPTION_ENGINE_VERSION
        asset.language = output.language
        asset.latency_ms = output.latency_ms
        asset.processed_at = datetime.now(UTC)
        db.add(
            InterviewAudioEvent(
                organization_id=org_id,
                audio_asset_id=asset.id,
                status=InterviewAudioStatus.completed,
                attempt=asset.attempt_count,
                message=f"Transcribed {len(output.segments)} segment(s).",
            )
        )
        db.commit()
    return {"status": "completed"}
