import hashlib
import io
import wave
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException

ALLOWED_WAV_MEDIA_TYPES = {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"}


@dataclass(frozen=True)
class ValidatedWavAudio:
    filename: str
    media_type: str
    content: bytes
    content_hash: str
    duration_seconds: float
    sample_rate: int
    channels: int
    sample_width: int


def _clean_audio_filename(filename: str | None) -> str:
    if not filename or "/" in filename or "\\" in filename or "\x00" in filename:
        raise HTTPException(status_code=400, detail="Invalid audio filename")
    name = Path(filename).name.strip()
    if not name or len(name) > 255 or not name.lower().endswith(".wav"):
        raise HTTPException(status_code=400, detail="Only .wav audio files are supported in V1")
    return name


def validate_wav_upload(
    *,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    max_size_bytes: int,
    max_duration_seconds: float,
) -> ValidatedWavAudio:
    """Validate WAV container, PCM encoding, sample rate, channels, size, and duration."""
    clean_name = _clean_audio_filename(filename)
    if not content:
        raise HTTPException(status_code=400, detail="Audio file is empty")
    if len(content) > max_size_bytes:
        raise HTTPException(status_code=413, detail="Audio file exceeds maximum size limit")

    media_type = (content_type or "audio/wav").split(";")[0].strip().lower()
    if media_type and media_type not in ALLOWED_WAV_MEDIA_TYPES:
        raise HTTPException(status_code=415, detail="Only WAV audio media types are supported")

    if len(content) < 12 or content[:4] != b"RIFF" or content[8:12] != b"WAVE":
        raise HTTPException(status_code=400, detail="Invalid WAV file signature")

    try:
        with wave.open(io.BytesIO(content), "rb") as wav_file:
            comptype = wav_file.getcomptype()
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            sample_rate = wav_file.getframerate()
            frame_count = wav_file.getnframes()
    except wave.Error as exc:
        raise HTTPException(status_code=400, detail="Malformed WAV audio file") from exc

    if comptype != "NONE":
        raise HTTPException(status_code=400, detail="Compressed WAV encodings are not supported")
    if channels not in {1, 2}:
        raise HTTPException(status_code=400, detail="Only mono or stereo WAV audio is supported")
    if sample_width not in {1, 2, 4}:
        raise HTTPException(status_code=400, detail="Unsupported WAV sample bit depth")
    if not (8000 <= sample_rate <= 96000):
        raise HTTPException(
            status_code=400, detail="WAV sample rate must be between 8000 and 96000 Hz"
        )
    if frame_count <= 0:
        raise HTTPException(status_code=400, detail="WAV audio contains no frames")

    duration_seconds = frame_count / float(sample_rate)
    if duration_seconds > max_duration_seconds:
        raise HTTPException(
            status_code=400,
            detail=f"Audio duration exceeds maximum limit of {int(max_duration_seconds)} seconds",
        )

    return ValidatedWavAudio(
        filename=clean_name,
        media_type=media_type or "audio/wav",
        content=content,
        content_hash=hashlib.sha256(content).hexdigest(),
        duration_seconds=round(duration_seconds, 3),
        sample_rate=sample_rate,
        channels=channels,
        sample_width=sample_width,
    )
