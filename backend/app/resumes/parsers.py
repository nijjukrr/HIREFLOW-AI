import io
from dataclasses import dataclass

import pymupdf
from docx import Document

from backend.app.core.config import get_settings
from backend.app.resumes.validation import DOCX_MEDIA_TYPE, PDF_MEDIA_TYPE


class ResumeParseError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str
    source_kind: str


@dataclass(frozen=True)
class ParsedResume:
    pages: list[PageText]

    @property
    def full_text(self) -> str:
        return "\n\n".join(page.text for page in self.pages)


def _require_text(pages: list[PageText]) -> ParsedResume:
    if not any(page.text.strip() for page in pages):
        raise ResumeParseError("no_extractable_text", "No extractable text was found in the resume")
    return ParsedResume(pages=pages)


def parse_pdf(content: bytes) -> ParsedResume:
    settings = get_settings()
    try:
        document = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ResumeParseError("malformed_pdf", "The PDF could not be opened") from exc
    try:
        if document.needs_pass:
            raise ResumeParseError("encrypted_pdf", "Password-protected PDFs are not supported")
        if document.page_count > settings.max_resume_pages:
            raise ResumeParseError("too_many_pages", "The PDF contains too many pages")
        pages = [
            PageText(page_number=index + 1, text=page.get_text("text"), source_kind="pdf_page")
            for index, page in enumerate(document)
        ]
        return _require_text(pages)
    finally:
        document.close()


def parse_docx(content: bytes) -> ParsedResume:
    try:
        document = Document(io.BytesIO(content))
    except Exception as exc:
        raise ResumeParseError("malformed_docx", "The DOCX document could not be opened") from exc
    page_number = 1
    page_lines: dict[int, list[str]] = {1: []}
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            page_lines[page_number].append(text)
        if 'w:type="page"' in paragraph._p.xml:
            page_number += 1
            page_lines.setdefault(page_number, [])
    for table in document.tables:
        for row in table.rows:
            values = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if values:
                page_lines[page_number].append(" | ".join(dict.fromkeys(values)))
    pages = [
        PageText(number, "\n".join(lines), "docx_logical_page")
        for number, lines in page_lines.items()
    ]
    return _require_text(pages)


def parse_resume(content: bytes, media_type: str) -> ParsedResume:
    if media_type == PDF_MEDIA_TYPE:
        return parse_pdf(content)
    if media_type == DOCX_MEDIA_TYPE:
        return parse_docx(content)
    raise ResumeParseError("unsupported_type", "The resume type is not supported")

