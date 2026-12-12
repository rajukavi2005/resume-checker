"""Phase 6 unit tests for app.py validation, rate limiting, and pipeline order."""

from __future__ import annotations

import io
from unittest.mock import patch

import pytest

from app import (
    ERR_MISSING_INPUT,
    ERR_RATE_LIMIT,
    MAX_CHECKS_PER_HOUR,
    WINDOW_SECONDS,
    AppInputError,
    rate_limit_allows,
    record_check,
    run_check,
)
from extract import ERR_TOO_LONG, ERR_WRONG_TYPE_OR_SIZE, MAX_TEXT_CHARS, ResumeReadError
from llm import ERR_API_FAILURE, LLMError


def test_empty_input_raises_error_without_api_call_or_quota_cost():
    state: dict = {}
    with patch("app.match") as mock_match:
        with pytest.raises(AppInputError, match=ERR_MISSING_INPUT):
            run_check(None, "   ", "Python JD", state=state, now=1000.0)
        with pytest.raises(AppInputError, match=ERR_MISSING_INPUT):
            run_check(None, "My resume", "", state=state, now=1000.0)
        mock_match.assert_not_called()
    assert state.get("check_count", 0) == 0


def test_too_long_pasted_text_raises_error_without_api_call_or_quota_cost():
    state: dict = {}
    with patch("app.match") as mock_match:
        with pytest.raises(AppInputError, match=ERR_TOO_LONG):
            run_check(None, "a" * (MAX_TEXT_CHARS + 1), "Python JD", state=state, now=1000.0)
        with pytest.raises(AppInputError, match=ERR_TOO_LONG):
            run_check(None, "My resume", "b" * (MAX_TEXT_CHARS + 1), state=state, now=1000.0)
        mock_match.assert_not_called()
    assert state.get("check_count", 0) == 0


def test_bad_upload_raises_error_without_api_call_or_quota_cost():
    state: dict = {}
    bad_file = io.BytesIO(b"hello")
    bad_file.name = "resume.doc"
    with patch("app.match") as mock_match:
        with pytest.raises(ResumeReadError, match=ERR_WRONG_TYPE_OR_SIZE):
            run_check(bad_file, "", "Python JD", state=state, now=1000.0)
        mock_match.assert_not_called()
    assert state.get("check_count", 0) == 0


def test_rate_limit_blocks_11th_check_and_resets_after_window():
    state: dict = {}
    fake_result = {
        "score": 80,
        "match_rate": 80,
        "matched": [],
        "missing": [],
        "issues": ["1", "2", "3"],
        "summary": "Good fit.",
        "rewrites": [],
    }
    with patch("app.match", return_value=fake_result) as mock_match:
        for i in range(MAX_CHECKS_PER_HOUR):
            out = run_check(None, "Python resume", "Python JD", state=state, now=1000.0 + i)
            assert out["match"]["score"] == 80
        assert mock_match.call_count == MAX_CHECKS_PER_HOUR

        # 11th check in same window is blocked with no API call
        with pytest.raises(AppInputError, match=ERR_RATE_LIMIT):
            run_check(None, "Python resume", "Python JD", state=state, now=2000.0)
        assert mock_match.call_count == MAX_CHECKS_PER_HOUR

        # After 1 hour (3600s from first counted check at 1000.0), window resets
        assert rate_limit_allows(state=state, now=1000.0 + WINDOW_SECONDS) is True
        out = run_check(None, "Python resume", "Python JD", state=state, now=1000.0 + WINDOW_SECONDS)
        assert out["match"]["score"] == 80


def test_api_failure_still_consumes_quota():
    state: dict = {}
    with patch("app.match", side_effect=LLMError(ERR_API_FAILURE)):
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            run_check(None, "Python resume", "Python JD", state=state, now=500.0)
    assert state["check_count"] == 1
    record_check(state=state, now=501.0)
    assert state["check_count"] == 2
