import io

import pymupdf
import pytest
from docx import Document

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

