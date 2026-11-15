"""Query-parameter navigation with unchanged session-state semantics."""

import streamlit as st

from frontend.constants import PAGES


def set_page(page: str) -> None:
    selected = page if page in PAGES else "Dashboard"
    st.session_state.current_page = selected
    if st.query_params.get("page") != selected:
        st.query_params["page"] = selected
    st.rerun()


def page_from_query() -> str:
    page = st.query_params.get("page")
    return page if page in PAGES else "Dashboard"
