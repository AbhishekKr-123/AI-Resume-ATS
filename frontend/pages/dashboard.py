"""Dashboard page."""

from __future__ import annotations

import html

import streamlit as st

from frontend.api_client import ApiClient, ApiError
from frontend.components.score_display import score_band
from frontend.services.analysis_service import friendly_api_error as _friendly_api_error
from frontend.services.history_service import dashboard_history as _dashboard_history, dashboard_metrics as _dashboard_metrics
from frontend.utils.formatters import analysis_date as _analysis_date, latest_breakdown as _latest_breakdown, score_chart_data as _score_chart_data
from frontend.utils.navigation import set_page as _set_page
from frontend.utils.session_state import is_authenticated as _is_authenticated, session_display_name as _session_display_name, token as _token

def render_dashboard(client: ApiClient) -> None:
    display_name = _session_display_name() if _is_authenticated() else None
    greeting = f"Welcome back, {html.escape(display_name)}" if display_name else "Welcome back" if _is_authenticated() else "Welcome to your workspace"
    header_copy, header_action = st.columns((4, 1), vertical_alignment="center")
    with header_copy:
        st.markdown(
            f"<div class='dashboard-header'><span>RESUME INTELLIGENCE</span><h1>{greeting}</h1>"
            "<p>Track your resume performance and improve every application.</p></div>",
            unsafe_allow_html=True,
        )
    with header_action:
        if st.button("＋ Analyze New Resume", type="primary", width="stretch", key="dashboard_analyze_header"):
            _set_page("Analyze Resume")
    if not _is_authenticated():
        with st.container(border=True):
            st.markdown("### Your dashboard is ready")
            st.caption("Guest mode supports stateless analysis. Sign in to save your work and access score history.")
            if st.button("Analyze a Resume", type="primary", key="guest_dashboard_analyze"): _set_page("Analyze Resume")
        return
    try: rows = _dashboard_history(client, _token())
    except ApiError as exc: st.error(_friendly_api_error(exc)); return
    metrics = _dashboard_metrics(rows)
    cards = st.columns(4)
    cards[0].metric("Resumes analyzed", str(metrics["count"]), help="Saved analyses in your history")
    cards[1].metric("Average ATS score", f"{metrics['average']:.1f}" if metrics["average"] is not None else "—")
    cards[2].metric("Latest ATS score", f"{metrics['latest']:.1f}" if metrics["latest"] is not None else "—")
    cards[3].metric("Best score", f"{metrics['best']:.1f}" if metrics["best"] is not None else "—")

    performance, breakdown_card = st.columns((1.65, 1), gap="large")
    with performance:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><div><h3>Score performance</h3><p>Your ATS score trend over time</p></div></div>", unsafe_allow_html=True)
            chart_data = _score_chart_data(rows)
            if chart_data:
                st.vega_lite_chart(
                    chart_data,
                    {"height": 265, "mark": {"type": "line", "color": "#2563eb", "strokeWidth": 3, "point": {"filled": True, "fill": "#ffffff", "stroke": "#2563eb", "strokeWidth": 2, "size": 80}}, "encoding": {"x": {"field": "created_at", "type": "temporal", "title": None, "axis": {"format": "%b %d", "labelAngle": 0, "labelColor": "#64748b", "domain": False, "ticks": False}}, "y": {"field": "overall_score", "type": "quantitative", "title": None, "scale": {"domain": [0, 100]}, "axis": {"gridColor": "#e2e8f0", "labelColor": "#64748b", "domain": False, "ticks": False}}, "tooltip": [{"field": "filename", "title": "Resume"}, {"field": "overall_score", "title": "ATS score", "format": ".1f"}, {"field": "created_at", "type": "temporal", "title": "Date", "format": "%b %d, %Y"}]}, "config": {"view": {"stroke": None}, "background": "transparent"}},
                    width="stretch",
                )
                if len(chart_data) == 1:
                    st.caption("Add another analysis to see a connected performance trend.")
            else:
                st.markdown("<div class='dashboard-empty'><b>No score history yet</b><span>Analyze a resume to start tracking performance.</span></div>", unsafe_allow_html=True)

    with breakdown_card:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><div><h3>Score breakdown</h3><p>Your latest analysis</p></div></div>", unsafe_allow_html=True)
            breakdown = _latest_breakdown(rows)
            if breakdown:
                for label, score in breakdown:
                    st.markdown(f"<div class='score-row'><div><span>{label}</span><b>{score:.0f}</b></div><div class='score-track'><i style='width:{score:.2f}%'></i></div></div>", unsafe_allow_html=True)
            else:
                st.markdown("<div class='dashboard-empty compact'><b>No breakdown available</b><span>Your latest component scores will appear here.</span></div>", unsafe_allow_html=True)

    recent_card, actions_card = st.columns((1.65, 1), gap="large")
    with recent_card:
        with st.container(border=True):
            recent_heading, recent_link = st.columns((4, 1), vertical_alignment="center")
            recent_heading.markdown("<div class='card-heading'><div><h3>Recent analyses</h3><p>Your latest resume evaluations</p></div></div>", unsafe_allow_html=True)
            if recent_link.button("View all →", key="dashboard_view_all", width="stretch"): _set_page("Analysis History")
            if not rows:
                st.markdown("<div class='dashboard-empty compact'><b>No analyses yet</b><span>Your saved resume analyses will appear here.</span></div>", unsafe_allow_html=True)
            for index, row in enumerate(rows[:5]):
                name, score_col, status_col, date_col, action_col = st.columns((3.2, 1, 1.35, 1.6, .7), vertical_alignment="center")
                name.write(row.get("filename") or "Untitled resume")
                score = float(row.get("overall_score", 0))
                score_col.markdown(f"**{score:.1f}**")
                band = score_band(score)
                status_col.markdown(f"<span class='score-badge {band.lower().replace(' ', '-')}'>{band}</span>", unsafe_allow_html=True)
                date_col.caption(_analysis_date(row.get("created_at")))
                if action_col.button("View", key=f"dashboard-view-{row.get('id', index)}", disabled=not bool(row.get("id"))):
                    try:
                        st.session_state.selected_analysis = client.get_analysis(row["id"], _token())
                        _set_page("Analysis History")
                    except ApiError as exc:
                        st.error(_friendly_api_error(exc))
                if index < min(len(rows), 5) - 1: st.markdown("<div class='row-divider'></div>", unsafe_allow_html=True)

    with actions_card:
        with st.container(border=True):
            st.markdown("<div class='card-heading'><div><h3>Quick actions</h3><p>Continue your workflow</p></div></div>", unsafe_allow_html=True)
            if st.button("＋  Analyze a Resume", type="primary", width="stretch", key="dashboard_quick_analyze"): _set_page("Analyze Resume")
            if st.button("↗  View History", width="stretch", key="dashboard_quick_history"): _set_page("Analysis History")
            if st.button("○  Update Profile", width="stretch", key="dashboard_quick_profile"): _set_page("Profile")
