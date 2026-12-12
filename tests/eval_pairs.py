"""Evaluation harness for §11 (manual vs keyword_match vs match on 15 pairs)."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from llm import LLMError, normalize_term
from match import keyword_match, match
from privacy import redact

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
WEIGHTS = {"required": 2, "preferred": 1}


def _weighted_coverage(matched: list[dict[str, Any]], missing: list[dict[str, Any]]) -> int:
    total_w = 0
    matched_w = 0
    for item in matched:
        w = WEIGHTS.get(str(item.get("importance", "required")).lower(), 1)
        total_w += w
        matched_w += w
    for item in missing:
        w = WEIGHTS.get(str(item.get("importance", "required")).lower(), 1)
        total_w += w
    if total_w == 0:
        return 0
    return round(100 * matched_w / total_w)


def _missing_metrics(
    manual_terms: list[dict[str, Any]],
    predicted_missing: list[str],
) -> tuple[int, int, int]:
    """Return (manual_missing_count, detected_missing_count, false_missing_count)."""
    manual_missing = {
        normalize_term(t["term"]) for t in manual_terms if not t["present"]
    }
    manual_present = {
        normalize_term(t["term"]) for t in manual_terms if t["present"]
    }
    pred_set = {normalize_term(t) for t in predicted_missing}
    detected = len(manual_missing & pred_set)
    false_missing = len(manual_present & pred_set)
    return len(manual_missing), detected, false_missing


def run_evaluation(run_live: bool = False, stability_pair: str = "JD1_R1") -> None:
    load_dotenv()
    jds = json.loads((DATA_DIR / "jds.json").read_text(encoding="utf-8"))
    resumes = json.loads((DATA_DIR / "resumes.json").read_text(encoding="utf-8"))
    labels = json.loads((DATA_DIR / "labels.json").read_text(encoding="utf-8"))

    has_key = bool(os.getenv("GROQ_API_KEY", "").strip())
    if run_live and not has_key:
        raise RuntimeError("GROQ_API_KEY is not set; cannot run --live evaluation.")

    print("| Pair | Split | Manual | Keyword | KW Missing Recall | KW False Missing | LLM Coverage | LLM Blended | LLM Missing Recall | LLM False Missing |")
    print("|------|-------|--------|---------|-------------------|------------------|--------------|-------------|--------------------|-------------------|")

    held_out_kw_diffs: list[int] = []
    held_out_llm_cov_diffs: list[int] = []
    held_out_llm_missing_total = 0
    held_out_llm_missing_detected = 0

    for pair in labels["pairs"]:
        pid = pair["pair_id"]
        split = pair["split"]
        manual_score = pair["manual_score"]
        jd_text = jds[pair["jd_id"]]["text"]
        res_text = resumes[pair["resume_id"]]["text"]

        kw = keyword_match(res_text, jd_text)
        kw_m_tot, kw_m_det, kw_false = _missing_metrics(pair["terms"], kw["missing"])
        kw_recall = f"{kw_m_det}/{kw_m_tot}"

        if split == "held_out":
            held_out_kw_diffs.append(abs(kw["score"] - manual_score))

        if run_live:
            llm_res = None
            for attempt in range(5):
                try:
                    llm_res = match(redact(res_text), redact(jd_text))
                    break
                except LLMError:
                    if attempt == 4:
                        raise
                    time.sleep(5 * (attempt + 1))
            time.sleep(1)
            llm_cov = _weighted_coverage(llm_res["matched"], llm_res["missing"])
            llm_blend = llm_res["score"]
            llm_missing_terms = [m["term"] for m in llm_res["missing"]]
            l_tot, l_det, l_false = _missing_metrics(pair["terms"], llm_missing_terms)
            llm_recall = f"{l_det}/{l_tot}"
            if split == "held_out":
                held_out_llm_cov_diffs.append(abs(llm_cov - manual_score))
                held_out_llm_missing_total += l_tot
                held_out_llm_missing_detected += l_det
            llm_cols = f"{llm_cov} | {llm_blend} | {llm_recall} | {l_false}"
        else:
            llm_cols = "N/A | N/A | N/A | N/A"

        print(
            f"| {pid} | {split} | {manual_score} | {kw['score']} | {kw_recall} | {kw_false} | {llm_cols} |"
        )

    avg_kw_diff = sum(held_out_kw_diffs) / len(held_out_kw_diffs)
    print(f"\nHeld-out avg |keyword - manual|: {avg_kw_diff:.1f} pts")

    if run_live:
        avg_llm_diff = sum(held_out_llm_cov_diffs) / len(held_out_llm_cov_diffs)
        recall_pct = (
            100.0 * held_out_llm_missing_detected / held_out_llm_missing_total
            if held_out_llm_missing_total
            else 0.0
        )
        print(f"Held-out avg |LLM coverage - manual|: {avg_llm_diff:.1f} pts")
        print(f"Held-out missing-skill recall: {recall_pct:.1f}%")

        target = next(p for p in labels["pairs"] if p["pair_id"] == stability_pair)
        scores: list[int] = []
        for _ in range(5):
            for attempt in range(5):
                try:
                    scores.append(
                        match(
                            redact(resumes[target["resume_id"]]["text"]),
                            redact(jds[target["jd_id"]]["text"]),
                        )["score"]
                    )
                    break
                except LLMError:
                    if attempt == 4:
                        raise
                    time.sleep(5 * (attempt + 1))
            time.sleep(1)
        print(f"Stability ({stability_pair} x5): min={min(scores)}, max={max(scores)}, scores={scores}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Run live Groq evaluation")
    parser.add_argument("--stability-pair", default="JD1_R1")
    args = parser.parse_args()
    run_evaluation(run_live=args.live, stability_pair=args.stability_pair)
