"""Reusable, defensive display for Groq feedback returned by the backend."""

from __future__ import annotations

import html
import json
from collections.abc import Mapping, Sequence
from typing import Any

import streamlit as st


def _text(value: Any) -> str:
    """Return user-facing scalar text without ever serializing containers."""
    if isinstance(value, str):
        cleaned = value.strip()
        return "" if cleaned.casefold() in {"none", "null"} else cleaned
    return ""


_FEEDBACK_FIELDS = {
    "overall_feedback",
    "strengths",
    "missing_skills_feedback",
    "resume_improvements",
    "project_recommendations",
    "action_plan",
}


def _parsed(value: Any) -> Any:
    """Decode container-shaped JSON strings while leaving ordinary text alone."""
    current = value
    for _ in range(2):
        if not isinstance(current, str):
            break
        candidate = current.strip()
        if not candidate or candidate[0] not in "[{":
            break
        try:
            current = json.loads(candidate)
        except (json.JSONDecodeError, TypeError):
            break
    return current


def _items(value: Any) -> list[Any]:
    parsed = _parsed(value)
    if isinstance(parsed, Mapping):
        return [parsed]
    if isinstance(parsed, Sequence) and not isinstance(parsed, (str, bytes, bytearray)):
        items: list[Any] = []
        for item in parsed:
            normalized = _parsed(item)
            if isinstance(normalized, Sequence) and not isinstance(normalized, (str, bytes, bytearray)):
                continue
            items.append(normalized)
        return items
    return [parsed] if _text(parsed) else []


def _feedback_mapping(value: Any) -> Mapping[str, Any] | None:
    parsed = _parsed(value)
    if isinstance(parsed, Mapping):
        if not (_FEEDBACK_FIELDS & set(parsed)) and "feedback" in parsed:
            return _feedback_mapping(parsed.get("feedback"))
        return parsed
    if isinstance(parsed, Sequence) and not isinstance(parsed, (str, bytes, bytearray)):
        entries = [_parsed(item) for item in parsed]
        mappings = [item for item in entries if isinstance(item, Mapping)]
        if len(mappings) == 1 and (_FEEDBACK_FIELDS & set(mappings[0])):
            return mappings[0]
        if mappings:
            return {"strengths": mappings}
    return None


def _chips(value: Any, tone: str = "") -> str:
    chips = [
        f'<span class="feedback-chip {tone}">{html.escape(text)}</span>'
        for item in _items(value)
        if (text := _text(item))
    ]
    return f'<div class="feedback-chips">{"".join(chips)}</div>' if chips else ""


def _card(title: str, paragraphs: list[tuple[str, str]], tone: str, chips: str = "", badge: str = "") -> str:
    body = "".join(
        f'<p>{"<b>" + html.escape(label) + ":</b> " if label else ""}{html.escape(text)}</p>'
        for label, text in paragraphs
        if text
    )
    badge_markup = f'<span class="feedback-badge">{html.escape(badge)}</span>' if badge else ""
    return (
        f'<article class="feedback-card {tone}">'
        f'<div class="feedback-card-title"><h4>{html.escape(title)}</h4>{badge_markup}</div>'
        f"{body}{chips}</article>"
    )


def _strength_cards(value: Any) -> list[str]:
    cards: list[str] = []
    for item in _items(value):
        if isinstance(item, Mapping):
            title = _text(item.get("title"))
            explanation = _text(item.get("explanation"))
            evidence = _chips(item.get("supporting_evidence"), "evidence")
        else:
            title, explanation, evidence = _text(item), "", ""
        if title or explanation or evidence:
            cards.append(_card(title or "Documented strength", [("", explanation)], "strength", evidence))
    return cards


