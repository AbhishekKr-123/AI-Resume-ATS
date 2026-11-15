"""Professional Streamlit interface for the existing AI Resume ATS API."""

from __future__ import annotations

import re
import sys
import logging
import json
import html
import base64
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode, urlsplit

import streamlit as st

# `streamlit run frontend/app.py` executes this file as a script and can place
# frontend/ (rather than the project root) first on sys.path. Ensure the one
# canonical `frontend` package is importable in both script and module modes.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
STYLESHEET_PATH = Path(__file__).resolve().parent / "styles" / "main.css"
LOGO_PATH = Path(__file__).resolve().parent / "static" / "assets" / "ai_resume_ats_logo.svg"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.api_client import ApiClient, ApiError
from frontend.auth import AuthError, SupabaseAuth, clear_session
from frontend.components.feedback_display import render_feedback
from frontend.components.score_display import score_band
from frontend.config import FrontendSettings, load_frontend_settings
from backend.app.scoring.common import filter_keyword_terms

logger = logging.getLogger(__name__)

PAGES = ("Dashboard", "Analyze Resume", "Analysis History", "Profile")
NAVIGATION_ICONS = {
    "Dashboard": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m3 11 9-8 9 8"/><path d="M5 10v10h14V10M9 20v-6h6v6"/></svg>',
    "Analyze Resume": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/><circle cx="11.5" cy="15" r="2.75"/><path d="m16.5 20-3-3"/></svg>',
    "Analysis History": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/></svg>',
    "Profile": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>',
}
LANDING_ICONS = {
    "scoring": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#2563EB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/></svg>',
    "semantic": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#2563EB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4M8 11h6M11 8v6"/></svg>',
    "matching": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#2563EB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
    "history": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#2563EB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/></svg>',
}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SCORE_COMPONENTS = (
    ("semantic_similarity", "Semantic Similarity"),
    ("technical_skills", "Technical Skills"),
    ("keywords", "Keywords"),
    ("experience_relevance", "Experience Relevance"),
    ("formatting_completeness", "Formatting"),
)


def check_backend(client: ApiClient) -> dict[str, Any]:
    """Probe the backend once: liveness via /health/live, model readiness via /health/ready."""
    status: dict[str, Any] = {"live": False, "ready": False, "model": None}
    try:
        client.health_live()
        status["live"] = True
    except ApiError:
        return status
    try:
        ready = client.health_ready()
        status["ready"] = ready.get("status") == "ready"
        status["model"] = ready.get("model")
    except ApiError:
        status["ready"] = False
    return status


@st.cache_data(ttl=60, show_spinner=False)
def backend_status(api_base_url: str, cache_bust: int = 0) -> dict[str, Any]:
    """Cached so Streamlit reruns never re-request health more than once per minute."""
    return check_backend(ApiClient(api_base_url))


def _client(settings: FrontendSettings) -> ApiClient:
    return ApiClient(
        settings.api_base_url,
        session_id=_browser_session_id(settings),
        session_cookie_name=settings.auth_cookie_name,
    )


def _token() -> str | None:
    return st.session_state.get("access_token")


def _browser_session_id(settings: FrontendSettings) -> str | None:
    return st.context.cookies.get(settings.auth_cookie_name)


def _is_authenticated() -> bool:
    return bool(_token() or st.session_state.get("browser_authenticated"))


def _display_name(identity: Any) -> str | None:
    """Resolve presentation-only identity fields without deriving a name from email."""
    if not isinstance(identity, dict):
        return None
    nested = [identity.get("profile"), identity.get("user_metadata"), identity.get("auth_profile"), identity.get("auth_user_metadata")]
    for source in [*nested, identity]:
        if not isinstance(source, dict):
            continue
        for field in ("full_name", "name", "display_name", "auth_display_name"):
            value = source.get(field)
            if isinstance(value, str):
                normalized = " ".join(value.split())
                if normalized and "@" not in normalized:
                    return normalized
    return None


