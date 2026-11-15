"""Resume analysis page."""

from __future__ import annotations

import html

import streamlit as st

from frontend.api_client import ApiClient, ApiError
from frontend.components.analysis_cards import render_analyze_result as _render_analyze_result
from frontend.config import FrontendSettings
from frontend.services.analysis_service import friendly_api_error as _friendly_api_error
from frontend.utils.session_state import token as _token
from frontend.utils.validators import upload_limit_mib as _upload_limit_mib, validate_upload as _validate_upload

def render_analyze(settings: FrontendSettings, client: ApiClient) -> None:
    st.markdown("<div class='dashboard-header'><span>RESUME ANALYSIS</span><h1>Analyze Resume</h1><p>Understand how your resume aligns with a job description and identify areas for improvement.</p></div>", unsafe_allow_html=True)
    nonce = st.session_state.get("upload_nonce", 0)
    upload_limit_mib = _upload_limit_mib(settings.max_upload_bytes)
    input_left, input_right = st.columns(2, gap="large")
    with input_left:
        with st.container(border=True):
            st.markdown("<div class='analysis-input-marker card-heading'><h3>Upload your resume</h3><p>Select the document you want to compare with this role.</p></div>", unsafe_allow_html=True)
            upload = st.file_uploader("Resume document", type=["pdf", "docx"], key=f"resume_upload_{nonce}", help=f"PDF or DOCX, up to {upload_limit_mib} MiB", max_upload_size=upload_limit_mib, label_visibility="collapsed")
            st.caption(f"PDF or DOCX · Maximum {upload_limit_mib} MiB per file")
            if upload is None:
                st.markdown("<div class='upload-empty'><b>No resume selected</b><span>Drag and drop a file above or use Browse files.</span></div>", unsafe_allow_html=True)
            else:
                st.markdown("<span class='upload-selected-marker'></span>", unsafe_allow_html=True)
                file_col, remove_col = st.columns((3, 1), vertical_alignment="center")
                file_col.markdown(f'<div class="selected-file"><b>{html.escape(upload.name)}</b><span>{upload.size / 1024:.1f} KiB · Ready to analyze</span></div>', unsafe_allow_html=True)
                if remove_col.button("Remove", width="stretch"):
                    st.session_state.upload_nonce = nonce + 1
                    st.rerun()
    with input_right:
        with st.container(border=True):
            st.markdown("<div class='analysis-input-marker card-heading'><h3>Job description</h3><p>Paste the responsibilities, skills, and experience expected for the role.</p></div>", unsafe_allow_html=True)
            job_description = st.text_area("Job description", key="job_description", height=255, max_chars=20_000, placeholder="Paste the role requirements, responsibilities, and preferred qualifications.", label_visibility="collapsed")
            st.caption(f"Required · {len(job_description):,} / 20,000 characters")

    action_marker, analyze_col, feedback_col, action_end = st.columns((1, 1.6, 1.6, 1))
    action_marker.markdown("<span class='analysis-action-marker'></span>", unsafe_allow_html=True)
    action_end.markdown("<span class='analysis-action-end-marker'></span>", unsafe_allow_html=True)
    busy = st.session_state.get("analysis_busy", False)
    has_required_inputs = upload is not None and bool(job_description.strip())
    analyze_clicked = analyze_col.button("Analyze Resume", type="primary", width="stretch", disabled=busy or not has_required_inputs)
    feedback_clicked = feedback_col.button("Generate AI feedback", width="stretch", disabled=busy or not has_required_inputs, help="Runs the same ATS analysis plus optional AI feedback.")
    if busy:
        st.info("Analysis is in progress. Please keep this page open.")
    elif not has_required_inputs:
        st.caption("Select a resume and enter a job description to enable analysis.")
    if analyze_clicked or feedback_clicked:
        validation = _validate_upload(upload, job_description, settings.max_upload_bytes)
        if validation: st.error(validation)
        else:
            st.session_state.analysis_busy = True
            try:
                with st.spinner("Analyzing resume alignment..."):
                    result = client.feedback(upload.getvalue(), upload.name, job_description, _token()) if feedback_clicked else client.analyze(upload.getvalue(), upload.name, job_description, _token())
                st.session_state.latest_result = result
                st.success("Analysis complete and saved to your history." if result.get("analysis_id") else "Analysis complete.")
            except ApiError as exc:
                st.error(_friendly_api_error(exc))
            finally: st.session_state.analysis_busy = False
    result = st.session_state.get("latest_result")
    if result:
        _render_analyze_result(result)
