import hashlib
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from backend.app.core.config import get_settings

PDF_MEDIA_TYPE = "application/pdf"
DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class ResumeValidationError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ValidatedResume:
    content: bytes
    original_filename: str
    extension: str
    media_type: str
    content_hash: str


def _validate_docx_container(content: bytes) -> None:
    settings = get_settings()
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = set(archive.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise ResumeValidationError("invalid_docx", "The file is not a valid DOCX document")
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise ResumeValidationError(
                    "macros_not_allowed", "Macro-enabled documents are not allowed"
                )
            if len(names) > 2_000:
                raise ResumeValidationError(
                    "archive_too_complex", "The DOCX archive has too many entries"
                )
            total_size = sum(item.file_size for item in archive.infolist())
            if total_size > settings.max_docx_uncompressed_bytes:
                raise ResumeValidationError(
                    "archive_too_large", "The expanded DOCX document is too large"
                )
    except zipfile.BadZipFile as exc:
        raise ResumeValidationError(
            "invalid_docx", "The file is not a valid DOCX document"
        ) from exc


def validate_resume_upload(
    filename: str | None, content_type: str | None, content: bytes
) -> ValidatedResume:
    settings = get_settings()
    if not filename:
        raise ResumeValidationError("missing_filename", "A filename is required")
    safe_name = Path(filename).name
    if (
        safe_name != filename
        or any(separator in filename for separator in ("/", "\\"))
        or "\x00" in filename
        or len(safe_name) > 255
    ):
        raise ResumeValidationError("invalid_filename", "The filename is invalid")
    if not content:
        raise ResumeValidationError("empty_file", "The uploaded document is empty")
    if len(content) > settings.max_resume_size_bytes:
        raise ResumeValidationError(
            "file_too_large",
            f"Resume files must be no larger than {settings.max_resume_size_bytes} bytes",
        )
    extension = Path(safe_name).suffix.lower()
    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise ResumeValidationError("signature_mismatch", "The file content is not a PDF")
        media_type = PDF_MEDIA_TYPE
    elif extension == ".docx":
        if not content.startswith(b"PK"):
            raise ResumeValidationError("signature_mismatch", "The file content is not a DOCX file")
        _validate_docx_container(content)
        media_type = DOCX_MEDIA_TYPE
    else:
        raise ResumeValidationError("unsupported_type", "Only PDF and DOCX resumes are supported")
    allowed_content_types = {media_type, "application/octet-stream", None, ""}
    if content_type not in allowed_content_types:
        raise ResumeValidationError("content_type_mismatch", "The declared file type is not valid")
    return ValidatedResume(
        content=content,
        original_filename=safe_name,
        extension=extension,
        media_type=media_type,
        content_hash=hashlib.sha256(content).hexdigest(),
    )

