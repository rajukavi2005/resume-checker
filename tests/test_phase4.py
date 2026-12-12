"""Phase 4 unit tests for embeddings, cosine similarity, and scoring math."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from llm import ERR_API_FAILURE, LLMError, embed
from match import HIGH, LOW, score, similarity


def test_similarity_zero_vector_and_dimension_mismatch():
    assert similarity([0.0, 0.0, 0.0], [1.0, 2.0, 3.0]) == 0.0
    assert similarity([1.0, 2.0], [0.0, 0.0]) == 0.0
    assert similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="dimension mismatch"):
        similarity([1.0, 2.0], [1.0, 2.0, 3.0])


def test_score_math_required_vs_preferred_and_unweighted_match_rate():
    # Two terms: one required (weight 2), one preferred (weight 1); total weight = 3.
    # Fix sim = LOW so semantic = 0 and score depends purely on coverage.
    req_missing = score(
        [
            {"term": "Python", "importance": "required", "found": False, "evidence": ""},
            {"term": "Docker", "importance": "preferred", "found": True, "evidence": "Docker"},
        ],
        sim=LOW,
    )
    pref_missing = score(
        [
            {"term": "Python", "importance": "required", "found": True, "evidence": "Python"},
            {"term": "Docker", "importance": "preferred", "found": False, "evidence": ""},
        ],
        sim=LOW,
    )
    assert req_missing["match_rate"] == 50
    assert pref_missing["match_rate"] == 50
    # 1/3 * 70 = 23 vs 2/3 * 70 = 47
    assert req_missing["score"] < pref_missing["score"]
    assert req_missing["score"] == 23
    assert pref_missing["score"] == 47


def test_semantic_clamp_at_and_beyond_low_and_high():
    base = [{"term": "Python", "importance": "required", "found": False, "evidence": ""}]
    assert score(base, sim=LOW - 0.5)["score"] == 0
    assert score(base, sim=LOW)["score"] == 0
    assert score(base, sim=HIGH)["score"] == 30
    assert score(base, sim=HIGH + 0.5)["score"] == 30


def test_score_empty_results_raises_value_error():
    with pytest.raises(ValueError):
        score([], sim=0.5)


def test_embed_retries_once_then_raises_llm_error():
    with patch("llm._embed_once", side_effect=[RuntimeError("timeout"), RuntimeError("timeout")]) as mock_embed:
        with pytest.raises(LLMError, match=ERR_API_FAILURE):
            embed("sample text")
        assert mock_embed.call_count == 2

    with patch("llm._embed_once", side_effect=[RuntimeError("transient"), [0.1, 0.2, 0.3]]) as mock_embed:
        vec = embed("sample text")
        assert mock_embed.call_count == 2
        assert vec == [0.1, 0.2, 0.3]
