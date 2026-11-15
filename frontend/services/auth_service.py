"""Frontend authentication and opaque browser-session operations."""

from __future__ import annotations

import json
import logging

import streamlit as st

from frontend.api_client import ApiError
from frontend.auth import AuthError, SupabaseAuth, clear_session
from frontend.config import FrontendSettings
from frontend.services.analysis_service import create_api_client
from frontend.utils.session_state import browser_session_id, token

logger = logging.getLogger(__name__)


def auth_client(settings: FrontendSettings) -> SupabaseAuth | None:
    if not settings.supabase_url or not settings.supabase_publishable_key:
        return None
    return SupabaseAuth(settings.supabase_url, settings.supabase_publishable_key)


def restore_browser_session(settings: FrontendSettings) -> None:
    if token() or not browser_session_id(settings):
        return
    try:
        status = create_api_client(settings).session()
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


def consume_google_callback(auth: SupabaseAuth | None) -> None:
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
            access_token, email = auth.complete_google_callback(str(code), str(flow_id))
        st.session_state.access_token = access_token
        st.session_state.auth_email = email
        if auth.display_name:
            st.session_state.auth_display_name = auth.display_name
        st.session_state.pop("guest_mode", None)
        st.session_state.oauth_success = "Signed in with Google."
    except AuthError as exc:
        st.session_state.oauth_error = str(exc)
    finally:
        st.query_params.clear()


def json_for_script(value: str) -> str:
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def browser_logout_html(settings: FrontendSettings, csrf: str) -> str:
    logout_url = json_for_script(settings.auth_public_url + "/auth/logout")
    csrf_value = json_for_script(csrf)
    redirect_url = json_for_script(settings.oauth_redirect_url)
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
