import io

import pymupdf
import pytest
from docx import Document

from backend.app.core.config import get_settings
from backend.app.resumes.parsers import ResumeParseError, parse_docx, parse_pdf


def test_pdf_parser_preserves_pages(synthetic_pdf):
    parsed = parse_pdf(synthetic_pdf)
    assert len(parsed.pages) == 2
    assert parsed.pages[0].page_number == 1
    assert "Alex Morgan" in parsed.pages[0].text
    assert "Evidence Pipeline" in parsed.pages[1].text


def test_docx_parser_extracts_paragraphs(synthetic_docx):
    parsed = parse_docx(synthetic_docx)
    assert len(parsed.pages) == 1
    assert "Jamie Rivera" in parsed.full_text
    assert "Python, SQL, React" in parsed.full_text
    assert parsed.pages[0].source_kind == "docx_logical_page"


def test_malformed_pdf_is_rejected():
    with pytest.raises(ResumeParseError, match="could not be opened"):
        parse_pdf(b"%PDF-not-really-a-pdf")


def test_empty_pdf_is_rejected():
    document = pymupdf.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    with pytest.raises(ResumeParseError, match="No extractable text"):
        parse_pdf(content)


def test_empty_docx_is_rejected():
    document = Document()
    stream = io.BytesIO()
    document.save(stream)
    with pytest.raises(ResumeParseError, match="No extractable text"):
        parse_docx(stream.getvalue())


class _FakePdfPage:
    def __init__(self, native_text: str, ocr_text: str = "", ocr_error: Exception | None = None):
        self.native_text = native_text
        self.ocr_text = ocr_text
        self.ocr_error = ocr_error
        self.ocr_calls = 0

    def get_text(self, _kind: str, *, textpage=None):
        return self.ocr_text if textpage is not None else self.native_text

    def get_textpage_ocr(self, **_kwargs):
        self.ocr_calls += 1
        if self.ocr_error:
            raise self.ocr_error
        return object()


class _FakePdfDocument:
    needs_pass = False

    def __init__(self, pages: list[_FakePdfPage]):
        self.pages = pages
        self.page_count = len(pages)

    def __iter__(self):
        return iter(self.pages)

    def close(self):
        return None


def test_ocr_runs_only_for_pages_with_insufficient_native_text(monkeypatch):
    native_page = _FakePdfPage("Native text long enough to remain the authoritative source.")
    scanned_page = _FakePdfPage("", "Skills\nPython\nExperience\nSynthetic project")
    document = _FakePdfDocument([native_page, scanned_page])
    monkeypatch.setenv("OCR_ENABLED", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(pymupdf, "open", lambda **_kwargs: document)
    try:
        parsed = parse_pdf(b"synthetic")
    finally:
        get_settings.cache_clear()

    assert native_page.ocr_calls == 0
    assert scanned_page.ocr_calls == 1
    assert parsed.pages[0].source_kind == "pdf_page"
    assert parsed.pages[1].source_kind == "pdf_ocr_page"
    assert parsed.pages[1].page_number == 2
    assert "Python" in parsed.pages[1].text


def test_ocr_failure_is_reported_without_masking_parser_error(monkeypatch):
    scanned_page = _FakePdfPage("", ocr_error=RuntimeError("tesseract unavailable"))
    monkeypatch.setenv("OCR_ENABLED", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(
        pymupdf, "open", lambda **_kwargs: _FakePdfDocument([scanned_page])
    )
    try:
        with pytest.raises(ResumeParseError) as caught:
            parse_pdf(b"synthetic")
    finally:
        get_settings.cache_clear()

    assert caught.value.code == "ocr_failed"
    assert "optional OCR fallback failed" in str(caught.value)


def test_ocr_is_not_attempted_when_disabled(monkeypatch):
    scanned_page = _FakePdfPage("", "Text available only through OCR")
    monkeypatch.setenv("OCR_ENABLED", "false")
    get_settings.cache_clear()
    monkeypatch.setattr(
        pymupdf, "open", lambda **_kwargs: _FakePdfDocument([scanned_page])
    )
    try:
        with pytest.raises(ResumeParseError, match="No extractable text"):
            parse_pdf(b"synthetic")
    finally:
        get_settings.cache_clear()

    assert scanned_page.ocr_calls == 0

