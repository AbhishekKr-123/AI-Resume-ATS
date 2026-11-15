"""Reusable analysis-result UI primitives."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st


def list_value(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def render_requirement_chips(values: Any, tone: str = "matched", extra_class: str = "") -> None:
    items = list_value(values)
    classes = " ".join(value for value in ("requirement-list", extra_class) if value)
    chips = "".join(
        f'<span class="requirement-chip {tone}">{html.escape(str(item))}</span>'
        for item in items
    )
    st.markdown(f'<div class="{classes}">{chips}</div>', unsafe_allow_html=True)


def render_requirement_group(title: str, values: Any, empty_message: str, tone: str = "matched") -> None:
    items = list_value(values)
    st.markdown(f'<div class="requirement-group-title">{html.escape(title)}</div>', unsafe_allow_html=True)
    if not items:
        st.caption(empty_message)
        return
    render_requirement_chips(items, tone)


def render_scoring_explanations(explanations: list[tuple[str, str]]) -> None:
    if not explanations:
        return
    with st.expander("How scoring works", expanded=False):
        st.markdown("<span class='scoring-methodology-marker'></span>", unsafe_allow_html=True)
        for label, explanation in explanations:
            st.markdown(f"**{html.escape(label)}**")
            st.caption(explanation)
