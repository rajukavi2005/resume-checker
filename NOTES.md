# Development Notes

Log of decisions, tuning adjustments, problems, and fixes.

## Phase 0
- Initialized repository structure, `.gitignore`, `.env.example`, `requirements.txt`, and `README.md`.
- Selected Groq for LLM requests and sentence-transformers for local embeddings.

## Phases 1–6
- Implemented `extract.py`, `skills.py`, `privacy.py`, `llm.py`, `match.py`, `suggest.py`, `app.py`, and `data/` (5 fake JDs, 3 fake resumes, 15 blind manual labels).
- Boundary regex in `skills.py` uses `(?![A-Za-z0-9_+#])` for `"c"` so `"c"` does not match inside `"c++"` or `"c#"`.
- Kept initial `LOW = 0.2` and `HIGH = 0.8` in `match.py`.

## Phase 7
- Built `tests/eval_pairs.py` for offline (`keyword_match`) and `--live` (`match`) evaluation on the 15 pairs.
- Offline evaluation completed: held-out average `|keyword - manual|` = 3.3 points, 100% missing-skill recall, 0 false missing.
- Live LLM evaluation and 5-run stability check were not executed because `GROQ_API_KEY` is not yet configured in `.env`.

