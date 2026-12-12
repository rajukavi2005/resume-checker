"""Skill matching and scoring helpers."""

from __future__ import annotations

import math
from typing import Any

from llm import (
    ERR_API_FAILURE,
    LLMError,
    check_terms,
    embed,
    extract_terms,
    write_feedback,
)
from skills import find_skills

LOW = 0.2
HIGH = 0.8
_WEIGHTS = {"required": 2, "preferred": 1}


def _collapse_ws(text: str) -> str:
    return " ".join(text.lower().split())


def verify_evidence(
    results: list[dict[str, Any]],
    resume_text: str,
) -> list[dict[str, Any]]:
    """Downgrade any found=True result whose evidence quote is not in resume_text."""
    norm_resume = _collapse_ws(resume_text)
    verified: list[dict[str, Any]] = []
    for item in results:
        entry = dict(item)
        if entry.get("found"):
            evidence = str(entry.get("evidence", ""))
            norm_evidence = _collapse_ws(evidence)
            if not norm_evidence or norm_evidence not in norm_resume:
                entry["found"] = False
                entry["evidence"] = ""
        else:
            entry["evidence"] = ""
        verified.append(entry)
    return verified


def similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity; 0.0 on zero-norm vector; ValueError on dimension mismatch."""
    if len(a) != len(b):
        raise ValueError(f"Embedding dimension mismatch: {len(a)} vs {len(b)}")
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (norm_a * norm_b)


def score(results: list[dict[str, Any]], sim: float) -> dict[str, Any]:
    """Compute blended ATS score (70% weighted coverage, 30% clamped semantic similarity)."""
    if not results:
        raise ValueError("Cannot score empty results")

    total_weight = 0
    matched_weight = 0
    matched: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []

    for item in results:
        importance = str(item.get("importance", "required")).lower()
        weight = _WEIGHTS.get(importance, 1)
        total_weight += weight
        if item.get("found"):
            matched_weight += weight
            matched.append(
                {
                    "term": item["term"],
                    "importance": importance,
                    "evidence": item.get("evidence", ""),
                }
            )
        else:
            missing.append(
                {
                    "term": item["term"],
                    "importance": importance,
                }
            )

    if total_weight == 0:
        raise ValueError("Total weight cannot be zero")

    coverage = matched_weight / total_weight
    semantic = max(0.0, min(1.0, (sim - LOW) / (HIGH - LOW)))
    final_score = round(100 * (0.7 * coverage + 0.3 * semantic))
    match_rate = round(100 * len(matched) / len(results))

    return {
        "score": final_score,
        "match_rate": match_rate,
        "matched": matched,
        "missing": missing,
    }


def keyword_match(resume_text: str, jd_text: str) -> dict[str, object]:
    """Compute local keyword baseline score and missing skills against SKILLS."""
    jd = find_skills(jd_text)
    if not jd:
        return {"score": 0, "missing": []}
    resume_skills = find_skills(resume_text)
    matched_count = len(resume_skills & jd)
    return {
        "score": round(100 * matched_count / len(jd)),
        "missing": sorted(jd - resume_skills),
    }


def match(resume_text: str, jd_text: str) -> dict[str, Any]:
    """Run the full LLM + embedding matching pipeline on redacted resume and JD texts."""
    terms = extract_terms(jd_text)
    checked = check_terms(resume_text, terms)
    for item, term_meta in zip(checked, terms):
        item["importance"] = term_meta["importance"]

    verified = verify_evidence(checked, resume_text)
    resume_vec = embed(resume_text)
    jd_vec = embed(jd_text)
    try:
        sim = similarity(resume_vec, jd_vec)
    except ValueError as exc:
        raise LLMError(ERR_API_FAILURE) from exc

    scored = score(verified, sim)
    feedback = write_feedback(resume_text, jd_text, scored["missing"])

    return {
        "score": scored["score"],
        "match_rate": scored["match_rate"],
        "matched": scored["matched"],
        "missing": scored["missing"],
        "issues": feedback["issues"],
        "summary": feedback["summary"],
        "rewrites": feedback["rewrites"],
    }
