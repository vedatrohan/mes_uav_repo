"""Stage 2: master P/W vs W/S constraint analysis (calculations in uav.engine.constraint_analysis)."""
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from uav.design import segment_definitions
from uav.engine import constraint_analysis, turn_cases
from uav.tooltips import TIPS

CURVE_COLORS = {"Cruise": "crimson", "Climb": "royalblue", "Turn": "purple", "Takeoff Ground Run": "forestgreen"}


def render(
    rho,
    v_cruise,
    v_climb,
    v_to,
    k_to,
    v_stall,
    climb_rate,
    cl_max_est,
    g,
    cd0_active,
    velocity_dict,
    s_g,
    cd_to,
    cl_to,
    runway_friction,
    eta_motor_esc,
    target_mtow,
):
    st.header("2. Master Constraint Analysis (Power-to-Weight)")

    col_ar, col_plot = st.columns([1, 2])

    with col_ar:
        ar = st.slider("Aspect Ratio (AR)", 4.0, 12.0, step=0.5, key="ar", help=TIPS["ar"])
        max_ws_plot = st.number_input("Plot Max W/S (kg/m^2)", step=1.0, key="max_ws_plot", help=TIPS["max_ws_plot"])
        max_pw_plot = st.number_input("Plot Max P/W (W/kg)", step=25.0, key="max_pw_plot", help=TIPS["max_pw_plot"])

        inputs = {
            "rho": rho, "g": g, "v_cruise": v_cruise, "v_climb": v_climb, "v_stall": v_stall, "k_to": k_to,
            "cd0_active": cd0_active, "cl_max_est": cl_max_est, "eta_motor_esc": eta_motor_esc, "ar": ar,
            "climb_rate": climb_rate, "s_g": s_g, "cd_to": cd_to, "cl_to": cl_to, "runway_friction": runway_friction,
            "target_mtow": target_mtow,
        }
        eta = {k: st.session_state.get(k, d) for k, d in (("eta_cruise", 0.72), ("eta_climb", 0.65), ("eta_to", 0.50))}
        res = constraint_analysis(inputs, eta, turn_cases(segment_definitions(), velocity_dict))
        e0, k_factor = res["e0"], res["k"]
        st.caption(f"Oswald Efficiency ($e_0$): **{e0:.3f}** | Induced Drag Factor ($k$): **{k_factor:.4f}**")

        turn = res["turn"]
        if turn is not None:
            st.caption(
                f"Turn sizing: **{turn['name']}** segment, {turn['bank']:.0f}° bank (n = {turn['n']:.2f}) at "
                f"{turn['V']:.1f} m/s, the hardest of {res['n_turns']} banked segment(s)."
            )
        else:
            st.caption("Turn sizing: no segment in the mission spends time banked, so there is no turn constraint.")

        st.metric("Optimal Wing Loading (W/S)", f"{res['ws_kgm2']:.2f} kg/m^2")
        st.metric("Governing Sizing Phase", res["governing"])
        st.metric("Minimum Electrical P/W", f"{res['pw_design']:.1f} W/kg")
        st.metric("Required Electrical Power", f"{res['power_w']:.1f} W")
        st.metric("Required Wing Area (S)", f"{res['s_req']:.3f} m^2")

    with col_plot:
        ws_pa_range = np.linspace(1.0, max_ws_plot * g, 300)
        ws_kgm2_range = ws_pa_range / g
        curves = res["curves"](ws_pa_range)
        opt_ws, opt_pw = res["ws_kgm2"], res["pw_design"]

        fig_pw, ax = plt.subplots(figsize=(7, 4.5), dpi=100)
        for name in ("Cruise", "Climb", "Turn", "Takeoff Ground Run"):
            if name in curves:
                label = f"Turn ({turn['name']}, {turn['bank']:.0f}°)" if name == "Turn" else name.replace(" Ground Run", "")
                ax.plot(ws_kgm2_range, curves[name], label=label, color=CURVE_COLORS[name])
        ax.axvline(x=opt_ws, label="Stall Limit", color="black", linestyle="--", lw=1.5)
        ax.plot(opt_ws, opt_pw, "ro", markersize=8, label=f"Design Point ({opt_ws:.2f}, {opt_pw:.1f})")

        upper_pw = np.maximum.reduce(list(curves.values()))
        feasible_mask = ws_kgm2_range <= opt_ws
        ax.fill_between(ws_kgm2_range[feasible_mask], upper_pw[feasible_mask], max_pw_plot, color="lightgray", alpha=0.4)

        ax.set_xlim(0, max_ws_plot)
        ax.set_ylim(0, max_pw_plot)
        ax.set_xlabel("Wing Loading W/S (kg/m^2)")
        ax.set_ylabel("Electrical Power Loading P/W (W/kg)")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend(loc="upper right", fontsize=8.0)
        st.pyplot(fig_pw)
        plt.close(fig_pw)
    return dict(
        ar=ar,
        e0=e0,
        k_factor=k_factor,
        s_req=res["s_req"],
    )
