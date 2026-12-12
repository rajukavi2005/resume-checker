"""Phase 2 dataset and manual label integrity tests."""

from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_dataset_and_manual_labels_integrity():
    jds = json.loads((DATA_DIR / "jds.json").read_text(encoding="utf-8"))
    resumes = json.loads((DATA_DIR / "resumes.json").read_text(encoding="utf-8"))
    labels = json.loads((DATA_DIR / "labels.json").read_text(encoding="utf-8"))

    assert len(jds) == 5
    assert len(resumes) == 3
    pairs = labels["pairs"]
    assert len(pairs) == 15

    tuning = [p for p in pairs if p["split"] == "tuning"]
    held_out = [p for p in pairs if p["split"] == "held_out"]
    assert len(tuning) == 6
    assert len(held_out) == 9
    assert {p["jd_id"] for p in tuning} == {"JD1", "JD2"}
    assert {p["jd_id"] for p in held_out} == {"JD3", "JD4", "JD5"}

    seen_ids = set()
    for pair in pairs:
        pid = pair["pair_id"]
        assert pid not in seen_ids
        seen_ids.add(pid)
        assert pair["jd_id"] in jds
        assert pair["resume_id"] in resumes
        assert pair["terms"]

        total_w = 0
        matched_w = 0
        for item in pair["terms"]:
            assert item["importance"] in {"required", "preferred"}
            assert isinstance(item["present"], bool)
            w = 2 if item["importance"] == "required" else 1
            total_w += w
            if item["present"]:
                matched_w += w
        expected_score = round(100 * matched_w / total_w)
        assert pair["manual_score"] == expected_score
