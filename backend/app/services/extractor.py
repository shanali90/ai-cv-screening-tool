"""CV text extraction service supporting PDF and DOCX formats."""

import io
import re
from typing import Tuple

import docx
import pdfplumber
import pypdf
from pypdf.errors import FileNotDecryptedError, PdfReadError

from app.services.sanitizer import sanitize_text


class ExtractorError(Exception):
    """Base exception for extraction failures."""
    pass


class NoReadableTextError(ExtractorError):
    """Raised when an uploaded document has no extractable text (e.g. scanned image)."""
    pass


class CorruptedFileError(ExtractorError):
    """Raised when an uploaded file is corrupted or cannot be parsed."""
    pass


class PasswordProtectedFileError(ExtractorError):
    """Raised when an uploaded document is locked or password-protected."""
    pass


class UnsupportedFormatError(ExtractorError):
    """Raised when an uploaded file extension is unsupported."""
    pass


MAX_EXTRACTED_CHARS = 20_000
MIN_READABLE_CHARS = 40


def normalize_extracted_text(text: str) -> str:
    """Normalize whitespace and line endings while preserving paragraph breaks."""
    if not text:
        return ""
    # Sanitize NUL bytes, lone surrogates, control chars, and icon-font PUA chars first
    text = sanitize_text(text)
    # Standardize CRLF to LF
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Replace horizontal whitespace sequences (tabs, spaces) with a single space
    lines = []
    for line in text.split("\n"):
        cleaned_line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(cleaned_line)
    # Collapse multiple empty lines into at most two newlines
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _extract_from_pdf(file_bytes: bytes) -> str:
    """Extract text from PDF using pdfplumber with fallback to pypdf."""
    # Validate magic bytes first
    if not (file_bytes.startswith(b"%PDF") or b"%PDF-" in file_bytes[:1024]):
        raise CorruptedFileError("This file is not a real PDF. Could not read this PDF.")

    text_chunks: list[str] = []

    # Attempt 1: pdfplumber
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_chunks.append(page_text)
        extracted = "\n\n".join(text_chunks).strip()
        if len(extracted) >= MIN_READABLE_CHARS:
            return extracted
    except FileNotDecryptedError:
        raise PasswordProtectedFileError("This PDF is password-protected. Please upload an unlocked copy.")
    except Exception:
        # Fall back to pypdf on any parsing issue or empty pdfplumber result
        pass

    # Attempt 2: pypdf fallback
    try:
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        if reader.is_encrypted:
            try:
                # Try decrypting with empty password
                reader.decrypt("")
            except Exception:
                raise PasswordProtectedFileError("This PDF is password-protected. Please upload an unlocked copy.")
        pypdf_chunks = []
        for page in reader.pages:
            try:
                t = page.extract_text()
                if t:
                    pypdf_chunks.append(t)
            except Exception:
                continue
        extracted = "\n\n".join(pypdf_chunks).strip()
        return extracted
    except PasswordProtectedFileError:
        raise
    except FileNotDecryptedError:
        raise PasswordProtectedFileError("This PDF is password-protected. Please upload an unlocked copy.")
    except PdfReadError as e:
        if "encrypted" in str(e).lower() or "password" in str(e).lower():
            raise PasswordProtectedFileError("This PDF is password-protected. Please upload an unlocked copy.")
        raise CorruptedFileError("Could not read this PDF. Please check the file is not corrupted.")
    except Exception:
        raise CorruptedFileError("Could not read this PDF. Please check the file is not corrupted.")


def _extract_from_docx(file_bytes: bytes) -> str:
    """Extract text from DOCX paragraphs and tables."""
    if not file_bytes.startswith(b"PK\x03\x04"):
        raise CorruptedFileError("This Word file is corrupted and could not be read. Please upload a valid DOCX or PDF.")

    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        chunks: list[str] = []

        # 1. Paragraphs
        for p in doc.paragraphs:
            t = p.text.strip()
            if t:
                chunks.append(t)

        # 2. Tables
        for table in doc.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    chunks.append(" | ".join(row_cells))

        return "\n".join(chunks).strip()
    except Exception as e:
        err_lower = str(e).lower()
        if "xml" in err_lower or "char" in err_lower or "allowed range" in err_lower:
            raise CorruptedFileError("This Word file contains invalid characters and could not be read. Please save it again or upload a PDF.")
        raise CorruptedFileError("This Word file is corrupted and could not be read. Please upload a valid DOCX or PDF.")


def extract_text(file_bytes: bytes, filename: str) -> Tuple[str, bool]:
    """Extract, normalize, validate, and safely truncate text from a CV file.

    Parameters
    ----------
    file_bytes : bytes
        Raw bytes of the document.
    filename : str
        Name of the file to determine extension.

    Returns
    -------
    Tuple[str, bool]
        (normalized_text, is_truncated)

    Raises
    ------
    NoReadableTextError
        When text is empty or too short (scanned PDF).
    PasswordProtectedFileError
        When file is password protected.
    CorruptedFileError
        When file is unreadable or malformed.
    UnsupportedFormatError
        When file is not a supported format.
    """
    if not file_bytes:
        raise CorruptedFileError("File is completely empty (0 bytes). Please upload a valid CV.")

    ext = filename.lower().split(".")[-1] if "." in filename else ""

    if ext == "pdf":
        raw_text = _extract_from_pdf(file_bytes)
    elif ext in ("docx", "doc"):
        if ext == "doc":
            raise UnsupportedFormatError(
                "Legacy .doc format is not supported. Please upload as .docx or .pdf"
            )
        raw_text = _extract_from_docx(file_bytes)
    else:
        raise UnsupportedFormatError(f"Unsupported file format: '.{ext}'. Allowed: PDF, DOCX")

    normalized = normalize_extracted_text(raw_text)

    # Check if text is readable (detect empty or scanned PDFs)
    alphanumeric_chars = len(re.findall(r"[a-zA-Z0-9]", normalized))
    if alphanumeric_chars < MIN_READABLE_CHARS:
        raise NoReadableTextError(
            "No readable text found. This appears to be a scanned document with no text. Please upload a text-based PDF or DOCX."
        )

    # Truncate safely
    is_truncated = len(normalized) > MAX_EXTRACTED_CHARS
    final_text = normalized[:MAX_EXTRACTED_CHARS] if is_truncated else normalized

    return final_text, is_truncated

