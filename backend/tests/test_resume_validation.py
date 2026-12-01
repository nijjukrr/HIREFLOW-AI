import io
import zipfile

import pytest

from backend.app.resumes.validation import ResumeValidationError, validate_resume_upload


def test_valid_pdf_passes_signature_and_type_validation(synthetic_pdf):
    result = validate_resume_upload("candidate.pdf", "application/pdf", synthetic_pdf)
    assert result.extension == ".pdf"
    assert len(result.content_hash) == 64


def test_valid_docx_passes_container_validation(synthetic_docx):
    result = validate_resume_upload(
        "candidate.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        synthetic_docx,
    )
    assert result.extension == ".docx"


@pytest.mark.parametrize(
    ("filename", "content_type", "content", "code"),
    [
        ("resume.txt", "text/plain", b"hello", "unsupported_type"),
        ("resume.pdf", "application/pdf", b"not pdf", "signature_mismatch"),
        ("../resume.pdf", "application/pdf", b"%PDF-1.4", "invalid_filename"),
        ("..\\resume.pdf", "application/pdf", b"%PDF-1.4", "invalid_filename"),
        ("resume.pdf", "application/pdf", b"", "empty_file"),
    ],
)
def test_invalid_uploads_are_rejected(filename, content_type, content, code):
    with pytest.raises(ResumeValidationError) as caught:
        validate_resume_upload(filename, content_type, content)
    assert caught.value.code == code


def test_macro_enabled_docx_is_rejected():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types />")
        archive.writestr("word/document.xml", "<document />")
        archive.writestr("word/vbaProject.bin", b"macro")
    with pytest.raises(ResumeValidationError) as caught:
        validate_resume_upload("resume.docx", None, stream.getvalue())
    assert caught.value.code == "macros_not_allowed"

