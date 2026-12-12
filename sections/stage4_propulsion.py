"""Stage 4: per-segment thrust, propeller/motor operating points, segment checks and efficiency feedback."""
import math

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from sections.checks import render_checks
from uav.propulsion import calc_poly, find_operating_point
from uav.tooltips import TIPS

STALL_MARGIN_AIRBORNE = 1.2  # recommended minimum V / V_stall in flight
STALL_MARGIN_LIFTOFF = 1.1  # recommended minimum V_liftoff / V_stall
THROTTLE_WARN = 0.90
PROP_ETA_WARN = 0.85


def _isa_density(rho_field, alt_m):
    return rho_field * ((1.0 - 2.25577e-5 * alt_m) ** 4.2561) if alt_m > 0 else rho_field


def _segment_physics(seg, velocity_dict, rho, target_mtow, payload_mass_kg, g, v_to, s_g, s_req,
                     cd_to, cl_to, runway_friction, cd0_active, k_factor, cl_max_est):
    """Required thrust and flight condition of one segment."""
    sid = seg["id"]
    ss = st.session_state

    v_fwd_key = ss.get(f"seg_vfwd_{sid}", "V_cruise")
    V_fwd = abs(velocity_dict.get(v_fwd_key, 16.0))
    V_vert = velocity_dict.get(ss.get(f"seg_vvert_{sid}", "Zero"), 0.0)

    alt_start = float(ss.get(f"seg_alt_start_{sid}", 0.0))
    alt_end = float(ss.get(f"seg_alt_actual_{sid}", alt_start))
    alt_mid = 0.5 * (alt_start + alt_end)
    rho_alt = _isa_density(rho, alt_mid)

    is_loaded = bool(ss.get(f"seg_loaded_{sid}", seg.get("loaded", True)))
    mass = target_mtow if is_loaded else max(0.1, target_mtow - payload_mass_kg)
    W = mass * g

    out = {
        "id": sid, "name": ss.get(f"seg_name_{sid}", seg.get("name", "")), "V_vert": V_vert,
        "alt_start": alt_start, "alt_end": alt_end, "rho": rho_alt, "mass": mass,
        "ground": bool(ss.get(f"seg_ground_{sid}", seg.get("ground_roll", False))),
        "net_force": None, "climb_ratio": 0.0,
    }

    if out["ground"]:
        # V_to_avg is already V_liftoff / sqrt(2); any other speed is taken as the liftoff speed.
        if v_fwd_key == "V_to_avg":
            V_liftoff, V_op = v_to, V_fwd
        else:
            V_liftoff, V_op = V_fwd, V_fwd / math.sqrt(2.0)

        q_to = 0.5 * rho_alt * (max(V_op, 0.1) ** 2)
        accel_force = ((V_liftoff**2) / (2.0 * g * s_g)) * W
        drag_force = q_to * s_req * cd_to
        lift_to = q_to * s_req * cl_to
        fric_force = runway_friction * max(0.0, W - lift_to)
        T_req = accel_force + drag_force + fric_force

        out["V_liftoff"] = V_liftoff
        out["V_stall"] = math.sqrt(2.0 * W / (rho_alt * s_req * cl_max_est))
        out["n_max"] = 1.0
    else:
        V_op = max(V_fwd, 0.1)
        q = 0.5 * rho_alt * (V_op**2)

        out["climb_ratio"] = V_vert / V_op
        sin_gamma = np.clip(V_vert / V_op, -0.95, 0.95)
        cos_gamma = math.sqrt(1.0 - sin_gamma**2)

        bank_deg = float(ss.get(f"seg_bank_{sid}", seg.get("bank_angle", 0.0)))
        pct_bank = np.clip(float(ss.get(f"seg_pbank_{sid}", seg.get("pct_banked", 0.0))) / 100.0, 0.0, 1.0)
        n_bank = 1.0 / max(np.cos(np.radians(bank_deg)), 0.1)

        cl_level = (W * cos_gamma) / (q * s_req)
        cl_banked = (W * n_bank) / (q * s_req)

        cd_level = cd0_active + k_factor * (cl_level**2)
        cd_banked = cd0_active + k_factor * (cl_banked**2)
        cd_eff = (1.0 - pct_bank) * cd_level + pct_bank * cd_banked

        D = q * s_req * cd_eff
        out["net_force"] = D + W * sin_gamma
        T_req = max(0.0, out["net_force"])

        n_max = max(cos_gamma, n_bank if pct_bank > 0 else 0.0)
        out["n_max"] = n_max
        out["V_stall"] = math.sqrt(2.0 * W * n_max / (rho_alt * s_req * cl_max_est))

    out["V_op"] = V_op
    out["T_req"] = max(0.0, T_req)
    return out


