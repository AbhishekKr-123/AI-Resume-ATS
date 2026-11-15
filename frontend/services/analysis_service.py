"""Analysis client construction, health checks, and safe error presentation."""

from __future__ import annotations

from typing import Any

import streamlit as st

from frontend.api_client import ApiClient, ApiError
from frontend.auth import clear_session
from frontend.config import FrontendSettings
from frontend.utils.session_state import browser_session_id


def check_backend(client: ApiClient) -> dict[str, Any]:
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
    return check_backend(ApiClient(api_base_url))


def create_api_client(settings: FrontendSettings) -> ApiClient:
    return ApiClient(
        settings.api_base_url,
        session_id=browser_session_id(settings),
        session_cookie_name=settings.auth_cookie_name,
    )


def friendly_api_error(error: ApiError) -> str:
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
