"""Streamlit entry point and page router for AI Resume ATS."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# `streamlit run frontend/app.py` can place frontend/ first on sys.path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
STYLESHEET_PATH = Path(__file__).resolve().parent / "styles" / "main.css"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.components.analysis_cards import (  # noqa: E402
    render_analysis_feedback as _render_analysis_feedback,
    render_analyze_result as _render_analyze_result,
)
from frontend.components.common import (  # noqa: E402
    list_value as _list_value,
    render_requirement_chips as _render_requirement_chips,
    render_requirement_group as _render_requirement_group,
    render_scoring_explanations as _render_scoring_explanations,
)
from frontend.components.sidebar import (  # noqa: E402
    render_browser_logout as _render_browser_logout,
    render_sidebar as _render_sidebar,
    sidebar_navigation_html as _sidebar_navigation_html,
)
from frontend.config import FrontendSettings, load_frontend_settings  # noqa: E402
from frontend.constants import PAGES, SCORE_COMPONENTS  # noqa: E402
from frontend.pages.analyze import render_analyze  # noqa: E402
from frontend.pages.dashboard import render_dashboard  # noqa: E402
from frontend.pages.history import render_history, _render_history_details  # noqa: E402
from frontend.pages.landing import (  # noqa: E402
    _render_password_reset,
    _run_auth,
    _show_reset_form,
    oauth_link_html as _oauth_link_html,
    render_sign_in,
)
from frontend.pages.profile import render_profile  # noqa: E402
from frontend.services.analysis_service import (  # noqa: E402
    backend_status,
    check_backend,
    create_api_client as _client,
    friendly_api_error as _friendly_api_error,
)
from frontend.services.auth_service import (  # noqa: E402
    auth_client as _auth,
    browser_logout_html as _browser_logout_html,
    consume_google_callback as _consume_google_callback,
    json_for_script as _json_for_script,
    restore_browser_session as _restore_browser_session,
)
from frontend.services.history_service import (  # noqa: E402
    dashboard_history as _dashboard_history,
    dashboard_metrics as _dashboard_metrics,
    history_analysis as _history_analysis,
)
from frontend.services.profile_service import (  # noqa: E402
    apply_saved_profile_to_form as _apply_saved_profile_to_form,
    ensure_profile_loaded as _ensure_profile_loaded,
    initialize_profile_form as _initialize_profile_form,
)
from frontend.utils.assets import (  # noqa: E402
    LANDING_ICONS,
    LOGO_PATH,
    NAVIGATION_ICONS,
    asset_data_uri as _asset_data_uri,
    landing_icon_uri as _landing_icon_uri,
    navigation_icon_uri as _navigation_icon_uri,
)
from frontend.utils.formatters import (  # noqa: E402
    analysis_date as _analysis_date,
    display_name as _display_name,
    email_display_name as _email_display_name,
    history_record_html as _history_record_html,
    history_score as _history_score,
    latest_breakdown as _latest_breakdown,
    score_chart_data as _score_chart_data,
    token_display_name as _token_display_name,
)
from frontend.utils.navigation import (  # noqa: E402
    page_from_query as _page_from_query,
    set_page as _set_page,
)
from frontend.utils.session_state import (  # noqa: E402
    browser_session_id as _browser_session_id,
    is_authenticated as _is_authenticated,
    session_display_name as _session_display_name,
    token as _token,
)
from frontend.utils.validators import (  # noqa: E402
    valid_email as _valid_email,
    upload_limit_mib as _upload_limit_mib,
    validate_profile_url as _validate_profile_url,
    validate_upload as _validate_upload,
)


def _css() -> None:
    """Load the single shared stylesheet in the original order."""
    st.markdown(f"<style>{STYLESHEET_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="AI Resume ATS", page_icon="📄", layout="wide")
    _css(); settings = load_frontend_settings()
    auth_result = st.query_params.get("auth")
    if auth_result:
        st.query_params.clear()
        if auth_result == "success":
            st.session_state.oauth_success = "Signed in with Google."
        else:
            st.session_state.oauth_error = "Google sign-in was cancelled or could not be completed. Please try again."
    _restore_browser_session(settings)
    if success := st.session_state.pop("oauth_success", None):
        st.success(success)
    if not _is_authenticated() and not st.session_state.get("guest_mode"):
        render_sign_in(settings)
        return
    client = _client(settings)
    _ensure_profile_loaded(client)
    current = _page_from_query()
    st.session_state.current_page = current
    with st.sidebar:
        page = _render_sidebar(settings, current)
    {
        "Dashboard": lambda: render_dashboard(client),
        "Analyze Resume": lambda: render_analyze(settings, client),
        "Analysis History": lambda: render_history(client),
        "Profile": lambda: render_profile(settings, client),
    }[page]()


if __name__ == "__main__":
    main()
