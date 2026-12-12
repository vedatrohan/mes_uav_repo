"""Stage 2: master P/W vs W/S constraint analysis."""
import math

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from uav.segments import banked_turn_cases
from uav.tooltips import TIPS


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

    eta_cruise = st.session_state.get("eta_cruise", 0.72)
    eta_climb = st.session_state.get("eta_climb", 0.65)
    eta_to = st.session_state.get("eta_to", 0.50)

    col_ar, col_plot = st.columns([1, 2])

    with col_ar:
        ar = st.slider("Aspect Ratio (AR)", 4.0, 12.0, step=0.5, key="ar", help=TIPS["ar"])
        # Raymer straight-wing Oswald efficiency, limited to 0.85
        e0 = float(np.clip(1.78 * (1.0 - 0.045 * (ar**0.68)) - 0.64, 0.1, 0.85))
        k_factor = 1.0 / (math.pi * ar * e0)
        st.caption(f"Oswald Efficiency ($e_0$): **{e0:.3f}** | Induced Drag Factor ($k$): **{k_factor:.4f}**")

        max_ws_plot = st.number_input("Plot Max W/S (kg/m^2)", step=1.0, key="max_ws_plot", help=TIPS["max_ws_plot"])
        max_pw_plot = st.number_input("Plot Max P/W (W/kg)", step=25.0, key="max_pw_plot", help=TIPS["max_pw_plot"])

        q_cruise = 0.5 * rho * (v_cruise**2)
        q_climb = 0.5 * rho * (v_climb**2)
        v_to_avg = v_to / math.sqrt(2)
        q_to_avg = 0.5 * rho * (v_to_avg**2)
        q_stall = 0.5 * rho * (v_stall**2)

        ws_crit_pa = q_stall * cl_max_est
        opt_ws_kgm2 = ws_crit_pa / g

        sin_gamma_cl = np.clip(climb_rate / v_climb, 0.0, 0.95)
        cos_gamma_cl = math.sqrt(1.0 - sin_gamma_cl**2)

        tw_cruise = (q_cruise * cd0_active / ws_crit_pa) + (k_factor * ws_crit_pa / q_cruise)
        tw_climb = (
            sin_gamma_cl
            + (q_climb * cd0_active / ws_crit_pa)
            + (k_factor * (cos_gamma_cl**2) * ws_crit_pa / q_climb)
        )
        tw_to = (
            ((v_to**2) / (2 * g * s_g))
            + (q_to_avg * cd_to / ws_crit_pa)
            + runway_friction * max(0.0, 1.0 - (q_to_avg * cl_to / ws_crit_pa))
        )

        pw_crit = {
            "Cruise": (tw_cruise * g * v_cruise) / (eta_cruise * eta_motor_esc),
            "Climb": (tw_climb * g * v_climb) / (eta_climb * eta_motor_esc),
            "Takeoff Ground Run": (tw_to * g * v_to_avg) / (eta_to * eta_motor_esc),
        }

        # Turn constraint: every banked mission segment as a level turn at its own speed and bank angle.
        def turn_pw(case, ws):
            q_t = 0.5 * rho * case["V"] ** 2
            tw = q_t * ((cd0_active / ws) + ws * k_factor * ((case["n"] / q_t) ** 2))
            return (tw * g * case["V"]) / (eta_cruise * eta_motor_esc)

        turn_cases = banked_turn_cases(velocity_dict)
        turn_case = max(turn_cases, key=lambda c: turn_pw(c, ws_crit_pa)) if turn_cases else None
        if turn_case is not None:
            pw_crit["Turn"] = turn_pw(turn_case, ws_crit_pa)
            st.caption(
                f"Turn sizing: **{turn_case['name']}** segment, {turn_case['bank']:.0f}° bank "
                f"(n = {turn_case['n']:.2f}) at {turn_case['V']:.1f} m/s, the hardest of "
                f"{len(turn_cases)} banked segment(s)."
            )
        else:
            st.caption("Turn sizing: no segment in the mission spends time banked, so there is no turn constraint.")

        governing_phase = max(pw_crit, key=pw_crit.get)
        opt_pw = pw_crit[governing_phase]
        s_req = target_mtow / opt_ws_kgm2
        total_power_req_w = target_mtow * opt_pw

        st.metric("Optimal Wing Loading (W/S)", f"{opt_ws_kgm2:.2f} kg/m^2")
        st.metric("Governing Sizing Phase", governing_phase)
        st.metric("Minimum Electrical P/W", f"{opt_pw:.1f} W/kg")
        st.metric("Required Electrical Power", f"{total_power_req_w:.1f} W")
        st.metric("Required Wing Area (S)", f"{s_req:.3f} m^2")

    with col_plot:
        ws_pa_range = np.linspace(1.0, max_ws_plot * g, 300)
        ws_kgm2_range = ws_pa_range / g

        tw_c = (q_cruise * cd0_active / ws_pa_range) + (k_factor * ws_pa_range / q_cruise)
        tw_cl = (
            sin_gamma_cl
            + (q_climb * cd0_active / ws_pa_range)
            + (k_factor * (cos_gamma_cl**2) * ws_pa_range / q_climb)
        )
        # Liftoff speed rises with wing loading: V_to = k_to * V_stall(W/S).
        v_to_curve = k_to * np.sqrt(2.0 * ws_pa_range / (rho * cl_max_est))
        v_to_avg_curve = v_to_curve / math.sqrt(2)
        q_to_avg_curve = 0.5 * rho * (v_to_avg_curve**2)
        tw_to_curve = (
            ((v_to_curve**2) / (2 * g * s_g))
            + (q_to_avg_curve * cd_to / ws_pa_range)
            + runway_friction * np.maximum(0.0, 1.0 - (q_to_avg_curve * cl_to / ws_pa_range))
        )

        pw_c = (tw_c * g * v_cruise) / (eta_cruise * eta_motor_esc)
        pw_cl = (tw_cl * g * v_climb) / (eta_climb * eta_motor_esc)
        curves = [pw_c, pw_cl]
        pw_to_curve = (tw_to_curve * g * v_to_avg_curve) / (eta_to * eta_motor_esc)

        fig_pw, ax = plt.subplots(figsize=(7, 4.5), dpi=100)
        ax.plot(ws_kgm2_range, pw_c, label="Cruise", color="crimson")
        ax.plot(ws_kgm2_range, pw_cl, label="Climb", color="royalblue")
        if turn_case is not None:
            pw_t = turn_pw(turn_case, ws_pa_range)
            curves.append(pw_t)
            ax.plot(ws_kgm2_range, pw_t, label=f"Turn ({turn_case['name']}, {turn_case['bank']:.0f}°)",
                    color="purple")
        ax.plot(ws_kgm2_range, pw_to_curve, label="Takeoff", color="forestgreen")
        ax.axvline(x=opt_ws_kgm2, label="Stall Limit", color="black", linestyle="--", lw=1.5)
        ax.plot(
            opt_ws_kgm2,
            opt_pw,
            "ro",
            markersize=8,
            label=f"Design Point ({opt_ws_kgm2:.2f}, {opt_pw:.1f})",
        )

        upper_pw = np.maximum.reduce(curves + [pw_to_curve])
        feasible_mask = ws_kgm2_range <= opt_ws_kgm2
        ax.fill_between(
            ws_kgm2_range[feasible_mask],
            upper_pw[feasible_mask],
            max_pw_plot,
            color="lightgray",
            alpha=0.4,
        )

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
        s_req=s_req,
    )