def _improvement_cards(feedback: Mapping[str, Any]) -> list[str]:
    cards: list[str] = []

    for item in _items(feedback.get("missing_skills_feedback")):
        if isinstance(item, Mapping):
            title = _text(item.get("skill"))
            recommendation = _text(item.get("recommendation"))
            importance = _text(item.get("importance")).replace("_", " ").title()
        else:
            title, recommendation, importance = _text(item), "", ""
        if title or recommendation:
            cards.append(_card(title or "Skill alignment", [("", recommendation)], "improvement", badge=importance))

    for item in _items(feedback.get("resume_improvements")):
        if isinstance(item, Mapping):
            title = _text(item.get("section"))
            issue = _text(item.get("current_issue"))
            suggestion = _text(item.get("suggestion"))
        else:
            title, issue, suggestion = _text(item), "", ""
        if title or issue or suggestion:
            cards.append(
                _card(
                    title or "Resume improvement",
                    [("Current issue", issue), ("Suggestion", suggestion)],
                    "improvement",
                )
            )

    for item in _items(feedback.get("project_recommendations")):
        if isinstance(item, Mapping):
            title = _text(item.get("project_name"))
            description = _text(item.get("description"))
            skills = _chips(item.get("skills_demonstrated"), "recommendation")
        else:
            title, description, skills = _text(item), "", ""
        if title or description or skills:
            cards.append(_card(title or "Project recommendation", [("", description)], "recommendation", skills))

    return cards


def _action_plan(feedback: Mapping[str, Any]) -> str:
    plan = feedback.get("action_plan")
    if not isinstance(plan, Mapping):
        return ""
    priority_groups = (
        ("high_priority", "High Priority", "high"),
        ("medium_priority", "Medium Priority", "medium"),
        ("long_term", "Long Term", "long"),
    )
    normalized_entries = {
        key: [html.escape(text) for item in _items(plan.get(key)) if (text := _text(item))]
        for key, _, _ in priority_groups
    }
    if not any(normalized_entries.values()):
        return ""
    groups: list[str] = []
    for key, label, tone in priority_groups:
        entries = normalized_entries[key]
        steps = (
            f'<ol>{"".join(f"<li>{entry}</li>" for entry in entries)}</ol>'
            if entries else '<p class="feedback-plan-empty">No actions assigned.</p>'
        )
        groups.append(
            f'<section class="feedback-plan-group priority-{tone}">'
            f'<h4><i class="feedback-priority-indicator" aria-hidden="true"></i>'
            f'<span class="feedback-plan-title">{label}</span></h4>{steps}</section>'
        )
    return "".join(groups)


def render_feedback(feedback: Any, *, show_heading: bool = True) -> None:
    """Render known feedback fields as safe cards without exposing raw objects."""
    if show_heading:
        st.subheader("AI feedback")
    normalized = _feedback_mapping(feedback)
    if normalized is None:
        st.caption("AI feedback is unavailable for this analysis.")
        return

    summary = _text(normalized.get("overall_feedback"))
    summary_text = html.escape(summary) if summary else "No overall feedback summary was included."
    st.markdown(
        f'<section class="feedback-summary"><span>Overall feedback</span><p>{summary_text}</p></section>',
        unsafe_allow_html=True,
    )

    strengths = _strength_cards(normalized.get("strengths"))
    st.markdown('<div class="feedback-section-heading strength"><h3>Strengths</h3></div>', unsafe_allow_html=True)
    if strengths:
        st.markdown(f'<div class="feedback-card-list">{"".join(strengths)}</div>', unsafe_allow_html=True)
    else:
        st.caption("No specific strengths were included in this feedback.")

    improvements = _improvement_cards(normalized)
    st.markdown(
        '<div class="feedback-section-heading improvement"><h3>Areas for Improvement</h3></div>',
        unsafe_allow_html=True,
    )
    if improvements:
        st.markdown(f'<div class="feedback-card-list">{"".join(improvements)}</div>', unsafe_allow_html=True)
    else:
        st.caption("No specific improvement areas were included in this feedback.")

    plan = _action_plan(normalized)
    if plan:
        st.markdown('<div class="feedback-section-heading"><h3>Action Plan</h3></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="feedback-plan">{plan}</div>', unsafe_allow_html=True)
