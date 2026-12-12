"""Streamlit UI and session-state orchestration for Resume + Job Match Analyzer."""

from __future__ import annotations

import html
import os
import time
from typing import Any, MutableMapping

import streamlit as st

from extract import ERR_TOO_LONG, MAX_TEXT_CHARS, ResumeReadError, read_resume
from llm import ERR_API_FAILURE, LLMError
from match import match
from privacy import redact
from suggest import ats_checks

MAX_CHECKS_PER_HOUR = 10
WINDOW_SECONDS = 3600

ERR_MISSING_INPUT = "Add both a resume and a job description."
ERR_RATE_LIMIT = "Limit reached. Try again later."

EXAMPLE_RESUME = """Alex Rivera
Email: alex.rivera@example.com | Phone: +1-555-010-1234 | GitHub: https://github.com/alexrivera-dev

Summary
Computer Science graduate focused on backend web development, APIs, and relational databases.

Skills
Languages: Python, SQL, Bash, HTML, CSS
Frameworks & Tools: FastAPI, Django, PostgreSQL, Docker, Git, GitHub, pytest, Linux, REST API

Projects
Task Tracker API (Python, FastAPI, PostgreSQL, Docker)
- Built a REST API with JWT authentication and CRUD endpoints backed by PostgreSQL.
- Wrote 35 unit and integration tests using pytest and containerized the service with Docker.

Campus Library Portal (Django, SQL, HTML, CSS)
- Developed book search and borrowing workflows using Django and PostgreSQL.
- Managed source code with Git and deployed on a Linux VM.

Education
B.S. in Computer Science, State University (2025)
"""

EXAMPLE_JD = """Junior Python Backend Developer

About the Role:
We are hiring a fresher backend developer to build and maintain internal web services and APIs.

Required:
- Strong programming fundamentals in Python
- Experience building REST APIs using FastAPI or Django
- Working knowledge of SQL and PostgreSQL
- Familiarity with Git version control and Linux command line
- Writing unit tests with pytest

Preferred:
- Exposure to Docker containers
- Basic understanding of Redis caching
- Experience with CI/CD pipelines such as GitHub Actions
- Knowledge of AWS fundamentals
"""


class AppInputError(ValueError):
    """Raised when user inputs or rate limits fail validation."""


def _sync_streamlit_secrets() -> None:
    """Populate environment variables from Streamlit secrets when available."""
    try:
        for key in ("GROQ_API_KEY", "LLM_MODEL", "EMBED_MODEL"):
            if not os.getenv(key) and key in st.secrets:
                os.environ[key] = str(st.secrets[key])
    except Exception:
        pass


def _reset_if_expired(state: MutableMapping[str, Any], now: float) -> None:
    window_start = state.get("rate_window_start")
    if window_start is None or (now - float(window_start)) >= WINDOW_SECONDS:
        state["rate_window_start"] = None
        state["check_count"] = 0


def rate_limit_allows(
    state: MutableMapping[str, Any] | None = None,
    now: float | None = None,
) -> bool:
    """Return True if the current session is within the hourly check limit."""
    target = st.session_state if state is None else state
    current = time.time() if now is None else now
    _reset_if_expired(target, current)
    return int(target.get("check_count", 0)) < MAX_CHECKS_PER_HOUR


def record_check(
    state: MutableMapping[str, Any] | None = None,
    now: float | None = None,
) -> None:
    """Record one counted check in session state (call only after input validation)."""
    target = st.session_state if state is None else state
    current = time.time() if now is None else now
    _reset_if_expired(target, current)
    if target.get("rate_window_start") is None:
        target["rate_window_start"] = current
        target["check_count"] = 1
    else:
        target["check_count"] = int(target.get("check_count", 0)) + 1


