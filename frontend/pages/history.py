"""Saved analysis history page and details."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from frontend.api_client import ApiClient, ApiError
from frontend.components.common import list_value as _list_value, render_requirement_chips as _render_requirement_chips, render_requirement_group as _render_requirement_group, render_scoring_explanations as _render_scoring_explanations
from frontend.components.feedback_display import render_feedback
from frontend.constants import SCORE_COMPONENTS
from frontend.services.analysis_service import friendly_api_error as _friendly_api_error
from frontend.services.history_service import history_analysis as _history_analysis
from frontend.utils.formatters import analysis_date as _analysis_date, history_record_html as _history_record_html, history_score as _history_score
from frontend.utils.navigation import set_page as _set_page
from frontend.utils.session_state import is_authenticated as _is_authenticated, token as _token

def _render_history_details(record: dict[str, Any]) -> None:
    analysis = _history_analysis(record)
    score = _history_score(record.get("overall_score"))
    filename = record.get("filename") if isinstance(record.get("filename"), str) and record.get("filename") else "Untitled resume"
    st.markdown("<div class='history-details-heading'><span>SELECTED ANALYSIS</span><h2>Analysis details</h2><p>Review the persisted scores, requirements, and evidence for this resume.</p></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("<span class='history-details-marker'></span>", unsafe_allow_html=True)
        score_column, context_column = st.columns((1, 3), vertical_alignment="center")
        with score_column:
            if score is None:
                st.markdown("<div class='history-overall-score unavailable'><b>—</b><span>Score unavailable</span></div>", unsafe_allow_html=True)
            else:
                st.markdown(f"<div class='history-overall-score'><b>{score:.1f}</b><span>ATS score / 100</span></div>", unsafe_allow_html=True)
        with context_column:
            st.markdown(f"### {html.escape(str(filename))}")
            st.caption(f"Analyzed {_analysis_date(record.get('created_at'))}")
            st.caption(analysis["disclaimer"])

    components = analysis.get("components") if isinstance(analysis.get("components"), dict) else {}
    with st.container(border=True):
        st.markdown("<div class='card-heading'><h3>Component scores</h3><p>Persisted scoring details from this analysis.</p></div>", unsafe_allow_html=True)
        rendered = 0
        scoring_explanations: list[tuple[str, str]] = []
        for key, label in SCORE_COMPONENTS:
            item = components.get(key)
            if not isinstance(item, dict):
                continue
            component_score = _history_score(item.get("score"))
            weight = item.get("weight")
            weight_text = f"Weight {weight}%" if isinstance(weight, (int, float)) else "Weight unavailable"
            score_text = f"{component_score:.1f}" if component_score is not None else "—"
            width = max(0.0, min(100.0, component_score)) if component_score is not None else 0.0
            st.markdown(
                f'<div class="analysis-score-row"><div><span>{html.escape(label)}</span><small>{html.escape(weight_text)}</small><b>{score_text}</b></div><div class="score-track"><i style="width:{width:.1f}%"></i></div></div>',
                unsafe_allow_html=True,
            )
            if explanation := item.get("explanation"):
                scoring_explanations.append((label, str(explanation)))
            rendered += 1
        if not rendered:
            st.caption("Component score details are unavailable for this historical record.")
        _render_scoring_explanations(scoring_explanations)

    matched_column, missing_column = st.columns(2)
    with matched_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Matched requirements</h3><p>Skills and keywords recorded as matches.</p></div>", unsafe_allow_html=True)
            _render_requirement_group("Matched skills", analysis.get("matched_skills"), "No matched skills were recorded.")
            _render_requirement_group("Matched keywords", analysis.get("matched_keywords"), "No matched keywords were recorded.")
    with missing_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Missing requirements</h3><p>Skills and keywords recorded as gaps.</p></div>", unsafe_allow_html=True)
            _render_requirement_group("Missing skills", analysis.get("missing_skills"), "No missing skills were recorded.", "missing")
            _render_requirement_group("Missing keywords", analysis.get("missing_keywords"), "No missing keywords were recorded.", "missing")

    evidence_column, improvement_column = st.columns(2)
    with evidence_column:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><h3>Resume evidence</h3><p>Persisted semantic evidence from the resume.</p></div>", unsafe_allow_html=True)
            evidence = _list_value(analysis.get("relevant_resume_evidence"))
            if not evidence:
                st.caption("No resume evidence was recorded for this analysis.")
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
            st.markdown("<div class='card-heading'><h3>Improvement areas</h3><p>Persisted component gaps and missing requirements.</p></div>", unsafe_allow_html=True)
            areas = _list_value(analysis.get("areas_needing_improvement"))
            if not areas:
                st.caption("No improvement areas were recorded for this analysis.")
            for area in areas:
                if not isinstance(area, dict):
                    st.write(f"- {area}")
                    continue
                component = str(area.get("component", "Component")).replace("_", " ").title()
                st.markdown(f"**{component}**")
                missing = _list_value(area.get("missing_requirements"))
                if missing:
                    _render_requirement_chips(missing, "missing", "improvement-requirements")
                else:
                    st.caption("No specific missing requirements were recorded.")

    feedback = record.get("feedback")
    if feedback is not None and feedback != "" and feedback != {} and feedback != []:
        with st.container(border=True):
            render_feedback(feedback)


def render_history(client: ApiClient) -> None:
    if not _is_authenticated():
        st.markdown("<div class='dashboard-header'><span>RESUME LIBRARY</span><h1>Analysis History</h1><p>Review saved resume evaluations, scores, and detailed results.</p></div>", unsafe_allow_html=True)
        st.info("Sign in to access your saved analysis history."); return

    if "selected_analysis" in st.session_state:
        if st.button("← Back to History", key="history_back", width="content"):
            st.session_state.pop("selected_analysis", None)
            st.rerun()
        selected = st.session_state.get("selected_analysis")
        if isinstance(selected, dict) and selected:
            _render_history_details(selected)
        else:
            st.warning("This saved analysis is unavailable or could not be loaded.")
        return

    st.markdown("<div class='dashboard-header'><span>RESUME LIBRARY</span><h1>Analysis History</h1><p>Review saved resume evaluations, scores, and detailed results.</p></div>", unsafe_allow_html=True)
    offset = st.session_state.get("history_offset", 0)
    try:
        payload = client.history(_token(), limit=10, offset=offset)
        raw_rows = payload.get("analyses", []) if isinstance(payload, dict) else []
        rows = raw_rows if isinstance(raw_rows, list) else []
    except ApiError as exc: st.error(_friendly_api_error(exc)); return
    if not rows:
        with st.container(border=True):
            st.markdown("<div class='history-empty'><b>No saved analyses on this page</b><span>Analyze a resume to create a saved result and start building your history.</span></div>", unsafe_allow_html=True)
            if st.button("Analyze Resume", type="primary", key="history_empty_analyze"):
                _set_page("Analyze Resume")
    else:
        st.caption(f"Showing {len(rows)} saved {'analysis' if len(rows) == 1 else 'analyses'}")
    for index, raw_row in enumerate(rows):
        row = raw_row if isinstance(raw_row, dict) else {}
        analysis_id = row.get("id")
        record_key = str(analysis_id) if analysis_id else f"record-{offset + index}"
        with st.container(border=True):
            st.markdown("<span class='history-card-marker'></span>", unsafe_allow_html=True)
            st.markdown(_history_record_html(row), unsafe_allow_html=True)
            action_spacer, view_action, delete_action = st.columns((3.5, 1.25, 1), vertical_alignment="center")
            action_spacer.markdown("<span class='history-actions-marker'></span>", unsafe_allow_html=True)
            if view_action.button("View details", key=f"open-{record_key}", width="stretch", disabled=not bool(analysis_id)):
                try:
                    selected = client.get_analysis(analysis_id, _token())
                    if isinstance(selected, dict) and selected:
                        st.session_state.selected_analysis = selected
                        st.rerun()
                    else:
                        st.error("This saved analysis is unavailable or could not be loaded.")
                except ApiError as exc:
                    st.error(_friendly_api_error(exc))
            if delete_action.button("Delete", key=f"delete-{record_key}", width="stretch", disabled=not bool(analysis_id)):
                st.session_state.confirm_delete = analysis_id
            if analysis_id and st.session_state.get("confirm_delete") == analysis_id:
                st.warning("Delete this saved analysis? This cannot be undone.")
                confirm_spacer, yes, no = st.columns((3.5, 1.25, 1))
                confirm_spacer.write("")
                if yes.button("Confirm delete", key=f"confirm-{record_key}", width="stretch"):
                    try:
                        client.delete_analysis(analysis_id, _token())
                        st.session_state.pop("confirm_delete", None)
                        st.session_state.pop("selected_analysis", None)
                        st.rerun()
                    except ApiError as exc:
                        st.error(_friendly_api_error(exc))
                if no.button("Cancel", key=f"cancel-{record_key}", width="stretch"):
                    st.session_state.pop("confirm_delete", None)
                    st.rerun()
    pagination_start, previous, next_page, pagination_end = st.columns((2, 1, 1, 2))
    pagination_start.markdown("<span class='history-pagination-marker'></span>", unsafe_allow_html=True)
    pagination_end.write("")
    if previous.button("Previous", width="stretch", disabled=offset == 0): st.session_state.history_offset = max(0, offset - 10); st.rerun()
    if next_page.button("Next", width="stretch", disabled=len(rows) < 10): st.session_state.history_offset = offset + 10; st.rerun()
