"""Authenticated profile loading and form-state synchronization."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import ApiClient, ApiError
from frontend.services.analysis_service import friendly_api_error
from frontend.utils.session_state import is_authenticated, session_display_name, token


def ensure_profile_loaded(client: ApiClient) -> None:
    if not is_authenticated() or st.session_state.get("profile_loaded"):
        return
    try:
        payload = client.profile(token())
    except ApiError as exc:
        st.session_state.profile_load_error = friendly_api_error(exc)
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


def initialize_profile_form() -> None:
    if st.session_state.get("profile_form_initialized"):
        return
    profile = st.session_state.get("saved_profile")
    record = profile if isinstance(profile, dict) else {}
    st.session_state.profile_full_name = record.get("full_name") or session_display_name() or ""
    for key in ("linkedin_url", "github_url", "leetcode_url", "portfolio_url"):
        value = record.get(key)
        st.session_state[f"profile_{key}"] = value if isinstance(value, str) else ""
    st.session_state.profile_form_initialized = True


def apply_saved_profile_to_form() -> None:
    profile = st.session_state.pop("profile_form_saved_values", None)
    if not isinstance(profile, dict):
        return
    st.session_state.profile_full_name = profile.get("full_name", "")
    for key in ("linkedin_url", "github_url", "leetcode_url", "portfolio_url"):
        st.session_state[f"profile_{key}"] = profile.get(key) or ""
