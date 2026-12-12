"""Competition requirements (RBS): PASS/FAIL table for both tasks."""
import pandas as pd
import streamlit as st

from uav.design import current_design
from uav.engine import evaluate
from uav.rules import COMPETITION, check_requirements, evaluate_task1
from uav.tooltips import TIPS

_COLORS = {"PASS": "#1b7a3a", "WARN": "#b26a00", "FAIL": "#b3261e"}


def run_analysis(ctx):
    """Evaluates both tasks for the current design; the result is reused by the tools further down."""
    design = current_design(ctx)
    task2 = evaluate(design)
    task1 = evaluate_task1(design)
    sheet_mtow = ctx["live_mtow_kg"] if ctx.get("use_live_sheet") else None
    rows = check_requirements(design, task2, task1, sheet_mtow)
    return {"design": design, "task2": task2, "task1": task1, "rows": rows}


def segment_table(res):
    rows = []
    for p, op, rec, checks in zip(res["physics"], res["ops"], res["energy"]["records"], res["checks"]):
        worst = "FAIL" if any(l == "fail" for l, _ in checks) else ("WARN" if any(l == "warn" for l, _ in checks) else "PASS")
        rows.append({"Segment": p["name"], "Time (s)": p["time_min"] * 60, "V (m/s)": p["V_op"],
                     "Thrust (N)": p["T_req"], "Current (A)": rec["Current Draw (A)"],
                     "SOC after (%)": rec["Ending SOC (%)"], "Checks": worst})
    return pd.DataFrame(rows)


def render(ctx):
    st.markdown("---")
    st.header("9. Competition Requirements (RBS)")
    st.caption(
        "Task 2 is the mission in the segment builder. Task 1 is built automatically: a figure-eight around poles "
        f"{COMPETITION['task1_pole_spacing_m']:.0f} m apart without payload, at V_cruise, filling the task time "
        "divided by the mission time FoS. Limits are in uav/rules.py."
    )
    c1, c2 = st.columns(2)
    c1.number_input("Task 1 Altitude (m)", min_value=5.0, max_value=500.0, step=5.0, key="t1_altitude",
                    help=TIPS["t1_altitude"])
    c2.number_input("Task 1 Turn Bank Angle (°)", min_value=5.0, max_value=70.0, step=5.0, key="t1_bank",
                    help=TIPS["t1_bank"])

    result = run_analysis(ctx)
    st.session_state["analysis_cache"] = result

    df = pd.DataFrame(result["rows"], columns=["Code", "Requirement", "This design", "Status"])
    passed = (df["Status"] == "PASS").sum()
    st.markdown(f"**{passed} of {len(df)} requirements pass.**")
    st.dataframe(
        df.style.map(lambda v: f"color: {_COLORS.get(v, 'inherit')}; font-weight: 600", subset=["Status"]),
        hide_index=True, use_container_width=True,
    )

    t1 = result["task1"]["task1"]
    with st.expander("Task 1 mission (built automatically)", expanded=False):
        st.caption(
            f"Turn radius {t1['radius']:.0f} m, lap {t1['lap_m']:.0f} m ({t1['turn_share'] * 100:.0f}% of it turning), "
            f"{t1['laps']:.1f} laps in {t1['laps_min']:.1f} min of a {t1['window_min']:.1f} min window."
        )
        st.dataframe(segment_table(result["task1"]).style.format(
            {"Time (s)": "{:.0f}", "V (m/s)": "{:.1f}", "Thrust (N)": "{:.2f}", "Current (A)": "{:.1f}",
             "SOC after (%)": "{:.1f}"}), hide_index=True, use_container_width=True)
        for p, checks in zip(result["task1"]["physics"], result["task1"]["checks"]):
            for level, text in checks:
                if level != "pass":
                    st.markdown(f"{':red[**FAIL**]' if level == 'fail' else ':orange[**WARN**]'} {p['name']}: {text}")
