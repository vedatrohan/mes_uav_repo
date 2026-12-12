"""Mission energy and battery depletion analysis (driven by Stage 4 results)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def render(stages, total_energy_wh, batt_cap, v_batt_nominal, rpm_empty, eta_motor_esc):
    # =========================================================
    # MISSION ENERGY & BATTERY DEPLETION ANALYSIS
    # =========================================================
    st.markdown("---")
    st.subheader("Mission Energy & Battery Depletion Analysis")

    b_col3, b_col4 = st.columns(2)

    with b_col3:
        reserve_soc_pct = st.slider(
            "Reserve / Min Allowed SOC (%)",
            min_value=0.0,
            max_value=40.0,
            value=20.0,
            step=5.0,
            help="Recommended minimum 20% landing reserve for LiPo longevity.",
        )
        usable_energy_wh = total_energy_wh * (1.0 - (reserve_soc_pct / 100.0))

    with b_col4:
        avionics_power_w = st.number_input(
            "Avionics / Payload Base Power (W)",
            min_value=0.0,
            value=15.0,
            step=5.0,
            help="Telemetry, flight controller, receiver, and onboard computer baseline load.",
        )

    # --- Per-Segment Power, Time & Energy Step Simulation (Driven Directly by Stage 4) ---
    segment_energy_records = []
    remaining_capacity_mah = float(batt_cap)
    remaining_energy_wh = float(total_energy_wh)
    has_power_failure = False

    for seg in st.session_state.mission_segments:
        sid = seg["id"]
        stage_data = stages[sid]
        seg_name = stage_data["name"]
        t_min = float(st.session_state.get(f"seg_time_{sid}", seg.get("time_m", 0.0)))
        t_sec = t_min * 60.0

        t_req = stage_data["T_req"]
        v_op = stage_data["V"]
        op_point = stage_data["op"]

        if op_point is not None:
            p_prop_elec = op_point["Power"]
            prop_rpm = op_point["RPM"]
        else:
            # Fallback approximation only when thrust genuinely exceeds motor/prop limits
            has_power_failure = True
            p_prop_elec = (t_req * max(v_op, 1.0)) / (
                st.session_state.get("eta_cruise", 0.72) * eta_motor_esc
            )
            prop_rpm = rpm_empty

        p_total_elec = p_prop_elec + avionics_power_w
        avg_current_a = p_total_elec / v_batt_nominal

        spent_wh = p_total_elec * (t_sec / 3600.0)
        spent_mah = (avg_current_a * (t_sec / 3600.0)) * 1000.0

        remaining_capacity_mah -= spent_mah
        remaining_energy_wh -= spent_wh
        current_soc_pct = max(0.0, (remaining_capacity_mah / batt_cap) * 100.0)

        segment_energy_records.append(
            {
                "Segment": seg_name,
                "Duration (min)": t_min,
                "Req Thrust (N)": t_req,
                "Prop RPM": prop_rpm,
                "Total Power (W)": p_total_elec,
                "Current Draw (A)": avg_current_a,
                "Energy Spent (Wh)": spent_wh,
                "Capacity Spent (mAh)": spent_mah,
                "Ending SOC (%)": current_soc_pct,
                "Rem. Cap (mAh)": max(0.0, remaining_capacity_mah),
            }
        )

    df_mission_energy = pd.DataFrame(segment_energy_records)

    # --- Mission Summary Metrics ---
    total_spent_mah = sum(r["Capacity Spent (mAh)"] for r in segment_energy_records)
    total_spent_wh = sum(r["Energy Spent (Wh)"] for r in segment_energy_records)
    final_soc = max(0.0, (remaining_capacity_mah / batt_cap) * 100.0)
    total_dur_hr = sum(r["Duration (min)"] for r in segment_energy_records) / 60.0
    avg_mission_current = (
        (total_spent_mah / 1000.0) / total_dur_hr if total_dur_hr > 0 else 0.0
    )

    m_b1, m_b2, m_b3, m_b4 = st.columns(4)
    with m_b1:
        st.metric(
            "Total Capacity Spent",
            f"{total_spent_mah:,.0f} mAh",
            f"{(total_spent_mah / batt_cap) * 100:.1f}% used",
            delta_color="inverse",
        )
    with m_b2:
        st.metric(
            "Total Energy Spent",
            f"{total_spent_wh:.1f} Wh",
            f"Pack Total: {total_energy_wh:.1f} Wh",
        )
    with m_b3:
        soc_color = "normal" if final_soc >= reserve_soc_pct else "inverse"
        st.metric(
            "Remaining Battery (Final SOC)",
            f"{max(0.0, remaining_capacity_mah):,.0f} mAh",
            f"{final_soc:.1f}% SOC",
            delta_color=soc_color,
        )
    with m_b4:
        st.metric(
            "Avg Mission Current",
            f"{avg_mission_current:.2f} A",
            f"Pack C-Rate: {avg_mission_current / (batt_cap / 1000.0):.2f}C",
        )

    if final_soc < reserve_soc_pct:
        st.error(
            f"**Battery Reserve Violated!** Mission ends at **{final_soc:.1f}% SOC**, "
            f"which is below your required **{reserve_soc_pct:.0f}%** safety reserve margin."
        )
    elif remaining_capacity_mah <= 0:
        st.error("**Battery Depleted Before Mission End!** Increase capacity or optimize mission segments.")
    else:
        st.success(
            f"**Battery Sizing Feasible:** Successfully completes mission with **{final_soc:.1f}% SOC remaining** "
            f"(≥ {reserve_soc_pct:.0f}% reserve limit)."
        )

    if has_power_failure:
        st.warning(
            "One or more powered segments required thrust exceeding the motor/propeller achievable operating envelope. "
            "Fallback efficiency assumptions were used for those segments."
        )

    with st.expander("Detailed Segment Energy Consumption Table", expanded=True):
        st.dataframe(
            df_mission_energy.style.format(
                {
                    "Duration (min)": "{:.2f}",
                    "Req Thrust (N)": "{:.2f}",
                    "Prop RPM": "{:,.0f}",
                    "Total Power (W)": "{:.1f}",
                    "Current Draw (A)": "{:.2f}",
                    "Energy Spent (Wh)": "{:.2f}",
                    "Capacity Spent (mAh)": "{:,.1f}",
                    "Ending SOC (%)": "{:.1f}%",
                    "Rem. Cap (mAh)": "{:,.0f}",
                }
            ),
            use_container_width=True,
        )

    fig_soc = go.Figure()

    fig_soc.add_trace(
        go.Bar(
            x=df_mission_energy["Segment"],
            y=df_mission_energy["Capacity Spent (mAh)"],
            name="Capacity Spent per Segment (mAh)",
            marker_color="indianred",
            text=df_mission_energy["Capacity Spent (mAh)"].apply(lambda x: f"{x:.0f} mAh"),
            textposition="auto",
            yaxis="y",
        )
    )

    fig_soc.add_trace(
        go.Scatter(
            x=df_mission_energy["Segment"],
            y=df_mission_energy["Ending SOC (%)"],
            name="Remaining SOC (%)",
            mode="lines+markers+text",
            marker=dict(size=10, color="navy"),
            line=dict(width=3, color="navy"),
            text=df_mission_energy["Ending SOC (%)"].apply(lambda x: f"{x:.1f}%"),
            textposition="top right",
            yaxis="y2",
        )
    )

    fig_soc.add_hline(
        y=reserve_soc_pct,
        line_dash="dash",
        line_color="crimson",
        annotation_text=f"Min Reserve Limit ({reserve_soc_pct:.0f}%)",
        annotation_position="bottom left",
        yref="y2",
    )

    fig_soc.update_layout(
        title="Battery Depletion & State of Charge (SOC) Along Mission Route",
        xaxis_title="Mission Segment",
        yaxis=dict(title="Capacity Consumed (mAh)"),
        yaxis2=dict(
            title="Remaining State of Charge (%)",
            overlaying="y",
            side="right",
            range=[0, 105],
        ),
        legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.6)"),
        hovermode="x unified",
    )

    st.plotly_chart(fig_soc, use_container_width=True)
    st.markdown("---")
