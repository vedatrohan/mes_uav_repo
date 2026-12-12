"""Notice at the top of the page listing every assumed value and data problem in effect."""
import streamlit as st


def render(slot, assumptions, stage3_assumptions, data_notes):
    """Fills the container created under the page title. Called last, once every section has reported."""
    all_assumptions = list(assumptions) + list(stage3_assumptions)
    errors = [msg for level, msg in data_notes if level == "error"]
    warnings = [msg for level, msg in data_notes if level == "warning"]

    with slot:
        if all_assumptions:
            st.error(
                "**Some results below use assumed values instead of your data:**\n\n"
                + "\n".join(f"- {a}" for a in all_assumptions)
            )
        if errors:
            st.error("**Data problems:**\n\n" + "\n".join(f"- {m}" for m in errors))
        if warnings:
            st.warning("**Check your data:**\n\n" + "\n".join(f"- {m}" for m in warnings))
