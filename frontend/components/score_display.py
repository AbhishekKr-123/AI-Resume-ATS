"""Reusable deterministic ATS result presentation."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st


def score_band(score: float) -> str:
    return "Strong" if score >= 75 else "Developing" if score >= 50 else "Needs work"


def _safe_strings(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        value = [value]
    return [str(item).strip() for item in value if isinstance(item, (str, int, float)) and str(item).strip()]


def _render_text_list(value: Any, empty_message: str) -> None:
    items = _safe_strings(value)
    if not items:
        st.caption(empty_message)
        return
    st.markdown("".join(f"- {html.escape(item)}\n" for item in items))


def render_analysis(analysis: dict) -> None:
    score = float(analysis["overall_ats_score"])
    st.metric("ATS score", f"{score:.1f} / 100", score_band(score))
    st.progress(int(max(0, min(100, score))))
    st.caption(analysis.get("disclaimer", "This score is an indicator, not a hiring probability."))
    st.subheader("Score breakdown")
    for name, item in analysis.get("components", {}).items():
        label = name.replace("_", " ").title()
        st.markdown(f"**{html.escape(label)}** — {item.get('score', 0):.1f}/100 · weight {item.get('weight', 0)}%")
        st.progress(int(max(0, min(100, item.get("score", 0)))))
        st.caption(item.get("explanation", ""))
    left, right = st.columns(2)
    with left:
        st.subheader("Matched skills")
        _render_text_list(analysis.get("matched_skills"), "None identified")
        st.subheader("Matched keywords")
        _render_text_list(analysis.get("matched_keywords"), "None identified")
    with right:
        st.subheader("Missing skills")
        _render_text_list(analysis.get("missing_skills"), "None identified")
        st.subheader("Missing keywords")
        _render_text_list(analysis.get("missing_keywords"), "None identified")
    st.subheader("Relevant evidence")
    evidence_rendered = False
    for item in analysis.get("relevant_resume_evidence", []) if isinstance(analysis.get("relevant_resume_evidence"), list) else []:
        if not isinstance(item, dict):
            continue
        section = item.get("resume_section")
        similarity = item.get("similarity")
        if isinstance(section, str) and section.strip():
            suffix = f" — {float(similarity) * 100:.1f}% similarity" if isinstance(similarity, (int, float)) else ""
            st.markdown(f"- **{html.escape(section.replace('_', ' ').title())}**{suffix}")
            evidence_rendered = True
    if not evidence_rendered:
        st.caption("No relevant evidence was included.")
    st.subheader("Areas needing improvement")
    areas_rendered = False
    for item in analysis.get("areas_needing_improvement", []) if isinstance(analysis.get("areas_needing_improvement"), list) else []:
        if not isinstance(item, dict):
            continue
        component = item.get("component")
        missing = _safe_strings(item.get("missing_requirements"))
        if isinstance(component, str) and component.strip():
            st.markdown(f"**{html.escape(component.replace('_', ' ').title())}**")
            _render_text_list(missing, "No specific missing requirements were included.")
            areas_rendered = True
    if not areas_rendered:
        st.caption("No improvement areas were included.")
    # st.caption(f"Methodology: {analysis.get('methodology_version', 'deterministic-ats-v1')}")
