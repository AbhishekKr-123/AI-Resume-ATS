"""Authenticated profile page."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import ApiClient, ApiError
from frontend.auth import AuthError
from frontend.config import FrontendSettings
from frontend.services.analysis_service import friendly_api_error as _friendly_api_error
from frontend.services.auth_service import auth_client as _auth
from frontend.services.profile_service import apply_saved_profile_to_form as _apply_saved_profile_to_form, ensure_profile_loaded as _ensure_profile_loaded, initialize_profile_form as _initialize_profile_form
from frontend.utils.session_state import is_authenticated as _is_authenticated, token as _token
from frontend.utils.validators import validate_profile_url as _validate_profile_url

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