def _segment_checks(p, op, T_req, active_max_amp, active_max_power, esc_max_current, prop_is_generic, is_last):
    checks = []
    sid = p["id"]

    # Thrust
    status = op["status"]
    if status == "idle":
        checks.append(("pass", "Thrust: none needed (gliding)."))
    elif status == "no_thrust":
        limit = f" (limited by the {esc_max_current:g} A ESC)" if op.get("esc_limited") else ""
        checks.append((
            "fail",
            f"Thrust: needs {T_req:.2f} N but the motor and propeller give at most {op['T_max']:.2f} N "
            f"at {p['V_op']:.1f} m/s{limit}.",
        ))
    else:
        level = "warn" if op["Throttle"] > THROTTLE_WARN else "pass"
        extra = " Little thrust margin left." if level == "warn" else ""
        if op.get("esc_limited"):
            extra += f" Maximum thrust is limited by the {esc_max_current:g} A ESC."
        checks.append((
            level,
            f"Thrust: {T_req:.2f} N of {op['T_max']:.2f} N available, throttle {op['Throttle'] * 100:.0f}%.{extra}",
        ))

    # Stall
    if p["ground"]:
        ratio = p["V_liftoff"] / p["V_stall"]
        text = f"Stall: liftoff at {p['V_liftoff']:.1f} m/s is {ratio:.2f} x stall speed ({p['V_stall']:.1f} m/s)."
        if ratio < 1.0:
            checks.append(("fail", text + " The wing cannot lift the aircraft at this speed."))
        elif ratio < STALL_MARGIN_LIFTOFF:
            checks.append(("warn", text + f" Liftoff is usually at least {STALL_MARGIN_LIFTOFF:.1f} x stall speed."))
        else:
            checks.append(("pass", text))
    else:
        ratio = p["V_op"] / p["V_stall"]
        text = (
            f"Stall: {p['V_op']:.1f} m/s is {ratio:.2f} x stall speed "
            f"({p['V_stall']:.1f} m/s at n = {p['n_max']:.2f}, {p['mass']:.2f} kg)."
        )
        if ratio < 1.0:
            checks.append(("fail", text + " The wing stalls in this segment."))
        elif ratio < STALL_MARGIN_AIRBORNE:
            checks.append(("warn", text + f" Keep at least {STALL_MARGIN_AIRBORNE:.1f} x stall speed in flight."))
        else:
            checks.append(("pass", text))

    # Motor limits
    if status == "ok":
        over = []
        if op["Motor Current"] > active_max_amp:
            over.append(f"current {op['Motor Current']:.1f} A > {active_max_amp:g} A")
        if op["Motor Power"] > active_max_power:
            over.append(f"power {op['Motor Power']:.0f} W > {active_max_power:g} W")
        if over:
            checks.append(("fail", "Motor limit: " + ", ".join(over) + "."))
        else:
            checks.append((
                "pass",
                f"Motor limit: {op['Motor Current']:.1f} A of {active_max_amp:g} A, "
                f"{op['Motor Power']:.0f} W of {active_max_power:g} W.",
            ))
        checks.append((
            "pass",
            f"ESC: {op['Motor Current']:.1f} A of {esc_max_current:g} A "
            f"({op['Motor Current'] / esc_max_current * 100:.0f}%).",
        ))

        # Propeller data
        eta = op["Prop Efficiency"]
        if eta > 1.0:
            checks.append(("fail", f"Propeller data: efficiency {eta:.2f} > 1 at J = {op['J']:.2f}. "
                                   "The CT/CP curve is not valid here."))
        elif eta > PROP_ETA_WARN:
            checks.append(("warn", f"Propeller data: efficiency {eta:.2f} at J = {op['J']:.2f} is unusually high. "
                                   "Check the CT/CP curve."))
        if prop_is_generic:
            checks.append(("warn", "Propeller data: generic curve in use, not a measured propeller."))

    # Climb / descent geometry
    if not p["ground"]:
        if abs(p["climb_ratio"]) > 0.95:
            checks.append(("fail", f"Flight path: vertical speed {p['V_vert']:.1f} m/s is too high for "
                                   f"{p['V_op']:.1f} m/s forward speed."))
        if p["net_force"] is not None and p["net_force"] < 0:
            checks.append((
                "warn",
                f"Descent: steeper than the glide path. The aircraft speeds up unless {-p['net_force']:.2f} N "
                "of extra drag (airbrakes, flaps) is available, or the descent rate is reduced.",
            ))

    # Altitude
    if p["ground"] and p["alt_start"] > 0.5:
        checks.append(("warn", f"Ground roll: this segment starts at {p['alt_start']:.1f} m, not on the ground."))
    issue = st.session_state.get(f"seg_alt_issue_{sid}", "")
    if issue:
        checks.append(("fail", "Altitude: " + issue))
    if float(st.session_state.get(f"seg_time_{sid}", 0.0)) <= 0.0:
        checks.append(("warn", "Duration: this segment has zero time."))
    if is_last and p["alt_end"] > 0.5:
        checks.append(("warn", f"Altitude: the mission ends at {p['alt_end']:.1f} m, not on the ground."))

    return checks