def validate_inputs(
    uploaded_file: Any,
    pasted_resume: str,
    jd_text: str,
) -> tuple[str, str]:
    """Validate uploaded/pasted resume and JD text per FR1-FR3 and §6.5."""
    jd_clean = (jd_text or "").strip()
    if uploaded_file is not None:
        resume_text = read_resume(uploaded_file, getattr(uploaded_file, "name", ""))
    else:
        resume_text = pasted_resume or ""

    if not resume_text.strip() or not jd_clean:
        raise AppInputError(ERR_MISSING_INPUT)

    if len(resume_text) > MAX_TEXT_CHARS or len(jd_text) > MAX_TEXT_CHARS:
        raise AppInputError(ERR_TOO_LONG)

    return resume_text, jd_text


def run_check(
    uploaded_file: Any,
    pasted_resume: str,
    jd_text: str,
    state: MutableMapping[str, Any] | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Execute the §6.4 pipeline: validate -> rate limit -> ATS -> redact -> match."""
    resume_text, valid_jd = validate_inputs(uploaded_file, pasted_resume, jd_text)

    if not rate_limit_allows(state=state, now=now):
        raise AppInputError(ERR_RATE_LIMIT)
    record_check(state=state, now=now)

    ats = ats_checks(resume_text)
    redacted_resume = redact(resume_text)
    redacted_jd = redact(valid_jd)
    result = match(redacted_resume, redacted_jd)
    return {"match": result, "ats": ats}


def _render_char_count(label: str, length: int) -> str:
    if length > MAX_TEXT_CHARS:
        return f'<span class="char-count over">{html.escape(label)}: {length:,} / {MAX_TEXT_CHARS:,} characters (over limit)</span>'
    return f'<span class="char-count">{html.escape(label)}: {length:,} / {MAX_TEXT_CHARS:,} characters</span>'


def _set_inputs(resume_val: str, jd_val: str) -> None:
    st.session_state["resume_text"] = resume_val
    st.session_state["jd_text"] = jd_val
    st.session_state["uploader_key"] = st.session_state.get("uploader_key", 0) + 1
    st.session_state["last_output"] = None
    st.session_state["last_error"] = None


def _load_example() -> None:
    _set_inputs(EXAMPLE_RESUME, EXAMPLE_JD)


def _clear_inputs() -> None:
    _set_inputs("", "")


def _escape(text: str) -> str:
    """Escape text for safe HTML rendering."""
    return html.escape(text or "")


def _skill_pill(term: str, matched: bool = True) -> str:
    """Render a skill pill."""
    cls = "matched" if matched else "missing"
    label = "Matched" if matched else "Missing"
    return f'<span class="skill-pill {cls}" title="{label}: {_escape(term)}">{_escape(term)}</span>'


def _render_score_card(score: int) -> str:
    """Render the estimated score with a short explanation."""
    return f'''
    <div class="score-card">
      <div class="score-value">{score}</div>
      <div class="score-label">Estimated match score</div>
      <div class="score-progress">
        <div class="score-progress-bar" style="width: {score}%;"></div>
      </div>
      <p class="score-explainer">A guide based on extracted skill coverage and text similarity, not an employer ATS result.</p>
    </div>
    '''


def _render_missing_skills(missing: list[dict[str, Any]]) -> str:
    """Render missing skills section."""
    if not missing:
        return '<p style="color: var(--muted);">No missing skills!</p>'
    pills = "".join(_skill_pill(item["term"], matched=False) for item in missing)
    return f'''
    <div class="skill-list">
      {pills}
    </div>
    '''


def _render_matched_skills(matched: list[dict[str, Any]]) -> str:
    """Render matched skills section."""
    if not matched:
        return '<p style="color: var(--muted);">No matched skills.</p>'
    pills = "".join(
        f'<span class="skill-pill matched" title="Matched: {_escape(item["term"])} ({_escape(item["importance"])})">{_escape(item["term"])}</span>'
        for item in matched
    )
    return f'''
    <div class="skill-list">
      {pills}
    </div>
    '''


def _render_rewrite_tips(rewrites: list[dict[str, str]]) -> str:
    """Render rewrite tips as before/after cards."""
    if not rewrites:
        return '<p style="color: var(--muted);">No bullet rewrites available for this resume.</p>'
    cards = []
    for idx, rw in enumerate(rewrites, start=1):
        before = _escape(rw["before"])
        after = _escape(rw["after"])
        cards.append(f'''
        <div class="rewrite-card">
          <span class="rewrite-label">Rewrite {idx}</span>
          <div class="rewrite-before"><strong>Before:</strong> {before}</div>
          <div class="rewrite-after"><strong>After:</strong> {after}</div>
        </div>
        ''')
    return "".join(cards)


def _render_ats_checks(ats: list[dict[str, object]]) -> str:
    """Render ATS readability checklist."""
    items = []
    for check in ats:
        passed = check.get("passed", False)
        icon = "✓" if passed else "✗"
        icon_class = "pass" if passed else "fail"
        tip = check.get("tip", "")
        tip_html = f'<div class="ats-tip">{_escape(tip)}</div>' if tip else ""
        items.append(f'''
        <div class="ats-item">
          <span class="ats-icon {icon_class}">{icon}</span>
          <div>
            <div class="ats-text">{_escape(check.get("check", ""))}</div>
            {tip_html}
          </div>
        </div>
        ''')
    return f'<div class="ats-checklist">{"".join(items)}</div>'


def _render_results(res: dict[str, Any], ats: list[dict[str, object]]) -> str:
    """Render all result sections, including generated feedback."""
    sections = [
        f'<h2 class="section-header">Match Score <span class="badge">{res["match_rate"]}% keyword match</span></h2>',
        _render_score_card(res["score"]),
        f'<h2 class="section-header">Fit Summary</h2><p class="fit-summary">{_escape(res.get("summary", ""))}</p>',
        '<h2 class="section-header">Top Issues</h2>',
        _render_issues(res.get("issues", [])),
        f'<h2 class="section-header">Missing Skills</h2>',
        _render_missing_skills(res["missing"]),
        f'<h2 class="section-header">Matched Skills</h2>',
        _render_matched_skills(res["matched"]),
        f'<h2 class="section-header">Rewrite Tips</h2>',
        _render_rewrite_tips(res["rewrites"]),
        f'<h2 class="section-header">ATS Readability Checklist</h2>',
        _render_ats_checks(ats),
    ]
    return "".join(sections)


def _render_issues(issues: list[str]) -> str:
    """Render generated issues as escaped list items."""
    if not issues:
        return '<p style="color: var(--muted);">No major issues identified.</p>'
    items = "".join(f"<li>{_escape(issue)}</li>" for issue in issues)
    return f'<ul class="issue-list">{items}</ul>'


def _render_error(message: str) -> str:
    """Render error state."""
    return f'<div class="error-card">{_escape(message)}</div>'


def _render_loading() -> str:
    """Render loading state."""
    return '<div class="loading-card">Analyzing resume and job description…</div>'


def _render_empty() -> str:
    """Render empty state."""
    return '<div class="empty-card">Add your resume and a job description, then click <strong>Check match</strong> to see your results.</div>'


def main() -> None:
    st.set_page_config(page_title="Resume + Job Match Analyzer", page_icon="📄", layout="wide")
    _sync_streamlit_secrets()

    if "resume_text" not in st.session_state:
        st.session_state["resume_text"] = ""
    if "jd_text" not in st.session_state:
        st.session_state["jd_text"] = ""
    if "uploader_key" not in st.session_state:
        st.session_state["uploader_key"] = 0
    if "last_output" not in st.session_state:
        st.session_state["last_output"] = None
    if "last_error" not in st.session_state:
        st.session_state["last_error"] = None
    if "is_checking" not in st.session_state:
        st.session_state["is_checking"] = False

    # Title and description
    st.html('''
    <h1 style="font-family: var(--font-heading); font-weight: 700; font-size: clamp(2.5rem, 6vw, 4.5rem); line-height: 1.05; color: var(--ink); margin-bottom: 0.5rem;">
      Resume + Job Match Analyzer
    </h1>
    <p style="font-size: 1.125rem; color: var(--muted); max-width: 65ch; margin-bottom: 1.5rem;">
      Compare your resume against a job description to see an estimated ATS score, skill gaps, and rewrite tips.
    </p>
    ''')

    # Privacy notice
    st.html('''
    <div class="privacy-notice">
      <strong>Privacy notice:</strong> Emails, phone numbers, and links are masked before sending text to a third-party AI service, which may retain or process submitted text under its own terms. No text is saved locally.
    </div>
    ''')

    # Input columns
    col_left, col_right = st.columns(2)

    with col_left:
        st.html('<h2 style="font-family: var(--font-heading); font-weight: 700; font-size: 1.25rem; color: var(--ink); margin-bottom: 0.75rem;">Resume</h2>')

        uploaded_file = st.file_uploader(
            "Upload resume (PDF, DOCX, or TXT, up to 10 MB)",
            type=["pdf", "docx", "txt"],
            key=f"uploader_{st.session_state['uploader_key']}",
            label_visibility="collapsed",
        )

        extracted_preview_error: str | None = None
        if uploaded_file is not None:
            try:
                extracted_text = read_resume(uploaded_file, uploaded_file.name)
                st.html(_render_char_count("Extracted text", len(extracted_text)))
            except ResumeReadError as exc:
                extracted_preview_error = str(exc)
                st.html(_render_error(extracted_preview_error))

        pasted_resume = st.text_area(
            "Or paste resume text",
            key="resume_text",
            height=260,
            placeholder="Paste your resume text here...",
            label_visibility="collapsed",
        )
        st.html(_render_char_count("Pasted resume", len(pasted_resume)))

    with col_right:
        st.html('<h2 style="font-family: var(--font-heading); font-weight: 700; font-size: 1.25rem; color: var(--ink); margin-bottom: 0.75rem;">Job Description</h2>')

        jd_text = st.text_area(
            "Paste job description",
            key="jd_text",
            height=340,
            placeholder="Paste the target job description here...",
            label_visibility="collapsed",
        )
        st.html(_render_char_count("Job description", len(jd_text)))

    # Action buttons
    btn_col1, btn_col2, btn_col3 = st.columns([1, 2, 1])
    with btn_col1:
        st.button("Try an example", use_container_width=True, on_click=_load_example, type="secondary")
    with btn_col2:
        check_clicked = st.button("Check match", type="primary", use_container_width=True, disabled=st.session_state["is_checking"])
    with btn_col3:
        st.button("Clear", use_container_width=True, on_click=_clear_inputs, type="secondary")

    # Handle check click
    if check_clicked and not st.session_state["is_checking"]:
        st.session_state["is_checking"] = True
        st.session_state["last_error"] = None
        st.session_state["last_output"] = None
        st.rerun()

    # Run the check if flagged
    if st.session_state["is_checking"]:
        try:
            output = run_check(uploaded_file, pasted_resume, jd_text)
            st.session_state["last_output"] = output
        except (AppInputError, ResumeReadError, LLMError) as exc:
            st.session_state["last_error"] = str(exc)
        except Exception:
            st.session_state["last_error"] = ERR_API_FAILURE
        finally:
            st.session_state["is_checking"] = False
            st.rerun()

    # Render state: error, results, loading, or empty
    results_container = st.container()
    with results_container:
        if st.session_state["last_error"]:
            st.html(_render_error(st.session_state["last_error"]))
        elif st.session_state["last_output"]:
            res = st.session_state["last_output"]["match"]
            ats = st.session_state["last_output"]["ats"]
            st.html(_render_results(res, ats))
        elif st.session_state["is_checking"]:
            st.html(_render_loading())
        else:
            st.html(_render_empty())

    # Footer
    st.html('''
    <div class="footer-caption">
      This is an estimate, not any employer&rsquo;s real ATS score. Add only skills you truly have.
    </div>
    ''')


if __name__ == "__main__":
    main()
