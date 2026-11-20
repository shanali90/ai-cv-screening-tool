"""Unit tests for the document extraction service."""

import io
import docx
import pytest
from pypdf import PdfWriter

from app.services.extractor import (
    CorruptedFileError,
    NoReadableTextError,
    UnsupportedFormatError,
    extract_text,
    normalize_extracted_text,
)


def _create_sample_pdf(text: str) -> bytes:
    """Create a minimal PDF file containing the given text."""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, text)
    c.save()
    return buf.getvalue()


def _create_sample_docx(paragraphs: list[str], table_data: list[list[str]] = None) -> bytes:
    """Create a valid DOCX file in memory."""
    doc = docx.Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    if table_data:
        table = doc.add_table(rows=len(table_data), cols=len(table_data[0]))
        for r_idx, row in enumerate(table_data):
            for c_idx, cell_value in enumerate(row):
                table.cell(r_idx, c_idx).text = cell_value
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_normalize_extracted_text():
    raw = "  Jane   Doe  \r\n\r\n\r\nSoftware   Engineer\t\tat Acme  "
    norm = normalize_extracted_text(raw)
    assert "Jane Doe" in norm
    assert "Software Engineer at Acme" in norm
    assert "\r" not in norm


def test_extract_docx_paragraphs_and_tables():
    docx_bytes = _create_sample_docx(
        paragraphs=["Alex Smith", "Senior Python Engineer with 6 years experience."],
        table_data=[
            ["Skill", "Proficiency"],
            ["FastAPI", "Advanced"],
            ["PostgreSQL", "Expert"],
        ],
    )
    text, truncated = extract_text(docx_bytes, "resume.docx")
    assert "Alex Smith" in text
    assert "Senior Python Engineer" in text
    assert "FastAPI | Advanced" in text
    assert "PostgreSQL | Expert" in text
    assert truncated is False


def test_extract_pdf_clean():
    pdf_bytes = _create_sample_pdf(
        "Dr. Eleanor Vance - Machine Learning Specialist with 8 years of deep learning research."
    )
    text, truncated = extract_text(pdf_bytes, "eleanor_cv.pdf")
    assert "Eleanor Vance" in text
    assert "Machine Learning" in text
    assert truncated is False


def test_extract_empty_or_scanned_pdf():
    # PDF with almost no text (under minimum readable threshold)
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buf = io.BytesIO()
    writer.write(buf)
    empty_pdf = buf.getvalue()

    with pytest.raises(NoReadableTextError) as exc_info:
        extract_text(empty_pdf, "scanned_doc.pdf")
    assert "No readable text found" in str(exc_info.value)


def test_extract_corrupted_file():
    corrupted_bytes = b"NOT_A_VALID_PDF_OR_ZIP_FILE_STREAM_DATA"
    with pytest.raises(CorruptedFileError):
        extract_text(corrupted_bytes, "corrupt.pdf")

    with pytest.raises(CorruptedFileError):
        extract_text(corrupted_bytes, "corrupt.docx")


def test_extract_unsupported_format():
    with pytest.raises(UnsupportedFormatError):
        extract_text(b"some text", "resume.txt")

    with pytest.raises(UnsupportedFormatError):
        extract_text(b"some text", "resume.doc")


def test_safe_truncation():
    # Long text exceeding 20,000 characters
    long_content = "Senior Software Developer with extensive cloud experience. " * 400
    docx_bytes = _create_sample_docx([long_content])
    text, truncated = extract_text(docx_bytes, "huge_cv.docx")
    assert truncated is True
    assert len(text) == 20_000
