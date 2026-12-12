"""Phase 3 tests for privacy.py, llm.py term extraction/checking, and verify_evidence."""

from __future__ import annotations

from unittest.mock import patch

import pytest

import llm
from llm import ERR_API_FAILURE, LLMError, check_terms, extract_terms
from match import verify_evidence
from privacy import has_phone, redact


def test_redact_masks_email_phone_and_links_without_masking_years():
    text = (
        "Alex Rivera (2025)\n"
        "Email: alex.rivera@example.com\n"
        "Phone: +1-555-010-1234\n"
        "GitHub: https://github.com/alexrivera-dev/1234567"
    )
    masked = redact(text)
    assert "alex.rivera@example.com" not in masked
    assert "555-010-1234" not in masked
    assert "https://github.com" not in masked
    assert "[EMAIL]" in masked
    assert "[PHONE]" in masked
    assert "[LINK]" in masked
    assert "2025" in masked
    assert has_phone(text) is True
    assert has_phone("Graduated in 2025") is False


def test_extract_terms_invalid_json_retries_once_then_errors():
    with patch("llm._generate_json", side_effect=[ValueError("bad json"), ValueError("bad json")]) as mock_gen:
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            extract_terms("Required: Python, SQL")
        assert mock_gen.call_count == 2


def test_extract_terms_retry_succeeds_on_second_attempt():
    valid = {"terms": [{"term": "Python", "importance": "required"}]}
    with patch("llm._generate_json", side_effect=[ValueError("bad json"), valid]) as mock_gen:
        terms = extract_terms("Required: Python")
        assert mock_gen.call_count == 2
        assert terms == [{"term": "Python", "importance": "required"}]


def test_extract_terms_rejects_zero_terms_duplicates_and_unknown_importance():
    with patch("llm._generate_json", return_value={"terms": []}):
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            extract_terms("Required: Python")

    dup_payload = {
        "terms": [
            {"term": "SQL", "importance": "required"},
            {"term": "  sql. ", "importance": "preferred"},
        ]
    }
    with patch("llm._generate_json", return_value=dup_payload) as mock_gen:
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            extract_terms("Required: SQL")
        assert mock_gen.call_count == 2

    bad_imp = {"terms": [{"term": "SQL", "importance": "nice-to-have"}]}
    with patch("llm._generate_json", return_value=bad_imp):
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            extract_terms("Required: SQL")


def test_check_terms_validation_and_found_false_normalization():
    terms = [{"term": "Python", "importance": "required"}, {"term": "Docker", "importance": "preferred"}]

    # Missing term -> retry once -> error
    with patch(
        "llm._generate_json",
        return_value={"results": [{"term": "Python", "found": True, "evidence": "Python dev"}]},
    ) as mock_gen:
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            check_terms("Python dev", terms)
        assert mock_gen.call_count == 2

    # Extra term -> error
    with patch(
        "llm._generate_json",
        return_value={
            "results": [
                {"term": "Python", "found": True, "evidence": "Python dev"},
                {"term": "Docker", "found": False, "evidence": ""},
                {"term": "AWS", "found": False, "evidence": ""},
            ]
        },
    ):
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            check_terms("Python dev", terms)

    # found=True with empty evidence -> error
    with patch(
        "llm._generate_json",
        return_value={
            "results": [
                {"term": "Python", "found": True, "evidence": "   "},
                {"term": "Docker", "found": False, "evidence": ""},
            ]
        },
    ):
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            check_terms("Python dev", terms)

    # found=False normalizes evidence to ""
    with patch(
        "llm._generate_json",
        return_value={
            "results": [
                {"term": "Python", "found": True, "evidence": "Python dev"},
                {"term": "Docker", "found": False, "evidence": "no docker"},
            ]
        },
    ):
        res = check_terms("Python dev", terms)
        assert res[1] == {"term": "Docker", "found": False, "evidence": ""}


def test_verify_evidence_downgrades_fake_quote_and_keeps_valid_quote():
    resume = "Built REST APIs using   Python and FastAPI."
    results = [
        {"term": "Python", "found": True, "evidence": "using python and fastapi"},
        {"term": "Docker", "found": True, "evidence": "Deployed Kubernetes and Docker clusters"},
    ]
    verified = verify_evidence(results, resume)
    assert verified[0] == {"term": "Python", "found": True, "evidence": "using python and fastapi"}
    assert verified[1] == {"term": "Docker", "found": False, "evidence": ""}


@pytest.mark.live
def test_live_negation_docker_marked_missing():
    from tests.conftest import has_live_api_key

    if not has_live_api_key():
        pytest.skip("GROQ_API_KEY not configured")
    terms = [{"term": "Docker", "importance": "required"}]
    res = check_terms("No experience with Docker, eager to learn.", terms)
    assert res[0]["found"] is False
