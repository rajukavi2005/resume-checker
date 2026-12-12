"""Resume file validation and text extraction."""

from __future__ import annotations

import io
from pathlib import Path
from typing import BinaryIO

import docx
import pdfplumber

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 10_000

ERR_WRONG_TYPE_OR_SIZE = "Use a PDF, DOCX or TXT file up to 10 MB."
ERR_UNREADABLE = "That file could not be read. Try a different file or paste the text instead."
ERR_NO_TEXT = "No text found. This may be a scanned PDF or an empty file. Paste the text instead."
ERR_TOO_LONG = "Shorten the text to 10,000 characters."


class ResumeReadError(ValueError):
    """Raised when an uploaded resume fails validation or extraction."""


def _extract_pdf(raw: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        return "\n".join(pages)
    except Exception as exc:
        raise ResumeReadError(ERR_UNREADABLE) from exc


def _extract_table_text(tables) -> list[str]:
    parts: list[str] = []
    for table in tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    parts.append(cell.text)
    return parts


def _extract_docx(raw: bytes) -> str:
    try:
        document = docx.Document(io.BytesIO(raw))
        parts: list[str] = []
        for paragraph in document.paragraphs:
            if paragraph.text:
                parts.append(paragraph.text)
        parts.extend(_extract_table_text(document.tables))
        for section in document.sections:
            for container in (section.header, section.footer):
                for paragraph in container.paragraphs:
                    if paragraph.text:
                        parts.append(paragraph.text)
                parts.extend(_extract_table_text(container.tables))
        return "\n".join(parts)
    except Exception as exc:
        raise ResumeReadError(ERR_UNREADABLE) from exc


def read_resume(file: BinaryIO, filename: str) -> str:
    """Validate an uploaded resume file and return its extracted text."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeReadError(ERR_WRONG_TYPE_OR_SIZE)

    size_attr = getattr(file, "size", None)
    if isinstance(size_attr, int) and size_attr > MAX_FILE_BYTES:
        raise ResumeReadError(ERR_WRONG_TYPE_OR_SIZE)

    if hasattr(file, "seek"):
        file.seek(0)
    raw = file.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ResumeReadError(ERR_WRONG_TYPE_OR_SIZE)

    if ext == ".pdf":
        text = _extract_pdf(raw)
    elif ext == ".docx":
        text = _extract_docx(raw)
    else:
        text = raw.decode("utf-8", errors="replace")

    if not text.strip():
        raise ResumeReadError(ERR_NO_TEXT)

    if len(text) > MAX_TEXT_CHARS:
        raise ResumeReadError(ERR_TOO_LONG)

    return text
