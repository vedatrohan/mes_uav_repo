"""Renders the per-segment check lines inside the segment boxes of Stage 1.3."""
import streamlit as st

_BADGE = {"pass": ":green[**PASS**]", "warn": ":orange[**WARN**]", "fail": ":red[**FAIL**]"}


def render_checks(slot, checks, title=None):
    """checks: list of (level, text), level is 'pass', 'warn' or 'fail'."""
    if slot is None or not checks:
        return
    lines = [f"{_BADGE[level]} {text}" for level, text in checks]
    with slot:
        if title:
            st.markdown(f"**{title}**")
        st.markdown("  \n".join(lines))
