"""Frontend-only input validation."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_upload(uploaded_file: Any, job_description: str, max_bytes: int) -> str | None:
    if uploaded_file is None: return "Please upload a valid PDF or DOCX file."
    if not uploaded_file.name.lower().endswith((".pdf", ".docx")): return "Please upload a valid PDF or DOCX file."
    if uploaded_file.size > max_bytes: return f"The selected file exceeds the {max_bytes // (1024 * 1024)} MiB upload limit."
    if not job_description.strip(): return "Enter a job description before continuing."
    return None


def upload_limit_mib(max_bytes: int) -> int:
    return max(1, max_bytes // (1024 * 1024))


def valid_email(email: str) -> bool:
    return bool(EMAIL_PATTERN.fullmatch(email.strip()))


def validate_profile_url(value: str) -> str | None:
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
        parsed.scheme not in {"http", "https"} or not parsed.netloc or not hostname
        or hostname.startswith(".") or hostname.endswith(".") or parsed.username or parsed.password
        or any(character.isspace() for character in normalized)
    ):
        return "Enter a valid HTTP or HTTPS URL."
    return None
