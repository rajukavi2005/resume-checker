# Resume + Job Match Analyzer

Compare one resume with one job description (JD) to get an estimated ATS score, keyword match rate, matched and missing terms, top issues, summary, rewrite tips, and basic ATS readability checks.

## Setup

1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Set `GROQ_API_KEY` (and optionally `LLM_MODEL` and `EMBED_MODEL`) in `.env`.

4. Run the app:
   ```powershell
   streamlit run app.py
   ```

5. Run offline tests:
   ```powershell
   pytest -m "not live"
   ```

6. Run evaluation harness (offline keyword baseline, or `--live` once `GROQ_API_KEY` is set):
   ```powershell
   python -m tests.eval_pairs
   python -m tests.eval_pairs --live
   ```

## Pipeline Flow

```text
Resume (PDF/DOCX/TXT or pasted) + JD
  -> Input validation (type, <=10 MB, non-empty, <=10,000 chars)
  -> Session rate limit check (10/hour) + record_check()
  -> Local ATS readability checks (unredacted resume)
  -> Privacy redaction (mask email, phone, URLs -> [EMAIL], [PHONE], [LINK])
  -> LLM extract_terms(JD) -> check_terms(resume, terms) -> verify_evidence()
  -> Embed resume & JD (local sentence-transformers) -> cosine similarity -> blended score (70% coverage + 30% semantic)
  -> LLM write_feedback() -> grounded rewrite tips + 3-5 issues + summary
```

## Evaluation (15 Synthetic Pairs)

Manual labels were written blind by a single annotator before running any tool (`JD1`–`JD2` tuning, `JD3`–`JD5` held-out). Live LLM columns are marked `N/A` until `GROQ_API_KEY` is configured and `python -m tests.eval_pairs --live` is run.

| Pair | Split | Manual | Keyword | KW Missing Recall | KW False Missing | LLM Coverage | LLM Blended |
|------|-------|--------|---------|-------------------|------------------|--------------|-------------|
| JD1_R1 | tuning | 83 | 73 | 4/4 | 0 | N/A | N/A |
| JD1_R2 | tuning | 26 | 20 | 11/11 | 0 | N/A | N/A |
| JD1_R3 | tuning | 26 | 27 | 11/11 | 0 | N/A | N/A |
| JD2_R1 | tuning | 21 | 20 | 12/12 | 0 | N/A | N/A |
| JD2_R2 | tuning | 79 | 73 | 4/4 | 0 | N/A | N/A |
| JD2_R3 | tuning | 4 | 7 | 14/14 | 0 | N/A | N/A |
| JD3_R1 | held_out | 42 | 36 | 9/9 | 0 | N/A | N/A |
| JD3_R2 | held_out | 8 | 7 | 13/13 | 0 | N/A | N/A |
| JD3_R3 | held_out | 92 | 86 | 2/2 | 0 | N/A | N/A |
| JD4_R1 | held_out | 36 | 38 | 10/10 | 0 | N/A | N/A |
| JD4_R2 | held_out | 12 | 12 | 13/13 | 0 | N/A | N/A |
| JD4_R3 | held_out | 8 | 12 | 14/14 | 0 | N/A | N/A |
| JD5_R1 | held_out | 56 | 53 | 9/9 | 0 | N/A | N/A |
| JD5_R2 | held_out | 25 | 21 | 15/15 | 0 | N/A | N/A |
| JD5_R3 | held_out | 62 | 58 | 8/8 | 0 | N/A | N/A |

- Held-out average `|keyword - manual|`: **3.3 points**.
- Live LLM evaluation and 5-run stability check: pending `GROQ_API_KEY`.

## Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub. Ensure `.env`, `.venv/`, `.streamlit/secrets.toml`, and any real resume files are not in git history. Keep the `.gitignore` rules in place.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and click **New app**.
3. Select your GitHub repository, branch, and set **Main file path** to `app.py`.
4. Open **Advanced settings → Secrets** (or **App settings → Secrets**) and add your real Groq API key and the model settings:
   ```toml
   GROQ_API_KEY = "paste-your-real-groq-api-key-here"
   LLM_MODEL = "qwen/qwen3.8-27b"
   EMBED_MODEL = "all-MiniLM-L6-v2"
   ```
5. Deploy and verify the live link with **"Try an example"** and a test resume/JD check.
6. Copy the deployed app URL into `APP_URL` in `landing/script.js` to enable the landing page buttons.
   - Live URL: _Add after deployment_

## Known Limitations

- Not a real employer ATS; the score is an estimate.
- The model can still misjudge skills.
- Redaction masks contact details only; names and addresses may remain.
- The session rate limit resets on page reload, so it does not protect the API quota from abuse.
- Scanned PDFs are not supported; multi-column layouts may extract in the wrong order.
- Embeddings run locally via sentence-transformers (no external embedding API needed).
