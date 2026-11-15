"""Shared cards for current and persisted ATS analysis details."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from backend.app.scoring.common import filter_keyword_terms
from frontend.components.common import (
    list_value,
    render_requirement_chips,
    render_requirement_group,
    render_scoring_explanations,
)
from frontend.components.feedback_display import render_feedback
from frontend.components.score_display import score_band
from frontend.constants import SCORE_COMPONENTS


def render_analysis_feedback(feedback: Any) -> None:
    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>AI feedback</h3><p>Optional guidance generated from the completed ATS analysis.</p></div>", unsafe_allow_html=True)
        if feedback is None or feedback == "" or feedback == {} or feedback == []:
            st.markdown("<div class='analysis-empty compact'><b>AI feedback not generated</b><span>Use Generate AI feedback to request optional recommendations.</span></div>", unsafe_allow_html=True)
            return
        render_feedback(feedback, show_heading=False)


def render_analyze_result(result: dict[str, Any]) -> None:
    analysis = result.get("analysis")
    if not isinstance(analysis, dict):
        st.warning("The analysis completed, but no result details were returned.")
        return

    raw_score = analysis.get("overall_ats_score", 0)
    score = float(raw_score) if isinstance(raw_score, (int, float)) else 0.0
    bounded_score = max(0.0, min(100.0, score))
    st.markdown("<div class='analysis-results-heading'><span>ANALYSIS COMPLETE</span><h2>Your resume results</h2><p>Review the score, matched requirements, and evidence returned by the ATS analysis.</p></div>", unsafe_allow_html=True)

    with st.container(border=True):
        score_column, summary_column = st.columns((0.34, 0.66), vertical_alignment="center")
        with score_column:
            st.markdown(
                f'<div class="ats-score" style="--score:{bounded_score:.1f}"><div><b>{score:.1f}</b><span>/ 100</span></div></div>',
                unsafe_allow_html=True,
            )
        with summary_column:
            band = score_band(score)
            band_class = "strong" if band == "Strong" else "needs-work" if band == "Needs work" else ""
            st.markdown(f'<span class="score-badge {band_class}">{html.escape(band)}</span>', unsafe_allow_html=True)
            st.markdown("### Overall ATS score")
            st.write("This score summarizes alignment across the five configured ATS components.")
            st.caption(analysis.get("disclaimer", "This score is an indicator, not a hiring probability."))

    components = analysis.get("components") if isinstance(analysis.get("components"), dict) else {}
    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>Component score breakdown</h3><p>The existing 35 / 25 / 15 / 15 / 10 weighted scoring components.</p></div>", unsafe_allow_html=True)
        rendered_components = 0
        scoring_explanations: list[tuple[str, str]] = []
        for key, label in SCORE_COMPONENTS:
            item = components.get(key)
            if not isinstance(item, dict):
                continue
            component_score = item.get("score", 0)
            numeric_score = float(component_score) if isinstance(component_score, (int, float)) else 0.0
            weight = item.get("weight", 0)
            st.markdown(
                f'<div class="analysis-score-row"><div><span>{html.escape(label)}</span><small>Weight {html.escape(str(weight))}%</small><b>{numeric_score:.1f}</b></div><div class="score-track"><i style="width:{max(0, min(100, numeric_score)):.1f}%"></i></div></div>',
                unsafe_allow_html=True,
            )
            if explanation := item.get("explanation"):
                scoring_explanations.append((label, str(explanation)))
            rendered_components += 1
        if not rendered_components:
            st.info("Component score details were not included in this result.")
        render_scoring_explanations(scoring_explanations)

    requirements_left, requirements_right = st.columns(2)
    with requirements_left:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Matched requirements</h3><p>Skills and keywords found in the resume.</p></div>", unsafe_allow_html=True)
            render_requirement_group("Matched skills", analysis.get("matched_skills"), "No matched skills were identified.")
            render_requirement_group("Matched keywords", filter_keyword_terms(list_value(analysis.get("matched_keywords"))), "No matched keywords were identified.")
    with requirements_right:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Missing requirements</h3><p>Existing gaps identified against the job description.</p></div>", unsafe_allow_html=True)
            render_requirement_group("Missing skills", analysis.get("missing_skills"), "No missing skills were identified.", "missing")
            render_requirement_group("Missing keywords", filter_keyword_terms(list_value(analysis.get("missing_keywords"))), "No missing keywords were identified.", "missing")

    evidence_column, improvement_column = st.columns(2)
    with evidence_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Resume strengths</h3><p>Relevant resume evidence returned by semantic analysis.</p></div>", unsafe_allow_html=True)
            evidence = list_value(analysis.get("relevant_resume_evidence"))
            if not evidence:
                st.caption("No relevant resume evidence was included in this result.")
            for item in evidence:
                if isinstance(item, dict):
                    section = str(item.get("resume_section", "Resume section")).replace("_", " ").title()
                    similarity = item.get("similarity")
                    suffix = f" · {float(similarity) * 100:.1f}% similarity" if isinstance(similarity, (int, float)) else ""
                    st.markdown(f"- **{section}**{suffix}")
                else:
                    st.write(f"- {item}")
    with improvement_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Areas for improvement</h3><p>Existing component gaps and missing requirements.</p></div>", unsafe_allow_html=True)
            areas = list_value(analysis.get("areas_needing_improvement"))
            if not areas:
                st.caption("No improvement areas were included in this result.")
            for area in areas:
                if not isinstance(area, dict):
                    st.write(f"- {area}")
                    continue
                component = str(area.get("component", "Component")).replace("_", " ").title()
                missing = list_value(area.get("missing_requirements"))
                if str(area.get("component", "")).casefold() == "keywords":
                    missing = filter_keyword_terms(missing)
                st.markdown(f"**{component}**")
                if missing:
                    render_requirement_chips(missing, "missing", "improvement-requirements")
                else:
                    st.caption("Review this component for additional alignment opportunities.")

    render_analysis_feedback(result.get("feedback"))
