"""Workspace sidebar and authentication controls."""

from __future__ import annotations

import html
from urllib.parse import urlencode

import streamlit as st

from frontend.auth import clear_session
from frontend.config import FrontendSettings
from frontend.constants import PAGES
from frontend.services.auth_service import auth_client, browser_logout_html
from frontend.utils.assets import LOGO_PATH, asset_data_uri, navigation_icon_uri
from frontend.utils.session_state import is_authenticated, session_display_name, token


def sidebar_navigation_html(current: str) -> str:
    items = []
    for page in PAGES:
        active = " active" if page == current else ""
        href = f"?{urlencode({'page': page})}"
        current_attribute = ' aria-current="page"' if page == current else ""
        icon_uri = navigation_icon_uri(page, page == current)
        items.append(
            f'<a class="sidebar-nav-item{active}" href="{html.escape(href, quote=True)}" target="_self"{current_attribute}>'
            f'<img class="sidebar-nav-icon" src="{icon_uri}" width="21" height="21" alt=""/>'
            f'<span>{html.escape(page)}</span></a>'
        )
    return '<nav class="sidebar-nav" aria-label="Workspace navigation">' + "".join(items) + "</nav>"


def render_browser_logout(settings: FrontendSettings, key: str, width: str = "content") -> None:
    if not st.button("Sign out", key=key, type="primary", width=width):
        return
    csrf = st.session_state.get("auth_csrf_token")
    if not csrf:
        clear_session(st.session_state)
        st.rerun()
    st.html(browser_logout_html(settings, csrf), unsafe_allow_javascript=True)


def render_sidebar(settings: FrontendSettings, current: str) -> str:
    logo_uri = asset_data_uri(LOGO_PATH, "image/svg+xml")
    st.markdown(f"<div class='sidebar-brand'><img class='sidebar-logo' src='{logo_uri}' alt='AI Resume ATS document and checkmark logo'><div><h2>AI Resume ATS</h2><p>Resume Intelligence</p></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='sidebar-label'>WORKSPACE</div>", unsafe_allow_html=True)
    st.html(sidebar_navigation_html(current))
    st.divider()
    sidebar_identity = str(st.session_state.get("auth_email", "Guest mode"))
    sidebar_name = session_display_name() if is_authenticated() else None
    initial_source = sidebar_name or sidebar_identity
    initial = html.escape(initial_source[:1].upper() if initial_source else "U")
    profile_label = html.escape(sidebar_name) if sidebar_name else "Signed in" if is_authenticated() else "Guest mode"
    st.markdown(f"<div class='sidebar-profile'><div class='profile-avatar'>{initial}</div><div><b>{profile_label}</b><span>{html.escape(sidebar_identity)}</span></div></div>", unsafe_allow_html=True)
    if st.session_state.get("browser_authenticated"):
        render_browser_logout(settings, "sidebar_browser_logout", width="stretch")
    elif token() and st.button("Sign out", width="stretch"):
        auth = auth_client(settings)
        if auth:
            auth.logout()
        clear_session(st.session_state)
        st.session_state.pop("guest_mode", None)
        st.rerun()
    return current
