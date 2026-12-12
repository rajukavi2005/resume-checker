"""Phase 1 offline unit tests for extract.py, skills.py, and keyword match.py."""

from __future__ import annotations

import io

import docx
import pytest

from extract import (
    ERR_NO_TEXT,
    ERR_TOO_LONG,
    ERR_UNREADABLE,
    ERR_WRONG_TYPE_OR_SIZE,
    MAX_FILE_BYTES,
    MAX_TEXT_CHARS,
    ResumeReadError,
    read_resume,
)
from match import keyword_match
from skills import ALIASES, SKILLS, find_skills


def _minimal_blank_pdf_bytes() -> bytes:
    """Build a minimal valid 1-page PDF with no text (simulates image-only/empty PDF)."""
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray(header)
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)
    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    body.extend(b"0000000000 65535 f \n")
    for off in offsets:
        body.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    body.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(body)


def _docx_bytes(
    paragraphs: list[str] | None = None,
    table_rows: list[list[str]] | None = None,
    header_text: str = "",
    footer_text: str = "",
) -> bytes:
    document = docx.Document()
    for para in paragraphs or []:
        document.add_paragraph(para)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    if header_text:
        document.sections[0].header.paragraphs[0].text = header_text
    if footer_text:
        document.sections[0].footer.paragraphs[0].text = footer_text
    buf = io.BytesIO()
    document.save(buf)
    buf.seek(0)
    return buf.getvalue()


class _OversizedStream(io.BytesIO):
    size = MAX_FILE_BYTES + 1


def test_skills_catalog_and_aliases_consistent():
    assert 150 <= len(SKILLS) <= 300
    assert all(skill == skill.lower() for skill in SKILLS)
    assert set(ALIASES.values()).issubset(set(SKILLS))


def test_wrong_extension_and_oversized_file():
    with pytest.raises(ResumeReadError, match=ERR_WRONG_TYPE_OR_SIZE):
        read_resume(io.BytesIO(b"hello"), "resume.doc")

    with pytest.raises(ResumeReadError, match=ERR_WRONG_TYPE_OR_SIZE):
        read_resume(_OversizedStream(b"small"), "resume.txt")

    # Even if .size is absent, >10 MB payload is rejected before parsing
    with pytest.raises(ResumeReadError, match=ERR_WRONG_TYPE_OR_SIZE):
        read_resume(io.BytesIO(b"a" * (MAX_FILE_BYTES + 1)), "resume.pdf")


def test_corrupt_and_renamed_files():
    with pytest.raises(ResumeReadError, match=ERR_UNREADABLE):
        read_resume(io.BytesIO(b"not a real pdf"), "fake.pdf")

    with pytest.raises(ResumeReadError, match=ERR_UNREADABLE):
        read_resume(io.BytesIO(b"not a real docx"), "fake.docx")


def test_image_only_pdf_returns_no_text_error():
    pdf_bytes = _minimal_blank_pdf_bytes()
    with pytest.raises(ResumeReadError, match=ERR_NO_TEXT):
        read_resume(io.BytesIO(pdf_bytes), "scanned.pdf")


def test_txt_upload_and_too_long_validation():
    text = read_resume(io.BytesIO(b"Python and SQL experience"), "resume.TXT")
    assert text == "Python and SQL experience"

    too_long = ("a" * (MAX_TEXT_CHARS + 1)).encode("utf-8")
    with pytest.raises(ResumeReadError, match=ERR_TOO_LONG):
        read_resume(io.BytesIO(too_long), "long.txt")


def test_docx_extracts_paragraphs_tables_headers_and_footers():
    raw = _docx_bytes(
        paragraphs=["Backend developer"],
        table_rows=[["Skills", "Docker, PostgreSQL"]],
        header_text="Portfolio GitHub",
        footer_text="FastAPI",
    )
    extracted = read_resume(io.BytesIO(raw), "resume.docx")
    found = find_skills(extracted)
    assert {"docker", "postgresql", "github", "fastapi"}.issubset(found)


def test_java_does_not_match_javascript():
    resume = "Built frontend apps using JavaScript, React, and HTML."
    jd = "Looking for a Java and SQL developer."
    result = keyword_match(resume, jd)
    assert "java" in result["missing"]
    assert "javascript" not in find_skills(jd)


def test_keyword_match_with_no_skills_in_jd():
    result = keyword_match("Python, SQL, Docker", "Must be punctual and collaborative.")
    assert result == {"score": 0, "missing": []}


def test_keyword_match_aliases_and_sample_pair():
    resume = "Experience with JS, Postgres, ML, and K8s."
    jd = "Required: JavaScript, PostgreSQL, Machine Learning, Kubernetes, Docker."
    result = keyword_match(resume, jd)
    assert result == {"score": 80, "missing": ["docker"]}
