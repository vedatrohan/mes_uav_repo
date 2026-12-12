"""Live-sheet sync button, page title and the Stage 2 motor/ESC efficiency estimate."""
import streamlit as st

from uav.tooltips import TIPS


def render(use_live_sheet, live_mtow_kg, live_payload_kg):
    # Syncing is optional so manual MTOW/payload edits are not overwritten on every rerun.
    if use_live_sheet:
        if st.sidebar.button("Sync Target MTOW & Payload with Live Sheet", help=TIPS["sync_mtow"]):
            st.session_state["target_mtow"] = float(live_mtow_kg)
            st.session_state["payload_mass_kg"] = float(live_payload_kg)

    st.title("MES İHA Konsept Tasarım Aracı")

    eta_motor_esc = st.sidebar.slider(
        "Motor & ESC Efficiency (Stage 2 estimate)",
        0.70,
        0.95,
        step=0.01,
        key="eta_motor_esc",
        help=TIPS["eta_motor_esc"],
    )

    return dict(
        eta_motor_esc=eta_motor_esc,
    )