def _token_display_name(access_token: str | None) -> str | None:
    """Read Supabase user metadata for display only; never use it for authorization."""
    if not access_token:
        return None
    try:
        payload = access_token.split(".")[1]
        decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        claims = json.loads(decoded.decode("utf-8"))
    except (IndexError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return _display_name(claims)


def _email_display_name(email: Any) -> str | None:
    if not isinstance(email, str) or "@" not in email:
        return None
    local_part = email.split("@", 1)[0]
    words = re.sub(r"[._-]+", " ", local_part).split()
    return " ".join(word.capitalize() for word in words) or None


def _session_display_name() -> str | None:
    saved_profile = st.session_state.get("saved_profile")
    if isinstance(saved_profile, dict):
        saved_name = _display_name(saved_profile)
        if saved_name:
            return saved_name
    identity = {
        key: st.session_state.get(key)
        for key in ("profile", "user_metadata", "auth_profile", "auth_user_metadata", "full_name", "name", "display_name", "auth_display_name")
    }
    return _display_name(identity) or _token_display_name(_token()) or _email_display_name(st.session_state.get("auth_email"))


def _ensure_profile_loaded(client: ApiClient) -> None:
    """Load the authenticated user's RLS-scoped profile once per frontend session."""
    if not _is_authenticated() or st.session_state.get("profile_loaded"):
        return
    try:
        payload = client.profile(_token())
    except ApiError as exc:
        st.session_state.profile_load_error = _friendly_api_error(exc)
        st.session_state.profile_loaded = True
        return
    if not isinstance(payload, dict):
        payload = {}
    email = payload.get("email")
    if isinstance(email, str) and email.strip():
        st.session_state.auth_email = email.strip()
    profile = payload.get("profile")
    if isinstance(profile, dict):
        st.session_state.saved_profile = profile
        st.session_state.profile = profile
    else:
        st.session_state.pop("saved_profile", None)
        st.session_state.pop("profile", None)
    st.session_state.pop("profile_load_error", None)
    st.session_state.profile_loaded = True


def _asset_data_uri(path: Path, mime_type: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _navigation_icon_uri(page: str, active: bool) -> str:
    color = "#2563EB" if active else "#64748B"
    svg = NAVIGATION_ICONS[page].replace("currentColor", color)
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _landing_icon_uri(name: str) -> str:
    encoded = base64.b64encode(LANDING_ICONS[name].encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _sidebar_navigation_html(current: str) -> str:
    items = []
    for page in PAGES:
        active = " active" if page == current else ""
        href = f"?{urlencode({'page': page})}"
        current_attribute = ' aria-current="page"' if page == current else ""
        icon_uri = _navigation_icon_uri(page, page == current)
        items.append(
            f'<a class="sidebar-nav-item{active}" href="{html.escape(href, quote=True)}" target="_self"{current_attribute}>'
            f'<img class="sidebar-nav-icon" src="{icon_uri}" width="21" height="21" alt=""/>'
            f'<span>{html.escape(page)}</span></a>'
        )
    return '<nav class="sidebar-nav" aria-label="Workspace navigation">' + "".join(items) + "</nav>"


def _restore_browser_session(settings: FrontendSettings) -> None:
    """Restore an opaque-cookie session before deciding whether to show sign-in."""
    if _token() or not _browser_session_id(settings):
        return
    try:
        status = _client(settings).session()
    except ApiError:
        clear_session(st.session_state)
        return
    st.session_state.browser_authenticated = True
    st.session_state.auth_email = status.get("email", "Authenticated user")
    st.session_state.auth_csrf_token = status.get("csrf_token")
    if status.get("display_name"):
        st.session_state.auth_display_name = status["display_name"]
    for key in ("profile", "user_metadata", "full_name", "name"):
        if status.get(key) is not None:
            st.session_state[f"auth_{key}" if key in {"profile", "user_metadata"} else key] = status[key]


def _json_for_script(value: str) -> str:
    """JSON-encode dynamic JavaScript values and neutralize HTML delimiters."""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _browser_logout_html(settings: FrontendSettings, csrf: str) -> str:
    logout_url = _json_for_script(settings.auth_public_url + "/auth/logout")
    csrf_value = _json_for_script(csrf)
    redirect_url = _json_for_script(settings.oauth_redirect_url)
    return f"""
    <div style="font-family:sans-serif;color:#516074">Signing out…</div>
    <script>
    fetch({logout_url}, {{
      method: 'POST', credentials: 'include',
      headers: {{'X-CSRF-Token': {csrf_value}}}
    }}).then(function(response) {{
      if (!response.ok) throw new Error('logout failed');
      return true;
    }}).catch(function() {{
      document.body.textContent = 'Sign-out could not be completed. Reload and try again.';
      return false;
    }}).then(function(success) {{
      if (success) window.location.replace({redirect_url});
    }});
    </script>
    """


def _render_browser_logout(settings: FrontendSettings, key: str, width: str = "content") -> None:
    if not st.button("Sign out", key=key, type="primary", width=width):
        return
    csrf = st.session_state.get("auth_csrf_token")
    if not csrf:
        clear_session(st.session_state)
        st.rerun()
    st.html(_browser_logout_html(settings, csrf), unsafe_allow_javascript=True)


def _auth(settings: FrontendSettings) -> SupabaseAuth | None:
    if not settings.supabase_url or not settings.supabase_publishable_key:
        return None
    return SupabaseAuth(settings.supabase_url, settings.supabase_publishable_key)


def _consume_google_callback(auth: SupabaseAuth | None) -> None:
    """Exchange an OAuth code once, then remove it from the browser URL."""
    code = st.query_params.get("code")
    flow_id = st.query_params.get("oauth_flow")
    provider_error = st.query_params.get("error")
    if code or provider_error:
        logger.info("Google OAuth callback received query parameter names: %s", sorted(st.query_params.keys()))
    if provider_error:
        st.query_params.clear()
        st.session_state.oauth_error = "Google sign-in was cancelled or could not be completed. Please try again."
        return
    if not code:
        return
    if not flow_id:
        st.query_params.clear()
        st.session_state.oauth_error = "Google sign-in session information is missing. Start Google sign-in again."
        return
    if auth is None:
        st.query_params.clear()
        st.session_state.oauth_error = "Google sign-in is unavailable because authentication is not configured."
        return
    try:
        logger.info("Google OAuth callback received an authorization code; beginning Supabase exchange.")
        with st.spinner("Completing Google sign-in..."):
            token, email = auth.complete_google_callback(str(code), str(flow_id))
        st.session_state.access_token = token
        st.session_state.auth_email = email
        if auth.display_name:
            st.session_state.auth_display_name = auth.display_name
        st.session_state.pop("guest_mode", None)
        st.session_state.oauth_success = "Signed in with Google."
    except AuthError as exc:
        st.session_state.oauth_error = str(exc)
    finally:
        # Never retain one-time authorization codes in browser-visible URLs.
        st.query_params.clear()


def _set_page(page: str) -> None:
    selected = page if page in PAGES else "Dashboard"
    st.session_state.current_page = selected
    if st.query_params.get("page") != selected:
        st.query_params["page"] = selected
    st.rerun()


def _page_from_query() -> str:
    page = st.query_params.get("page")
    return page if page in PAGES else "Dashboard"


def _dashboard_metrics(rows: list[dict[str, Any]]) -> dict[str, float | int | None]:
    scores = [float(row["overall_score"]) for row in rows if isinstance(row.get("overall_score"), (int, float))]
    return {
        "count": len(rows),
        "average": sum(scores) / len(scores) if scores else None,
        "latest": float(rows[0]["overall_score"]) if rows and isinstance(rows[0].get("overall_score"), (int, float)) else None,
        "best": max(scores) if scores else None,
    }


def _dashboard_history(client: ApiClient, token: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        batch = client.history(token, limit=100, offset=offset).get("analyses", [])
        if not isinstance(batch, list):
            break
        rows.extend(item for item in batch if isinstance(item, dict))
        if len(batch) < 100:
            break
        offset += 100
    return rows


def _analysis_date(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return "Date unavailable"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    return parsed.strftime("%b %d, %Y")


def _score_chart_data(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for row in rows:
        score = row.get("overall_score")
        created_at = row.get("created_at")
        if not isinstance(score, (int, float)) or not isinstance(created_at, str):
            continue
        try:
            parsed = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        points.append({"created_at": parsed, "overall_score": float(score), "filename": row.get("filename") or "Untitled resume"})
    return sorted(points, key=lambda point: point["created_at"])


def _latest_breakdown(rows: list[dict[str, Any]]) -> list[tuple[str, float]]:
    if not rows or not isinstance(rows[0].get("component_scores"), dict):
        return []
    components = rows[0]["component_scores"]
    breakdown: list[tuple[str, float]] = []
    for key, label in SCORE_COMPONENTS:
        item = components.get(key)
        score = item.get("score") if isinstance(item, dict) else None
        if isinstance(score, (int, float)):
            breakdown.append((label, max(0.0, min(100.0, float(score)))))
    return breakdown


def _friendly_api_error(error: ApiError) -> str:
    if error.status_code == 401:
        clear_session(st.session_state)
        return "Your session has expired. Please sign in again."
    if error.code == "profile_storage_unavailable":
        return "Profile storage is currently unavailable. Please try again."
    if error.code in {"groq_not_configured", "groq_authentication_failed", "groq_rate_limited", "groq_timeout", "groq_unavailable", "invalid_feedback", "unsupported_feedback"}:
        return "AI feedback is temporarily unavailable. Your ATS analysis remains available."
    if error.status_code in {502, 503, 504}:
        return "The analysis service is temporarily unavailable. Please try again."
    if error.code in {"invalid_document", "unsupported_document", "invalid_content_type"}:
        return "Please upload a valid PDF or DOCX file."
    return str(error)


def _history_analysis(record: dict[str, Any]) -> dict[str, Any]:
    components = record.get("component_scores", {})
    if not isinstance(components, dict):
        components = {}

    semantic = components.get("semantic_similarity", {})
    semantic_evidence = semantic.get("evidence", {}) if isinstance(semantic, dict) else {}
    matches = semantic_evidence.get("matches", []) if isinstance(semantic_evidence, dict) else []
    relevant_evidence = matches if isinstance(matches, list) else []

    improvement_areas: list[dict[str, Any]] = []
    for name, item in components.items():
        if not isinstance(item, dict):
            continue
        score = item.get("score")
        if not isinstance(score, (int, float)) or score >= 70:
            continue
        missing = item.get("missing_requirements", [])
        normalized_missing = missing if isinstance(missing, list) else []
        if name == "keywords":
            normalized_missing = filter_keyword_terms(normalized_missing)
        improvement_areas.append({
            "component": name,
            "missing_requirements": normalized_missing,
        })

    return {
        "overall_ats_score": record.get("overall_score"), "maximum_score": 100.0,
        "methodology_version": "deterministic-ats-v1",
        "disclaimer": "This deterministic ATS indicator is not a hiring probability or a guarantee of selection.",
        "components": components, "matched_skills": record.get("matched_skills", []),
        "missing_skills": record.get("missing_skills", []),
        "matched_keywords": filter_keyword_terms(_list_value(record.get("matched_keywords", []))),
        "missing_keywords": filter_keyword_terms(_list_value(record.get("missing_keywords", []))),
        "relevant_resume_evidence": relevant_evidence,
        "areas_needing_improvement": improvement_areas,
    }


def _validate_upload(uploaded_file: Any, job_description: str, max_bytes: int) -> str | None:
    if uploaded_file is None: return "Please upload a valid PDF or DOCX file."
    if not uploaded_file.name.lower().endswith((".pdf", ".docx")): return "Please upload a valid PDF or DOCX file."
    if uploaded_file.size > max_bytes: return f"The selected file exceeds the {max_bytes // (1024 * 1024)} MiB upload limit."
    if not job_description.strip(): return "Enter a job description before continuing."
    return None


def _upload_limit_mib(max_bytes: int) -> int:
    """Use the largest whole-MiB uploader limit that never exceeds the backend limit."""
    return max(1, max_bytes // (1024 * 1024))


def _oauth_link_html(url: str) -> str:
    return f'<a class="oauth-button" href="{html.escape(url, quote=True)}" target="_self">Continue with Google</a>'


def _list_value(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _render_requirement_chips(values: Any, tone: str = "matched", extra_class: str = "") -> None:
    items = _list_value(values)
    classes = " ".join(value for value in ("requirement-list", extra_class) if value)
    chips = "".join(
        f'<span class="requirement-chip {tone}">{html.escape(str(item))}</span>'
        for item in items
    )
    st.markdown(f'<div class="{classes}">{chips}</div>', unsafe_allow_html=True)


def _render_requirement_group(title: str, values: Any, empty_message: str, tone: str = "matched") -> None:
    items = _list_value(values)
    st.markdown(f'<div class="requirement-group-title">{html.escape(title)}</div>', unsafe_allow_html=True)
    if not items:
        st.caption(empty_message)
        return
    _render_requirement_chips(items, tone)


def _render_scoring_explanations(explanations: list[tuple[str, str]]) -> None:
    if not explanations:
        return
    with st.expander("How scoring works", expanded=False):
        st.markdown("<span class='scoring-methodology-marker'></span>", unsafe_allow_html=True)
        for label, explanation in explanations:
            st.markdown(f"**{html.escape(label)}**")
            st.caption(explanation)


def _render_analysis_feedback(feedback: Any) -> None:
    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>AI feedback</h3><p>Optional guidance generated from the completed ATS analysis.</p></div>", unsafe_allow_html=True)
        if feedback is None or feedback == "" or feedback == {} or feedback == []:
            st.markdown("<div class='analysis-empty compact'><b>AI feedback not generated</b><span>Use Generate AI feedback to request optional recommendations.</span></div>", unsafe_allow_html=True)
            return
        render_feedback(feedback, show_heading=False)


def _render_analyze_result(result: dict[str, Any]) -> None:
    analysis = result.get("analysis")
    if not isinstance(analysis, dict):
        st.warning("The analysis completed, but no result details were returned.")
        return

    raw_score = analysis.get("overall_ats_score", 0)
    score = float(raw_score) if isinstance(raw_score, (int, float)) else 0.0
    bounded_score = max(0.0, min(100.0, score))
    st.markdown("<div class='analysis-results-heading'><span>ANALYSIS COMPLETE</span><h2>Your resume results</h2><p>Review the score, matched requirements, and evidence returned by the ATS analysis.</p></div>", unsafe_allow_html=True)

    with st.container(border=True):
        score_column, summary_column = st.columns((0.34, 0.66), vertical_alignment="center")
        with score_column:
            st.markdown(
                f'<div class="ats-score" style="--score:{bounded_score:.1f}"><div><b>{score:.1f}</b><span>/ 100</span></div></div>',
                unsafe_allow_html=True,
            )
        with summary_column:
            band = score_band(score)
            band_class = "strong" if band == "Strong" else "needs-work" if band == "Needs work" else ""
            st.markdown(f'<span class="score-badge {band_class}">{html.escape(band)}</span>', unsafe_allow_html=True)
            st.markdown("### Overall ATS score")
            st.write("This score summarizes alignment across the five configured ATS components.")
            st.caption(analysis.get("disclaimer", "This score is an indicator, not a hiring probability."))

    components = analysis.get("components") if isinstance(analysis.get("components"), dict) else {}
    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>Component score breakdown</h3><p>The existing 35 / 25 / 15 / 15 / 10 weighted scoring components.</p></div>", unsafe_allow_html=True)
        rendered_components = 0
        scoring_explanations: list[tuple[str, str]] = []
        for key, label in SCORE_COMPONENTS:
            item = components.get(key)
            if not isinstance(item, dict):
                continue
            component_score = item.get("score", 0)
            numeric_score = float(component_score) if isinstance(component_score, (int, float)) else 0.0
            weight = item.get("weight", 0)
            st.markdown(
                f'<div class="analysis-score-row"><div><span>{html.escape(label)}</span><small>Weight {html.escape(str(weight))}%</small><b>{numeric_score:.1f}</b></div><div class="score-track"><i style="width:{max(0, min(100, numeric_score)):.1f}%"></i></div></div>',
                unsafe_allow_html=True,
            )
            if explanation := item.get("explanation"):
                scoring_explanations.append((label, str(explanation)))
            rendered_components += 1
        if not rendered_components:
            st.info("Component score details were not included in this result.")
        _render_scoring_explanations(scoring_explanations)

    requirements_left, requirements_right = st.columns(2)
    with requirements_left:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Matched requirements</h3><p>Skills and keywords found in the resume.</p></div>", unsafe_allow_html=True)
            _render_requirement_group("Matched skills", analysis.get("matched_skills"), "No matched skills were identified.")
            _render_requirement_group("Matched keywords", filter_keyword_terms(_list_value(analysis.get("matched_keywords"))), "No matched keywords were identified.")
    with requirements_right:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Missing requirements</h3><p>Existing gaps identified against the job description.</p></div>", unsafe_allow_html=True)
            _render_requirement_group("Missing skills", analysis.get("missing_skills"), "No missing skills were identified.", "missing")
            _render_requirement_group("Missing keywords", filter_keyword_terms(_list_value(analysis.get("missing_keywords"))), "No missing keywords were identified.", "missing")

    evidence_column, improvement_column = st.columns(2)
    with evidence_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Resume strengths</h3><p>Relevant resume evidence returned by semantic analysis.</p></div>", unsafe_allow_html=True)
            evidence = _list_value(analysis.get("relevant_resume_evidence"))
            if not evidence:
                st.caption("No relevant resume evidence was included in this result.")
            for item in evidence:
                if isinstance(item, dict):
                    section = str(item.get("resume_section", "Resume section")).replace("_", " ").title()
                    similarity = item.get("similarity")
                    suffix = f" · {float(similarity) * 100:.1f}% similarity" if isinstance(similarity, (int, float)) else ""
                    st.markdown(f"- **{section}**{suffix}")
                else:
                    st.write(f"- {item}")
    with improvement_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Areas for improvement</h3><p>Existing component gaps and missing requirements.</p></div>", unsafe_allow_html=True)
            areas = _list_value(analysis.get("areas_needing_improvement"))
            if not areas:
                st.caption("No improvement areas were included in this result.")
            for area in areas:
                if not isinstance(area, dict):
                    st.write(f"- {area}")
                    continue
                component = str(area.get("component", "Component")).replace("_", " ").title()
                missing = _list_value(area.get("missing_requirements"))
                if str(area.get("component", "")).casefold() == "keywords":
                    missing = filter_keyword_terms(missing)
                st.markdown(f"**{component}**")
                if missing:
                    _render_requirement_chips(missing, "missing", "improvement-requirements")
                else:
                    st.caption("Review this component for additional alignment opportunities.")

    _render_analysis_feedback(result.get("feedback"))


def _valid_email(email: str) -> bool:
    return bool(EMAIL_PATTERN.fullmatch(email.strip()))


def _run_auth(action: Callable[[], None]) -> bool:
    try:
        with st.spinner("Contacting the authentication service..."):
            action()
        return True
    except AuthError as exc:
        st.error(str(exc))
        return False


def _show_reset_form() -> None:
    st.session_state.reset_form_visible = True


def _render_password_reset(auth: SupabaseAuth) -> None:
    st.button(
        "Forgot password?",
        key="forgot_password_button",
        type="tertiary",
        width="content",
        on_click=_show_reset_form,
    )
    if st.session_state.get("reset_form_visible", False):
        reset_email = st.text_input("Email for password reset", key="reset_email")
        if st.button("Send reset email", key="reset_password"):
            if not _valid_email(reset_email):
                st.error("Enter a valid email address.")
            elif _run_auth(lambda: auth.reset_password(reset_email.strip())):
                st.success("If an account exists for this email, a password reset message has been sent.")


def render_sign_in(settings: FrontendSettings) -> None:
    google_url = f"{settings.auth_public_url}/auth/google/start?{urlencode({'return_to': settings.oauth_redirect_url})}"
    google_href = html.escape(google_url, quote=True)
    logo_uri = _asset_data_uri(LOGO_PATH, "image/svg+xml")
    feature_icons = {name: _landing_icon_uri(name) for name in LANDING_ICONS}

    st.markdown(
        f"""
        <div class="landing-page" id="top">
          <header class="landing-header">
            <a class="landing-brand" href="#top">
              <img src="{logo_uri}" alt="AI Resume ATS logo" width="42" height="42"/>
              <span><b>AI Resume ATS</b><small>Resume Intelligence</small></span>
            </a>
            <nav aria-label="Public navigation">
              <a href="#features">Features</a>
              <a href="#how-it-works">How It Works</a>
              <a href="#resume-tips">Resume Tips</a>
            </nav>
            <a class="landing-google header-action" href="{google_href}" target="_self">Continue with Google</a>
          </header>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if settings.auth_configuration_error:
        st.error(settings.auth_configuration_error)
    if error := st.session_state.pop("oauth_error", None):
        st.error(error)

    st.markdown(
        f"""
        <main class="landing-page">
          <section class="landing-hero" aria-labelledby="landing-title">
            <div class="hero-copy">
              <span class="landing-eyebrow">RESUME INTELLIGENCE FOR EVERY APPLICATION</span>
              <h1 id="landing-title">Make Your Resume More ATS-Friendly</h1>
              <p>Analyze your resume against a job description, understand your ATS alignment, identify missing skills and keywords, and turn the results into focused improvements.</p>
              <a class="landing-google hero-action" href="{google_href}" target="_self">Continue with Google</a>
              <small>First time here? Google sign-in automatically creates your account when project signups are enabled.</small>
            </div>
            <div class="hero-score-card" aria-label="ATS scoring model summary">
              <div class="hero-card-heading"><span>ATS ALIGNMENT MODEL</span><b>Five-part scoring</b><small>PDF &amp; DOCX supported</small></div>
              <div class="hero-weight"><span>Semantic Similarity</span><b>35%</b><i style="--weight:35%"></i></div>
              <div class="hero-weight"><span>Technical Skills</span><b>25%</b><i style="--weight:25%"></i></div>
              <div class="hero-weight"><span>Keywords</span><b>15%</b><i style="--weight:15%"></i></div>
              <div class="hero-weight"><span>Experience Relevance</span><b>15%</b><i style="--weight:15%"></i></div>
              <div class="hero-weight"><span>Formatting Completeness</span><b>10%</b><i style="--weight:10%"></i></div>
            </div>
          </section>

          <section class="landing-section" id="features">
            <div class="landing-section-heading"><span>KEY FEATURES</span><h2>Practical insight for stronger applications</h2><p>Review alignment from multiple angles without changing the deterministic scoring methodology.</p></div>
            <div class="feature-grid">
              <article class="landing-card"><img src="{feature_icons['scoring']}" alt="" width="24" height="24"/><h3>Comprehensive ATS Scoring</h3><p>See an overall score plus the existing five weighted component scores.</p></article>
              <article class="landing-card"><img src="{feature_icons['semantic']}" alt="" width="24" height="24"/><h3>Semantic Resume Analysis</h3><p>Compare resume sections with the meaning and context of a target role.</p></article>
              <article class="landing-card"><img src="{feature_icons['matching']}" alt="" width="24" height="24"/><h3>Technical Skills and Keyword Matching</h3><p>Separate matched requirements from missing skills and keywords.</p></article>
              <article class="landing-card"><img src="{feature_icons['history']}" alt="" width="24" height="24"/><h3>Analysis History and Personalized Profile</h3><p>Return to saved analyses and keep your private developer profile current.</p></article>
            </div>
          </section>

          <section class="landing-section landing-muted" id="how-it-works">
            <div class="landing-section-heading"><span>HOW IT WORKS</span><h2>From resume to actionable review</h2></div>
            <ol class="workflow-grid">
              <li><b>1</b><div><h3>Sign in with Google</h3><p>Use one secure Google authentication flow.</p></div></li>
              <li><b>2</b><div><h3>Upload your resume</h3><p>Select a PDF or DOCX document.</p></div></li>
              <li><b>3</b><div><h3>Add the job description</h3><p>Provide the role requirements you want to compare.</p></div></li>
              <li><b>4</b><div><h3>Review your scores</h3><p>Inspect the overall ATS score and component breakdown.</p></div></li>
              <li><b>5</b><div><h3>Focus your improvements</h3><p>Review missing requirements, evidence, and improvement areas.</p></div></li>
            </ol>
          </section>

          <section class="landing-section scoring-info" id="scoring">
            <div class="landing-section-heading"><span>ATS SCORING</span><h2>A transparent five-component indicator</h2><p>The overall score combines the configured components and weights below.</p></div>
            <div class="scoring-grid">
              <article><b>35%</b><span>Semantic Similarity</span></article>
              <article><b>25%</b><span>Technical Skills</span></article>
              <article><b>15%</b><span>Keywords</span></article>
              <article><b>15%</b><span>Experience Relevance</span></article>
              <article><b>10%</b><span>Formatting Completeness</span></article>
            </div>
            <p class="score-disclaimer">The deterministic ATS score is an alignment indicator—not a hiring probability or a guarantee of selection.</p>
          </section>

          <section class="landing-section landing-muted" id="resume-tips">
            <div class="landing-section-heading"><span>RESUME RESOURCES</span><h2>ATS-friendly resume fundamentals</h2></div>
            <div class="tips-grid">
              <article class="tips-card dos"><h3>Do</h3><ul><li>Use standard section headings.</li><li>Include relevant job-description keywords.</li><li>Use clean, readable formatting.</li><li>List skills clearly.</li><li>Quantify achievements.</li><li>Use standard fonts.</li></ul></article>
              <article class="tips-card donts"><h3>Don't</h3><ul><li>Avoid complex tables and text boxes.</li><li>Avoid unusual fonts.</li><li>Avoid unnecessary graphics.</li><li>Don't keyword-stuff.</li><li>Avoid placing important information in headers or footers.</li></ul></article>
            </div>
          </section>

          <section class="landing-section privacy-section" id="privacy">
            <div class="landing-section-heading"><span>PRIVACY &amp; DATA HANDLING</span><h2>Clear boundaries around your data</h2></div>
            <div class="privacy-grid">
              <article><h3>Resume processing</h3><p>Your PDF or DOCX is sent to the application backend, validated, and processed in memory. Original documents, extracted text, and job-description text are not stored in analysis history.</p></article>
              <article><h3>Saved workspace data</h3><p>Supabase provides authentication and stores authenticated users' profile details, analysis scores, matched and missing requirements, filenames, and optional feedback under row-level security.</p></article>
              <article><h3>Optional AI feedback</h3><p>If you request AI feedback, derived analysis data—including scores, matched or missing requirements, and section-level findings—is sent to Groq. The original resume document is not sent to Groq.</p></article>
            </div>
          </section>
        </main>

        <footer class="landing-footer landing-page">
          <div class="landing-brand"><img src="{logo_uri}" alt="" width="38" height="38"/><span><b>AI Resume ATS</b><small>Resume intelligence for focused applications.</small></span></div>
          <p>Deterministic ATS alignment, requirement matching, and evidence-grounded guidance.</p>
        </footer>
        """,
        unsafe_allow_html=True,
    )


def render_dashboard(client: ApiClient) -> None:
    display_name = _session_display_name() if _is_authenticated() else None
    greeting = f"Welcome back, {html.escape(display_name)}" if display_name else "Welcome back" if _is_authenticated() else "Welcome to your workspace"
    header_copy, header_action = st.columns((4, 1), vertical_alignment="center")
    with header_copy:
        st.markdown(
            f"<div class='dashboard-header'><span>RESUME INTELLIGENCE</span><h1>{greeting}</h1>"
            "<p>Track your resume performance and improve every application.</p></div>",
            unsafe_allow_html=True,
        )
    with header_action:
        if st.button("＋ Analyze New Resume", type="primary", width="stretch", key="dashboard_analyze_header"):
            _set_page("Analyze Resume")
    if not _is_authenticated():
        with st.container(border=True):
            st.markdown("### Your dashboard is ready")
            st.caption("Guest mode supports stateless analysis. Sign in to save your work and access score history.")
            if st.button("Analyze a Resume", type="primary", key="guest_dashboard_analyze"): _set_page("Analyze Resume")
        return
    try: rows = _dashboard_history(client, _token())
    except ApiError as exc: st.error(_friendly_api_error(exc)); return
    metrics = _dashboard_metrics(rows)
    cards = st.columns(4)
    cards[0].metric("Resumes analyzed", str(metrics["count"]), help="Saved analyses in your history")
    cards[1].metric("Average ATS score", f"{metrics['average']:.1f}" if metrics["average"] is not None else "—")
    cards[2].metric("Latest ATS score", f"{metrics['latest']:.1f}" if metrics["latest"] is not None else "—")
    cards[3].metric("Best score", f"{metrics['best']:.1f}" if metrics["best"] is not None else "—")

    performance, breakdown_card = st.columns((1.65, 1), gap="large")
    with performance:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><div><h3>Score performance</h3><p>Your ATS score trend over time</p></div></div>", unsafe_allow_html=True)
            chart_data = _score_chart_data(rows)
            if chart_data:
                st.vega_lite_chart(
                    chart_data,
                    {"height": 265, "mark": {"type": "line", "color": "#2563eb", "strokeWidth": 3, "point": {"filled": True, "fill": "#ffffff", "stroke": "#2563eb", "strokeWidth": 2, "size": 80}}, "encoding": {"x": {"field": "created_at", "type": "temporal", "title": None, "axis": {"format": "%b %d", "labelAngle": 0, "labelColor": "#64748b", "domain": False, "ticks": False}}, "y": {"field": "overall_score", "type": "quantitative", "title": None, "scale": {"domain": [0, 100]}, "axis": {"gridColor": "#e2e8f0", "labelColor": "#64748b", "domain": False, "ticks": False}}, "tooltip": [{"field": "filename", "title": "Resume"}, {"field": "overall_score", "title": "ATS score", "format": ".1f"}, {"field": "created_at", "type": "temporal", "title": "Date", "format": "%b %d, %Y"}]}, "config": {"view": {"stroke": None}, "background": "transparent"}},
                    width="stretch",
                )
                if len(chart_data) == 1:
                    st.caption("Add another analysis to see a connected performance trend.")
            else:
                st.markdown("<div class='dashboard-empty'><b>No score history yet</b><span>Analyze a resume to start tracking performance.</span></div>", unsafe_allow_html=True)

    with breakdown_card:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><div><h3>Score breakdown</h3><p>Your latest analysis</p></div></div>", unsafe_allow_html=True)
            breakdown = _latest_breakdown(rows)
            if breakdown:
                for label, score in breakdown:
                    st.markdown(f"<div class='score-row'><div><span>{label}</span><b>{score:.0f}</b></div><div class='score-track'><i style='width:{score:.2f}%'></i></div></div>", unsafe_allow_html=True)
            else:
                st.markdown("<div class='dashboard-empty compact'><b>No breakdown available</b><span>Your latest component scores will appear here.</span></div>", unsafe_allow_html=True)

    recent_card, actions_card = st.columns((1.65, 1), gap="large")
    with recent_card:
        with st.container(border=True):
            recent_heading, recent_link = st.columns((4, 1), vertical_alignment="center")
            recent_heading.markdown("<div class='card-heading'><div><h3>Recent analyses</h3><p>Your latest resume evaluations</p></div></div>", unsafe_allow_html=True)
            if recent_link.button("View all →", key="dashboard_view_all", width="stretch"): _set_page("Analysis History")
            if not rows:
                st.markdown("<div class='dashboard-empty compact'><b>No analyses yet</b><span>Your saved resume analyses will appear here.</span></div>", unsafe_allow_html=True)
            for index, row in enumerate(rows[:5]):
                name, score_col, status_col, date_col, action_col = st.columns((3.2, 1, 1.35, 1.6, .7), vertical_alignment="center")
                name.write(row.get("filename") or "Untitled resume")
                score = float(row.get("overall_score", 0))
                score_col.markdown(f"**{score:.1f}**")
                band = score_band(score)
                status_col.markdown(f"<span class='score-badge {band.lower().replace(' ', '-')}'>{band}</span>", unsafe_allow_html=True)
                date_col.caption(_analysis_date(row.get("created_at")))
                if action_col.button("View", key=f"dashboard-view-{row.get('id', index)}", disabled=not bool(row.get("id"))):
                    try:
                        st.session_state.selected_analysis = client.get_analysis(row["id"], _token())
                        _set_page("Analysis History")
                    except ApiError as exc:
                        st.error(_friendly_api_error(exc))
                if index < min(len(rows), 5) - 1: st.markdown("<div class='row-divider'></div>", unsafe_allow_html=True)

    with actions_card:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><div><h3>Quick actions</h3><p>Continue your workflow</p></div></div>", unsafe_allow_html=True)
            if st.button("＋  Analyze a Resume", type="primary", width="stretch", key="dashboard_quick_analyze"): _set_page("Analyze Resume")
            if st.button("↗  View History", width="stretch", key="dashboard_quick_history"): _set_page("Analysis History")
            if st.button("○  Update Profile", width="stretch", key="dashboard_quick_profile"): _set_page("Profile")


def render_analyze(settings: FrontendSettings, client: ApiClient) -> None:
    st.markdown("<div class='dashboard-header'><span>RESUME ANALYSIS</span><h1>Analyze Resume</h1><p>Understand how your resume aligns with a job description and identify areas for improvement.</p></div>", unsafe_allow_html=True)
    nonce = st.session_state.get("upload_nonce", 0)
    upload_limit_mib = _upload_limit_mib(settings.max_upload_bytes)
    input_left, input_right = st.columns(2, gap="large")
    with input_left:
        with st.container(border=True):
            st.markdown("<div class='analysis-input-marker card-heading'><h3>Upload your resume</h3><p>Select the document you want to compare with this role.</p></div>", unsafe_allow_html=True)
            upload = st.file_uploader("Resume document", type=["pdf", "docx"], key=f"resume_upload_{nonce}", help=f"PDF or DOCX, up to {upload_limit_mib} MiB", max_upload_size=upload_limit_mib, label_visibility="collapsed")
            st.caption(f"PDF or DOCX · Maximum {upload_limit_mib} MiB per file")
            if upload is None:
                st.markdown("<div class='upload-empty'><b>No resume selected</b><span>Drag and drop a file above or use Browse files.</span></div>", unsafe_allow_html=True)
            else:
                st.markdown("<span class='upload-selected-marker'></span>", unsafe_allow_html=True)
                file_col, remove_col = st.columns((3, 1), vertical_alignment="center")
                file_col.markdown(f'<div class="selected-file"><b>{html.escape(upload.name)}</b><span>{upload.size / 1024:.1f} KiB · Ready to analyze</span></div>', unsafe_allow_html=True)
                if remove_col.button("Remove", width="stretch"):
                    st.session_state.upload_nonce = nonce + 1
                    st.rerun()
    with input_right:
        with st.container(border=True):
            st.markdown("<div class='analysis-input-marker card-heading'><h3>Job description</h3><p>Paste the responsibilities, skills, and experience expected for the role.</p></div>", unsafe_allow_html=True)
            job_description = st.text_area("Job description", key="job_description", height=255, max_chars=20_000, placeholder="Paste the role requirements, responsibilities, and preferred qualifications.", label_visibility="collapsed")
            st.caption(f"Required · {len(job_description):,} / 20,000 characters")

    action_marker, analyze_col, feedback_col, action_end = st.columns((1, 1.6, 1.6, 1))
    action_marker.markdown("<span class='analysis-action-marker'></span>", unsafe_allow_html=True)
    action_end.markdown("<span class='analysis-action-end-marker'></span>", unsafe_allow_html=True)
    busy = st.session_state.get("analysis_busy", False)
    has_required_inputs = upload is not None and bool(job_description.strip())
    analyze_clicked = analyze_col.button("Analyze Resume", type="primary", width="stretch", disabled=busy or not has_required_inputs)
    feedback_clicked = feedback_col.button("Generate AI feedback", width="stretch", disabled=busy or not has_required_inputs, help="Runs the same ATS analysis plus optional AI feedback.")
    if busy:
        st.info("Analysis is in progress. Please keep this page open.")
    elif not has_required_inputs:
        st.caption("Select a resume and enter a job description to enable analysis.")
    if analyze_clicked or feedback_clicked:
        validation = _validate_upload(upload, job_description, settings.max_upload_bytes)
        if validation: st.error(validation)
        else:
            st.session_state.analysis_busy = True
            try:
                with st.spinner("Analyzing resume alignment..."):
                    result = client.feedback(upload.getvalue(), upload.name, job_description, _token()) if feedback_clicked else client.analyze(upload.getvalue(), upload.name, job_description, _token())
                st.session_state.latest_result = result
                st.success("Analysis complete and saved to your history." if result.get("analysis_id") else "Analysis complete.")
            except ApiError as exc:
                st.error(_friendly_api_error(exc))
            finally: st.session_state.analysis_busy = False
    result = st.session_state.get("latest_result")
    if result:
        _render_analyze_result(result)


def _history_score(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    score = float(value)
    return score if math.isfinite(score) else None


def _history_record_html(record: dict[str, Any]) -> str:
    filename_value = record.get("filename")
    filename = str(filename_value).strip() if isinstance(filename_value, str) and filename_value.strip() else "Untitled resume"
    date = _analysis_date(record.get("created_at"))
    score = _history_score(record.get("overall_score"))
    if score is None:
        score_value, score_caption = "—", "Score unavailable"
        status, status_class = "Unavailable", "unavailable"
    else:
        score_value, score_caption = f"{score:.1f}", "ATS score"
        status = score_band(score)
        status_class = status.lower().replace(" ", "-")
    return (
        '<div class="history-record-summary">'
        f'<div class="history-file"><span>RESUME</span><b>{html.escape(filename)}</b></div>'
        f'<div class="history-date"><span>ANALYZED</span><b>{html.escape(date)}</b></div>'
        f'<div class="history-score"><span>{html.escape(score_caption.upper())}</span><b>{html.escape(score_value)}</b></div>'
        f'<div class="history-status"><span>STATUS</span><i class="score-badge {status_class}">{html.escape(status)}</i></div>'
        '</div>'
    )


def _render_history_details(record: dict[str, Any]) -> None:
    analysis = _history_analysis(record)
    score = _history_score(record.get("overall_score"))
    filename = record.get("filename") if isinstance(record.get("filename"), str) and record.get("filename") else "Untitled resume"
    st.markdown("<div class='history-details-heading'><span>SELECTED ANALYSIS</span><h2>Analysis details</h2><p>Review the persisted scores, requirements, and evidence for this resume.</p></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("<span class='history-details-marker'></span>", unsafe_allow_html=True)
        score_column, context_column = st.columns((1, 3), vertical_alignment="center")
        with score_column:
            if score is None:
                st.markdown("<div class='history-overall-score unavailable'><b>—</b><span>Score unavailable</span></div>", unsafe_allow_html=True)
            else:
                st.markdown(f"<div class='history-overall-score'><b>{score:.1f}</b><span>ATS score / 100</span></div>", unsafe_allow_html=True)
        with context_column:
            st.markdown(f"### {html.escape(str(filename))}")
            st.caption(f"Analyzed {_analysis_date(record.get('created_at'))}")
            st.caption(analysis["disclaimer"])

    components = analysis.get("components") if isinstance(analysis.get("components"), dict) else {}
    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>Component scores</h3><p>Persisted scoring details from this analysis.</p></div>", unsafe_allow_html=True)
        rendered = 0
        scoring_explanations: list[tuple[str, str]] = []
        for key, label in SCORE_COMPONENTS:
            item = components.get(key)
            if not isinstance(item, dict):
                continue
            component_score = _history_score(item.get("score"))
            weight = item.get("weight")
            weight_text = f"Weight {weight}%" if isinstance(weight, (int, float)) else "Weight unavailable"
            score_text = f"{component_score:.1f}" if component_score is not None else "—"
            width = max(0.0, min(100.0, component_score)) if component_score is not None else 0.0
            st.markdown(
                f'<div class="analysis-score-row"><div><span>{html.escape(label)}</span><small>{html.escape(weight_text)}</small><b>{score_text}</b></div><div class="score-track"><i style="width:{width:.1f}%"></i></div></div>',
                unsafe_allow_html=True,
            )
            if explanation := item.get("explanation"):
                scoring_explanations.append((label, str(explanation)))
            rendered += 1
        if not rendered:
            st.caption("Component score details are unavailable for this historical record.")
        _render_scoring_explanations(scoring_explanations)

    matched_column, missing_column = st.columns(2)
    with matched_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Matched requirements</h3><p>Skills and keywords recorded as matches.</p></div>", unsafe_allow_html=True)
            _render_requirement_group("Matched skills", analysis.get("matched_skills"), "No matched skills were recorded.")
            _render_requirement_group("Matched keywords", analysis.get("matched_keywords"), "No matched keywords were recorded.")
    with missing_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Missing requirements</h3><p>Skills and keywords recorded as gaps.</p></div>", unsafe_allow_html=True)
            _render_requirement_group("Missing skills", analysis.get("missing_skills"), "No missing skills were recorded.", "missing")
            _render_requirement_group("Missing keywords", analysis.get("missing_keywords"), "No missing keywords were recorded.", "missing")

    evidence_column, improvement_column = st.columns(2)
    with evidence_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Resume evidence</h3><p>Persisted semantic evidence from the resume.</p></div>", unsafe_allow_html=True)
            evidence = _list_value(analysis.get("relevant_resume_evidence"))
            if not evidence:
                st.caption("No resume evidence was recorded for this analysis.")
            for item in evidence:
                if isinstance(item, dict):
                    section = str(item.get("resume_section", "Resume section")).replace("_", " ").title()
                    similarity = item.get("similarity")
                    suffix = f" · {float(similarity) * 100:.1f}% similarity" if isinstance(similarity, (int, float)) else ""
                    st.markdown(f"- **{section}**{suffix}")
                else:
                    st.write(f"- {item}")
    with improvement_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Improvement areas</h3><p>Persisted component gaps and missing requirements.</p></div>", unsafe_allow_html=True)
            areas = _list_value(analysis.get("areas_needing_improvement"))
            if not areas:
                st.caption("No improvement areas were recorded for this analysis.")
            for area in areas:
                if not isinstance(area, dict):
                    st.write(f"- {area}")
                    continue
                component = str(area.get("component", "Component")).replace("_", " ").title()
                st.markdown(f"**{component}**")
                missing = _list_value(area.get("missing_requirements"))
                if missing:
                    _render_requirement_chips(missing, "missing", "improvement-requirements")
                else:
                    st.caption("No specific missing requirements were recorded.")

    feedback = record.get("feedback")
    if feedback is not None and feedback != "" and feedback != {} and feedback != []:
        with st.container(border=True):
            render_feedback(feedback)


def render_history(client: ApiClient) -> None:
    if not _is_authenticated():
        st.markdown("<div class='dashboard-header'><span>RESUME LIBRARY</span><h1>Analysis History</h1><p>Review saved resume evaluations, scores, and detailed results.</p></div>", unsafe_allow_html=True)
        st.info("Sign in to access your saved analysis history."); return

    if "selected_analysis" in st.session_state:
        if st.button("← Back to History", key="history_back", width="content"):
            st.session_state.pop("selected_analysis", None)
            st.rerun()
        selected = st.session_state.get("selected_analysis")
        if isinstance(selected, dict) and selected:
            _render_history_details(selected)
        else:
            st.warning("This saved analysis is unavailable or could not be loaded.")
        return

    st.markdown("<div class='dashboard-header'><span>RESUME LIBRARY</span><h1>Analysis History</h1><p>Review saved resume evaluations, scores, and detailed results.</p></div>", unsafe_allow_html=True)
    offset = st.session_state.get("history_offset", 0)
    try:
        payload = client.history(_token(), limit=10, offset=offset)
        raw_rows = payload.get("analyses", []) if isinstance(payload, dict) else []
        rows = raw_rows if isinstance(raw_rows, list) else []
    except ApiError as exc: st.error(_friendly_api_error(exc)); return
    if not rows:
        with st.container(border=True):
            st.markdown("<div class='history-empty'><b>No saved analyses on this page</b><span>Analyze a resume to create a saved result and start building your history.</span></div>", unsafe_allow_html=True)
            if st.button("Analyze Resume", type="primary", key="history_empty_analyze"):
                _set_page("Analyze Resume")
    else:
        st.caption(f"Showing {len(rows)} saved {'analysis' if len(rows) == 1 else 'analyses'}")
    for index, raw_row in enumerate(rows):
        row = raw_row if isinstance(raw_row, dict) else {}
        analysis_id = row.get("id")
        record_key = str(analysis_id) if analysis_id else f"record-{offset + index}"
        with st.container(border=True):
            st.markdown("<span class='history-card-marker'></span>", unsafe_allow_html=True)
            st.markdown(_history_record_html(row), unsafe_allow_html=True)
            action_spacer, view_action, delete_action = st.columns((3.5, 1.25, 1), vertical_alignment="center")
            action_spacer.markdown("<span class='history-actions-marker'></span>", unsafe_allow_html=True)
            if view_action.button("View details", key=f"open-{record_key}", width="stretch", disabled=not bool(analysis_id)):
                try:
                    selected = client.get_analysis(analysis_id, _token())
                    if isinstance(selected, dict) and selected:
                        st.session_state.selected_analysis = selected
                        st.rerun()
                    else:
                        st.error("This saved analysis is unavailable or could not be loaded.")
                except ApiError as exc:
                    st.error(_friendly_api_error(exc))
            if delete_action.button("Delete", key=f"delete-{record_key}", width="stretch", disabled=not bool(analysis_id)):
                st.session_state.confirm_delete = analysis_id
            if analysis_id and st.session_state.get("confirm_delete") == analysis_id:
                st.warning("Delete this saved analysis? This cannot be undone.")
                confirm_spacer, yes, no = st.columns((3.5, 1.25, 1))
                confirm_spacer.write("")
                if yes.button("Confirm delete", key=f"confirm-{record_key}", width="stretch"):
                    try:
                        client.delete_analysis(analysis_id, _token())
                        st.session_state.pop("confirm_delete", None)
                        st.session_state.pop("selected_analysis", None)
                        st.rerun()
                    except ApiError as exc:
                        st.error(_friendly_api_error(exc))
                if no.button("Cancel", key=f"cancel-{record_key}", width="stretch"):
                    st.session_state.pop("confirm_delete", None)
                    st.rerun()
    pagination_start, previous, next_page, pagination_end = st.columns((2, 1, 1, 2))
    pagination_start.markdown("<span class='history-pagination-marker'></span>", unsafe_allow_html=True)
    pagination_end.write("")
    if previous.button("Previous", width="stretch", disabled=offset == 0): st.session_state.history_offset = max(0, offset - 10); st.rerun()
    if next_page.button("Next", width="stretch", disabled=len(rows) < 10): st.session_state.history_offset = offset + 10; st.rerun()


def _validate_profile_url(value: str) -> str | None:
    normalized = value.strip()
    if not normalized:
        return None
    if len(normalized) > 2048:
        return "URL must be 2,048 characters or fewer."
    try:
        parsed = urlsplit(normalized)
        hostname = parsed.hostname
        parsed.port
    except ValueError:
        return "Enter a valid HTTP or HTTPS URL."
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or not hostname
        or hostname.startswith(".")
        or hostname.endswith(".")
        or parsed.username
        or parsed.password
        or any(character.isspace() for character in normalized)
    ):
        return "Enter a valid HTTP or HTTPS URL."
    return None


def _initialize_profile_form() -> None:
    if st.session_state.get("profile_form_initialized"):
        return
    profile = st.session_state.get("saved_profile")
    record = profile if isinstance(profile, dict) else {}
    st.session_state.profile_full_name = record.get("full_name") or _session_display_name() or ""
    for key in ("linkedin_url", "github_url", "leetcode_url", "portfolio_url"):
        value = record.get(key)
        st.session_state[f"profile_{key}"] = value if isinstance(value, str) else ""
    st.session_state.profile_form_initialized = True


def _apply_saved_profile_to_form() -> None:
    profile = st.session_state.pop("profile_form_saved_values", None)
    if not isinstance(profile, dict):
        return
    st.session_state.profile_full_name = profile.get("full_name", "")
    for key in ("linkedin_url", "github_url", "leetcode_url", "portfolio_url"):
        st.session_state[f"profile_{key}"] = profile.get(key) or ""


def render_profile(settings: FrontendSettings, client: ApiClient) -> None:
    st.markdown("<div class='dashboard-header'><span>ACCOUNT</span><h1>Personal &amp; Developer Profile</h1><p>Keep your identity and professional links consistent across your workspace.</p></div>", unsafe_allow_html=True)
    if not _is_authenticated():
        st.info("You are using guest mode. Sign in to manage a profile and saved analyses.")
        return
    _ensure_profile_loaded(client)
    _initialize_profile_form()
    _apply_saved_profile_to_form()

    if error := st.session_state.get("profile_load_error"):
        st.error(error)
    if success := st.session_state.pop("profile_save_success", None):
        st.success(success)

    email = str(st.session_state.get("auth_email", "Authenticated user"))
    with st.form("profile_form"):
        with st.container(border=True):
            st.markdown("<div class='profile-section-marker card-heading'><h3>Personal Information</h3><p>Your saved display name and authenticated email.</p></div>", unsafe_allow_html=True)
            st.text_input("Full Name", key="profile_full_name", max_chars=200)
            st.text_input("Email", value=email, key="profile_email", disabled=True, help="Email is managed by Supabase Auth and cannot be changed here.")
        with st.container(border=True):
            st.markdown("<div class='profile-section-marker card-heading'><h3>Developer Profiles</h3><p>Optional links shown only in your private profile.</p></div>", unsafe_allow_html=True)
            left, right = st.columns(2)
            with left:
                st.text_input("LinkedIn URL", key="profile_linkedin_url", placeholder="https://www.linkedin.com/in/username")
                st.text_input("LeetCode URL", key="profile_leetcode_url", placeholder="https://leetcode.com/u/username")
            with right:
                st.text_input("GitHub URL", key="profile_github_url", placeholder="https://github.com/username")
                st.text_input("Portfolio URL", key="profile_portfolio_url", placeholder="https://your-site.example")
        submitted = st.form_submit_button("Save Profile", type="primary", width="stretch")

    if submitted:
        full_name = " ".join(str(st.session_state.get("profile_full_name", "")).split())
        field_values = {
            "linkedin_url": str(st.session_state.get("profile_linkedin_url", "")).strip(),
            "github_url": str(st.session_state.get("profile_github_url", "")).strip(),
            "leetcode_url": str(st.session_state.get("profile_leetcode_url", "")).strip(),
            "portfolio_url": str(st.session_state.get("profile_portfolio_url", "")).strip(),
        }
        errors: list[tuple[str, str]] = []
        if not full_name:
            errors.append(("Full Name", "Full Name is required."))
        labels = {"linkedin_url": "LinkedIn URL", "github_url": "GitHub URL", "leetcode_url": "LeetCode URL", "portfolio_url": "Portfolio URL"}
        for key, value in field_values.items():
            if message := _validate_profile_url(value):
                errors.append((labels[key], message))
        if errors:
            for label, message in errors:
                st.error(f"{label}: {message}")
        else:
            request = {"full_name": full_name, **{key: value or None for key, value in field_values.items()}}
            try:
                response = client.save_profile(request, _token())
                profile = response.get("profile") if isinstance(response, dict) else None
                if not isinstance(profile, dict):
                    raise ApiError("Profile storage returned an invalid response.")
            except ApiError as exc:
                st.error(_friendly_api_error(exc))
            else:
                st.session_state.saved_profile = profile
                st.session_state.profile = profile
                st.session_state.profile_form_saved_values = profile
                st.session_state.profile_save_success = "Profile saved successfully."
                st.rerun()

    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>Account Security</h3><p>Send a password reset link to your authenticated email.</p></div>", unsafe_allow_html=True)
        auth = _auth(settings)
        if st.button("Send password reset email", disabled=auth is None):
            try:
                auth.reset_password(email)
                st.success("If the account is available, a reset email has been sent.")
            except AuthError as exc:
                st.error(str(exc))


def _css() -> None:
    """Load the single shared stylesheet relative to this module."""
    st.markdown(f"<style>{STYLESHEET_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _render_sidebar(settings: FrontendSettings, current: str) -> str:
    logo_uri = _asset_data_uri(LOGO_PATH, "image/svg+xml")
    st.markdown(f"<div class='sidebar-brand'><img class='sidebar-logo' src='{logo_uri}' alt='AI Resume ATS document and checkmark logo'><div><h2>AI Resume ATS</h2><p>Resume Intelligence</p></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='sidebar-label'>WORKSPACE</div>", unsafe_allow_html=True)
    st.html(_sidebar_navigation_html(current))
    st.divider()
    sidebar_identity = str(st.session_state.get("auth_email", "Guest mode"))
    sidebar_name = _session_display_name() if _is_authenticated() else None
    initial_source = sidebar_name or sidebar_identity
    initial = html.escape(initial_source[:1].upper() if initial_source else "U")
    profile_label = html.escape(sidebar_name) if sidebar_name else "Signed in" if _is_authenticated() else "Guest mode"
    st.markdown(f"<div class='sidebar-profile'><div class='profile-avatar'>{initial}</div><div><b>{profile_label}</b><span>{html.escape(sidebar_identity)}</span></div></div>", unsafe_allow_html=True)
    if st.session_state.get("browser_authenticated"):
        _render_browser_logout(settings, "sidebar_browser_logout", width="stretch")
    elif _token() and st.button("Sign out", width="stretch"):
        auth = _auth(settings)
        if auth:
            auth.logout()
        clear_session(st.session_state)
        st.session_state.pop("guest_mode", None)
        st.rerun()
    return current



def main() -> None:
    st.set_page_config(page_title="AI Resume ATS", page_icon="📄", layout="wide")
    _css(); settings = load_frontend_settings()
    auth_result = st.query_params.get("auth")
    if auth_result:
        st.query_params.clear()
        if auth_result == "success": st.session_state.oauth_success = "Signed in with Google."
        else: st.session_state.oauth_error = "Google sign-in was cancelled or could not be completed. Please try again."
    _restore_browser_session(settings)
    if success := st.session_state.pop("oauth_success", None):
        st.success(success)
    if not _is_authenticated() and not st.session_state.get("guest_mode"):
        render_sign_in(settings); return
    client = _client(settings)
    _ensure_profile_loaded(client)
    current = _page_from_query(); st.session_state.current_page = current
    with st.sidebar:
        page = _render_sidebar(settings, current)
    {"Dashboard": lambda: render_dashboard(client), "Analyze Resume": lambda: render_analyze(settings, client), "Analysis History": lambda: render_history(client), "Profile": lambda: render_profile(settings, client)}[page]()


if __name__ == "__main__": main()