def render(
    velocity_dict,
    rho,
    target_mtow,
    payload_mass_kg,
    g,
    v_to,
    s_g,
    s_req,
    cd_to,
    cl_to,
    runway_friction,
    cd0_active,
    k_factor,
    cl_max_est,
    eta_motor_esc,
    eta_esc,
    esc_max_current,
    active_prop_dia_inch,
    v_batt_nominal,
    active_kv,
    active_ir_mohm,
    active_i0_a,
    active_max_power,
    active_max_amp,
    ct_coeffs,
    cp_coeffs,
    prop_is_generic,
    segment_check_slots,
):
    st.markdown("---")
    st.subheader("4. Propulsion & Mission Segment Analysis")

    D_m = active_prop_dia_inch * 0.0254
    segments = st.session_state.mission_segments

    physics = [
        _segment_physics(seg, velocity_dict, rho, target_mtow, payload_mass_kg, g, v_to, s_g, s_req,
                         cd_to, cl_to, runway_friction, cd0_active, k_factor, cl_max_est)
        for seg in segments
    ]

    st.info(
        "Aşağıdaki tablo her segment için ağırlık, irtifa, yatış yüzdesi ve tırmanma/alçalma açısına göre "
        "**Gereken İtkiyi (N)** dinamik olarak hesaplar. İtkiyi manuel ezmek (override) için tablodaki değere "
        "çift tıklayabilirsiniz."
    )

    df_segments = pd.DataFrame(
        {
            "Segment": [p["name"] for p in physics],
            "V_op (m/s)": [round(p["V_op"], 2) for p in physics],
            "Alt (m)": [f"{p['alt_start']:.0f} → {p['alt_end']:.0f}" for p in physics],
            "Mass (kg)": [round(p["mass"], 2) for p in physics],
            "Calc. Thrust (N)": [round(p["T_req"], 2) for p in physics],
        }
    )
    edited_df = st.data_editor(
        df_segments,
        column_config={
            "Calc. Thrust (N)": st.column_config.NumberColumn(
                "Required Thrust (N)", min_value=0.0, step=0.1, format="%.2f N", help=TIPS["thrust_override"]
            )
        },
        disabled=["Segment", "V_op (m/s)", "Alt (m)", "Mass (kg)"],
        use_container_width=True,
        hide_index=True,
    )

    stages = {}
    results_list = []
    for idx, row in edited_df.iterrows():
        p = physics[idx]
        sid = p["id"]
        T_req = float(row["Calc. Thrust (N)"])

        op = find_operating_point(
            p["V_op"], T_req, v_batt_nominal, active_kv, active_ir_mohm, active_i0_a, eta_esc,
            p["rho"], ct_coeffs, cp_coeffs, D_m, i_esc_max=esc_max_current,
        )
        stages[sid] = {"name": p["name"], "op": op, "V": p["V_op"], "T_req": T_req, "rho": p["rho"]}

        checks = _segment_checks(p, op, T_req, active_max_amp, active_max_power, esc_max_current, prop_is_generic,
                                 is_last=(idx == len(physics) - 1))
        stages[sid]["checks"] = checks
        render_checks(segment_check_slots.get(sid), checks, title="Checks")

        base = {"Segment": p["name"]}
        if op["status"] == "idle":
            results_list.append({**base, "Status": "Glide / Idle", "Req. RPM": "Idle", "Throttle (%)": None,
                                 "Current (A)": 0.0, "Elec. Power (W)": 0.0, "Prop Eff. (%)": None,
                                 "Motor Eff. (%)": None})
        elif op["status"] == "no_thrust":
            results_list.append({**base, "Status": "Insufficient thrust", "Req. RPM": "N/A", "Throttle (%)": None,
                                 "Current (A)": None, "Elec. Power (W)": None, "Prop Eff. (%)": None,
                                 "Motor Eff. (%)": None})
        else:
            over = op["Motor Power"] > active_max_power or op["Motor Current"] > active_max_amp
            results_list.append({
                **base,
                "Status": "Motor limit exceeded" if over else "Within limits",
                "Req. RPM": f"{op['RPM']:,.0f}",
                "Throttle (%)": round(op["Throttle"] * 100, 0),
                "Current (A)": round(op["Current"], 1),
                "Elec. Power (W)": round(op["Power"], 1),
                "Prop Eff. (%)": round(op["Prop Efficiency"] * 100, 1),
                "Motor Eff. (%)": round(op["Motor Efficiency"] * 100, 1),
            })

    st.markdown("**Segment Propeller & Motor Performance Summary**")
    st.caption("Current and power are battery-side values (after motor and ESC losses).")
    st.dataframe(pd.DataFrame(results_list), hide_index=True, use_container_width=True)

    # Compare the motor x ESC efficiency computed here with the Stage 2 estimate.
    powered = [s["op"] for s in stages.values() if s["op"]["status"] == "ok"]
    if powered:
        drive_eta = sum(o["Shaft Power"] for o in powered) / sum(o["Power"] for o in powered)
        msg = (
            f"Computed motor × ESC efficiency (power-weighted over powered segments): **{drive_eta:.2f}**. "
            f"Stage 2 assumes **{eta_motor_esc:.2f}**."
        )
        if abs(drive_eta - eta_motor_esc) > 0.05:
            st.warning(msg + " Set the Stage 2 estimate in the sidebar closer to the computed value.")
        else:
            st.caption(msg)

    # Feed the computed propeller efficiencies back into Stage 2. The update is damped (half step)
    # so the reruns settle instead of oscillating; implausible efficiencies are not fed back.
    avg_etas = {"Takeoff": [], "Climb": [], "Cruise": []}
    for p in physics:
        op = stages[p["id"]]["op"]
        if op["status"] == "ok" and 0.05 < op["Prop Efficiency"] <= PROP_ETA_WARN:
            if p["ground"]:
                avg_etas["Takeoff"].append(op["Prop Efficiency"])
            elif p["V_vert"] > 0.05:
                avg_etas["Climb"].append(op["Prop Efficiency"])
            elif p["V_vert"] >= -0.05:
                avg_etas["Cruise"].append(op["Prop Efficiency"])

    needs_rerun = False
    stage_key_map = {"Takeoff": "eta_to", "Climb": "eta_climb", "Cruise": "eta_cruise"}
    for cat, key in stage_key_map.items():
        if avg_etas[cat]:
            new_eta = sum(avg_etas[cat]) / len(avg_etas[cat])
            old_eta = st.session_state.get(key, 0.7)
            if abs(new_eta - old_eta) > 0.02:
                st.session_state[key] = round(0.5 * old_eta + 0.5 * new_eta, 3)
                needs_rerun = True

    if needs_rerun:
        st.rerun()

    j_plot = np.linspace(0.01, 1.2, 300)
    ct_plot = calc_poly(ct_coeffs, j_plot)
    cp_plot = calc_poly(cp_coeffs, j_plot)

    valid_j = (ct_plot > 0) & (cp_plot > 0)
    j_plot, ct_plot, cp_plot = j_plot[valid_j], ct_plot[valid_j], cp_plot[valid_j]
    eta_plot = np.clip(j_plot * (ct_plot / cp_plot), 0.0, 1.0)

    fig_prop = go.Figure()
    fig_prop.add_trace(
        go.Scatter(x=j_plot, y=eta_plot * 100, mode="lines", name="Propeller Efficiency",
                   line=dict(color="royalblue", width=3))
    )

    color_palette = px.colors.qualitative.Plotly
    valid_idx = 0
    for data in stages.values():
        op = data["op"]
        if op["status"] == "ok":
            fig_prop.add_trace(
                go.Scatter(
                    x=[op["J"]],
                    y=[min(op["Prop Efficiency"], 1.0) * 100],
                    mode="markers+text",
                    name=data["name"],
                    marker=dict(size=12, color=color_palette[valid_idx % len(color_palette)], symbol="cross"),
                    text=[data["name"]],
                    textposition="top center",
                )
            )
            valid_idx += 1

    fig_prop.update_layout(
        title="Segment-Based Propeller Efficiency (η vs. J)",
        xaxis_title="Advance Ratio (J)",
        yaxis_title="Efficiency (%)",
        yaxis_range=[0, 100],
        hovermode="x unified",
        margin=dict(l=20, r=20, t=40, b=20),
    )

    st.plotly_chart(fig_prop, use_container_width=True)

    return dict(
        stages=stages,
    )
