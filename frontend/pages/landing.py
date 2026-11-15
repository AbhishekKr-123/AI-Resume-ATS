"""Public landing page and retained password-reset helpers."""

from __future__ import annotations

import html
from typing import Callable
from urllib.parse import urlencode

import streamlit as st

from frontend.auth import AuthError, SupabaseAuth
from frontend.config import FrontendSettings
from frontend.utils.assets import LANDING_ICONS, LOGO_PATH, asset_data_uri as _asset_data_uri, landing_icon_uri as _landing_icon_uri
from frontend.utils.validators import valid_email as _valid_email


def oauth_link_html(url: str) -> str:
    return f'<a class="oauth-button" href="{html.escape(url, quote=True)}" target="_self">Continue with Google</a>'


def _run_auth(action: Callable[[], None]) -> bool:
    try:
        with st.spinner("Contacting the authentication service..."):
            action()
        return True
    except AuthError as exc:
        st.error(str(exc))
        return False


def _show_reset_form() -> None:
    st.session_state.reset_form_visible = True


def _render_password_reset(auth: SupabaseAuth) -> None:
    st.button(
        "Forgot password?",
        key="forgot_password_button",
        type="tertiary",
        width="content",
        on_click=_show_reset_form,
    )
    if st.session_state.get("reset_form_visible", False):
        reset_email = st.text_input("Email for password reset", key="reset_email")
        if st.button("Send reset email", key="reset_password"):
            if not _valid_email(reset_email):
                st.error("Enter a valid email address.")
            elif _run_auth(lambda: auth.reset_password(reset_email.strip())):
                st.success("If an account exists for this email, a password reset message has been sent.")


