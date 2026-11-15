"""Central accessors for existing Streamlit session and cookie state."""

from __future__ import annotations

import streamlit as st

from frontend.config import FrontendSettings
from frontend.utils.formatters import display_name, email_display_name, token_display_name


def token() -> str | None:
    return st.session_state.get("access_token")


def browser_session_id(settings: FrontendSettings) -> str | None:
    return st.context.cookies.get(settings.auth_cookie_name)


def is_authenticated() -> bool:
    return bool(token() or st.session_state.get("browser_authenticated"))


def session_display_name() -> str | None:
    saved_profile = st.session_state.get("saved_profile")
    if isinstance(saved_profile, dict):
        saved_name = display_name(saved_profile)
        if saved_name:
            return saved_name
    identity = {
        key: st.session_state.get(key)
        for key in ("profile", "user_metadata", "auth_profile", "auth_user_metadata", "full_name", "name", "display_name", "auth_display_name")
    }
    return display_name(identity) or token_display_name(token()) or email_display_name(st.session_state.get("auth_email"))
