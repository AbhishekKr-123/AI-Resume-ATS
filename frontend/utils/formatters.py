"""Pure presentation formatting helpers."""

from __future__ import annotations

import base64
import html
import json
import math
import re
from datetime import datetime
from typing import Any

from frontend.components.score_display import score_band
from frontend.constants import SCORE_COMPONENTS


def display_name(identity: Any) -> str | None:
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


def token_display_name(access_token: str | None) -> str | None:
    if not access_token:
        return None
    try:
        payload = access_token.split(".")[1]
        decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        claims = json.loads(decoded.decode("utf-8"))
    except (IndexError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return display_name(claims)


def email_display_name(email: Any) -> str | None:
    if not isinstance(email, str) or "@" not in email:
        return None
    words = re.sub(r"[._-]+", " ", email.split("@", 1)[0]).split()
    return " ".join(word.capitalize() for word in words) or None


def analysis_date(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return "Date unavailable"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    return parsed.strftime("%b %d, %Y")


def history_score(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    score = float(value)
    return score if math.isfinite(score) else None


def score_chart_data(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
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


def latest_breakdown(rows: list[dict[str, Any]]) -> list[tuple[str, float]]:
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


def history_record_html(record: dict[str, Any]) -> str:
    filename_value = record.get("filename")
    filename = str(filename_value).strip() if isinstance(filename_value, str) and filename_value.strip() else "Untitled resume"
    date = analysis_date(record.get("created_at"))
    score = history_score(record.get("overall_score"))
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