def render_sign_in(settings: FrontendSettings) -> None:
    google_url = f"{settings.auth_public_url}/auth/google/start?{urlencode({'return_to': settings.oauth_redirect_url})}"
    google_href = html.escape(google_url, quote=True)
    logo_uri = _asset_data_uri(LOGO_PATH, "image/svg+xml")
    feature_icons = {name: _landing_icon_uri(name) for name in LANDING_ICONS}

    st.markdown(
        f"""
        <div class="landing-page" id="top">
          <header class="landing-header">
            <a class="landing-brand" href="#top">
              <img src="{logo_uri}" alt="AI Resume ATS logo" width="42" height="42"/>
              <span><b>AI Resume ATS</b><small>Resume Intelligence</small></span>
            </a>
            <nav aria-label="Public navigation">
              <a href="#features">Features</a>
              <a href="#how-it-works">How It Works</a>
              <a href="#resume-tips">Resume Tips</a>
            </nav>
            <a class="landing-google header-action" href="{google_href}" target="_self">Continue with Google</a>
          </header>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if settings.auth_configuration_error:
        st.error(settings.auth_configuration_error)
    if error := st.session_state.pop("oauth_error", None):
        st.error(error)

    st.markdown(
        f"""
        <main class="landing-page">
          <section class="landing-hero" aria-labelledby="landing-title">
            <div class="hero-copy">
              <span class="landing-eyebrow">RESUME INTELLIGENCE FOR EVERY APPLICATION</span>
              <h1 id="landing-title">Make Your Resume More ATS-Friendly</h1>
              <p>Analyze your resume against a job description, understand your ATS alignment, identify missing skills and keywords, and turn the results into focused improvements.</p>
              <a class="landing-google hero-action" href="{google_href}" target="_self">Continue with Google</a>
              <small>First time here? Google sign-in automatically creates your account when project signups are enabled.</small>
            </div>
            <div class="hero-score-card" aria-label="ATS scoring model summary">
              <div class="hero-card-heading"><span>ATS ALIGNMENT MODEL</span><b>Five-part scoring</b><small>PDF &amp; DOCX supported</small></div>
              <div class="hero-weight"><span>Semantic Similarity</span><b>35%</b><i style="--weight:35%"></i></div>
              <div class="hero-weight"><span>Technical Skills</span><b>25%</b><i style="--weight:25%"></i></div>
              <div class="hero-weight"><span>Keywords</span><b>15%</b><i style="--weight:15%"></i></div>
              <div class="hero-weight"><span>Experience Relevance</span><b>15%</b><i style="--weight:15%"></i></div>
              <div class="hero-weight"><span>Formatting Completeness</span><b>10%</b><i style="--weight:10%"></i></div>
            </div>
          </section>

          <section class="landing-section" id="features">
            <div class="landing-section-heading"><span>KEY FEATURES</span><h2>Practical insight for stronger applications</h2><p>Review alignment from multiple angles without changing the deterministic scoring methodology.</p></div>
            <div class="feature-grid">
              <article class="landing-card"><img src="{feature_icons['scoring']}" alt="" width="24" height="24"/><h3>Comprehensive ATS Scoring</h3><p>See an overall score plus the existing five weighted component scores.</p></article>
              <article class="landing-card"><img src="{feature_icons['semantic']}" alt="" width="24" height="24"/><h3>Semantic Resume Analysis</h3><p>Compare resume sections with the meaning and context of a target role.</p></article>
              <article class="landing-card"><img src="{feature_icons['matching']}" alt="" width="24" height="24"/><h3>Technical Skills and Keyword Matching</h3><p>Separate matched requirements from missing skills and keywords.</p></article>
              <article class="landing-card"><img src="{feature_icons['history']}" alt="" width="24" height="24"/><h3>Analysis History and Personalized Profile</h3><p>Return to saved analyses and keep your private developer profile current.</p></article>
            </div>
          </section>

          <section class="landing-section landing-muted" id="how-it-works">
            <div class="landing-section-heading"><span>HOW IT WORKS</span><h2>From resume to actionable review</h2></div>
            <ol class="workflow-grid">
              <li><b>1</b><div><h3>Sign in with Google</h3><p>Use one secure Google authentication flow.</p></div></li>
              <li><b>2</b><div><h3>Upload your resume</h3><p>Select a PDF or DOCX document.</p></div></li>
              <li><b>3</b><div><h3>Add the job description</h3><p>Provide the role requirements you want to compare.</p></div></li>
              <li><b>4</b><div><h3>Review your scores</h3><p>Inspect the overall ATS score and component breakdown.</p></div></li>
              <li><b>5</b><div><h3>Focus your improvements</h3><p>Review missing requirements, evidence, and improvement areas.</p></div></li>
            </ol>
          </section>

          <section class="landing-section scoring-info" id="scoring">
            <div class="landing-section-heading"><span>ATS SCORING</span><h2>A transparent five-component indicator</h2><p>The overall score combines the configured components and weights below.</p></div>
            <div class="scoring-grid">
              <article><b>35%</b><span>Semantic Similarity</span></article>
              <article><b>25%</b><span>Technical Skills</span></article>
              <article><b>15%</b><span>Keywords</span></article>
              <article><b>15%</b><span>Experience Relevance</span></article>
              <article><b>10%</b><span>Formatting Completeness</span></article>
            </div>
            <p class="score-disclaimer">The deterministic ATS score is an alignment indicator—not a hiring probability or a guarantee of selection.</p>
          </section>

          <section class="landing-section landing-muted" id="resume-tips">
            <div class="landing-section-heading"><span>RESUME RESOURCES</span><h2>ATS-friendly resume fundamentals</h2></div>
            <div class="tips-grid">
              <article class="tips-card dos"><h3>Do</h3><ul><li>Use standard section headings.</li><li>Include relevant job-description keywords.</li><li>Use clean, readable formatting.</li><li>List skills clearly.</li><li>Quantify achievements.</li><li>Use standard fonts.</li></ul></article>
              <article class="tips-card donts"><h3>Don't</h3><ul><li>Avoid complex tables and text boxes.</li><li>Avoid unusual fonts.</li><li>Avoid unnecessary graphics.</li><li>Don't keyword-stuff.</li><li>Avoid placing important information in headers or footers.</li></ul></article>
            </div>
          </section>

          <section class="landing-section privacy-section" id="privacy">
            <div class="landing-section-heading"><span>PRIVACY &amp; DATA HANDLING</span><h2>Clear boundaries around your data</h2></div>
            <div class="privacy-grid">
              <article><h3>Resume processing</h3><p>Your PDF or DOCX is sent to the application backend, validated, and processed in memory. Original documents, extracted text, and job-description text are not stored in analysis history.</p></article>
              <article><h3>Saved workspace data</h3><p>Supabase provides authentication and stores authenticated users' profile details, analysis scores, matched and missing requirements, filenames, and optional feedback under row-level security.</p></article>
              <article><h3>Optional AI feedback</h3><p>If you request AI feedback, derived analysis data—including scores, matched or missing requirements, and section-level findings—is sent to Groq. The original resume document is not sent to Groq.</p></article>
            </div>
          </section>
        </main>

        <footer class="landing-footer landing-page">
          <div class="landing-brand"><img src="{logo_uri}" alt="" width="38" height="38"/><span><b>AI Resume ATS</b><small>Resume intelligence for focused applications.</small></span></div>
          <p>Deterministic ATS alignment, requirement matching, and evidence-grounded guidance.</p>
        </footer>
        """,
        unsafe_allow_html=True,
    )
