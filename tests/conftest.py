"""Pytest configuration for offline and optional live-model tests."""

from __future__ import annotations

import os


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "live: tests that call the live Groq API (skipped if GROQ_API_KEY is unset)",
    )


def has_live_api_key() -> bool:
    return bool(os.getenv("GROQ_API_KEY", "").strip())
