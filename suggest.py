"""Local ATS readability checks (FR9, §6.7) on unredacted resume text."""

from __future__ import annotations

import re

from privacy import EMAIL_PATTERN, has_phone

MIN_TEXT_CHARS = 500
MAX_RECOMMENDED_CHARS = 8000
MIN_HEADING_CATEGORIES = 3

HEADINGS: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "profile", "objective"),
    "experience": ("experience", "work experience", "employment history"),
    "education": ("education",),
    "skills": ("skills", "technical skills"),
    "projects": ("projects",),
    "certifications": ("certifications",),
}


def _count_heading_categories(text: str) -> int:
    found_categories: set[str] = set()
    for raw_line in text.splitlines():
        cleaned = re.sub(r"^[\s#*\-•]+", "", raw_line).strip()
        cleaned = cleaned.rstrip(":").strip().lower()
        cleaned = " ".join(cleaned.split())
        if not cleaned:
            continue
        for category, variants in HEADINGS.items():
            if cleaned in variants:
                found_categories.add(category)
    return len(found_categories)


def ats_checks(text: str) -> list[dict[str, object]]:
    """Run local FR9 ATS readability checks on the original (unredacted) resume text."""
    email_ok = bool(EMAIL_PATTERN.search(text))
    phone_ok = has_phone(text)
    headings_ok = _count_heading_categories(text) >= MIN_HEADING_CATEGORIES
    enough_text_ok = len(text) >= MIN_TEXT_CHARS
    length_ok = len(text) <= MAX_RECOMMENDED_CHARS

    return [
        {
            "check": "Email present",
            "passed": email_ok,
            "tip": "" if email_ok else "Include a professional email address in your contact header.",
        },
        {
            "check": "Phone present",
            "passed": phone_ok,
            "tip": "" if phone_ok else "Include a reachable phone number (at least 7 digits).",
        },
        {
            "check": "Standard headings",
            "passed": headings_ok,
            "tip": ""
            if headings_ok
            else "Use standard section headings (at least 3 of: Summary, Experience, Education, Skills, Projects, Certifications).",
        },
        {
            "check": "Enough text",
            "passed": enough_text_ok,
            "tip": ""
            if enough_text_ok
            else f"Add more detail to your resume (at least {MIN_TEXT_CHARS} characters recommended).",
        },
        {
            "check": "Length reasonable",
            "passed": length_ok,
            "tip": ""
            if length_ok
            else f"Trim your resume to {MAX_RECOMMENDED_CHARS} characters or fewer for concise ATS parsing.",
        },
    ]
