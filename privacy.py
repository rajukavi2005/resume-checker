"""Contact-detail redaction and shared regex patterns for FR9 checks."""

from __future__ import annotations

import re

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

URL_PATTERN = re.compile(
    r"(?:https?://|www\.)[^\s<>\"'()]+",
    re.IGNORECASE,
)

# Candidate phone sequences; PHONE_PATTERN / has_phone enforces >= 7 digits.
PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d[\d\s().-]{5,}\d|\(\d{2,4}\)[\s.-]?\d{3,4}[\s.-]?\d{3,4})(?!\w)"
)


def _is_valid_phone(candidate: str) -> bool:
    digits = sum(ch.isdigit() for ch in candidate)
    return 7 <= digits <= 15


def has_phone(text: str) -> bool:
    """Return True if text contains a phone-like number with at least 7 digits."""
    return any(_is_valid_phone(m.group(0)) for m in PHONE_PATTERN.finditer(text))


def redact(text: str) -> str:
    """Mask email addresses, URLs, and phone numbers before sending text to an LLM."""
    if not text:
        return text
    redacted = EMAIL_PATTERN.sub("[EMAIL]", text)
    redacted = URL_PATTERN.sub("[LINK]", redacted)
    redacted = PHONE_PATTERN.sub(
        lambda m: "[PHONE]" if _is_valid_phone(m.group(0)) else m.group(0),
        redacted,
    )
    return redacted
