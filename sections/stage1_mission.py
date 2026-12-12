"""Stage 1: mission profile, generic velocities, aircraft limits and segment builder."""
import numpy as np
import streamlit as st

from uav.segments import (
    add_mission_segment,
    is_vertical,
    normalize_time_fractions,
    on_seg_alt_change,
    on_seg_dist_change,
    on_seg_frac_change,
    on_seg_time_change,
    on_seg_vfwd_change,
    on_seg_vvert_change,
    remove_mission_segment,
    sync_all_segments_from_global,
)
from uav.state import get_effective_target_time, get_takeoff_speed, get_velocity_dict
from uav.tooltips import TIPS


def update_from_bank():
    phi_rad = np.radians(st.session_state.bank_angle)
    cos_phi = max(np.cos(phi_rad), 1e-4)
    st.session_state.n_turn = float(np.clip(round(1.0 / cos_phi, 2), 1.0, 5.75))


def update_from_load():
    n = max(st.session_state.n_turn, 1.0)
    phi_deg = np.degrees(np.arccos(1.0 / n))
    st.session_state.bank_angle = float(np.clip(round(phi_deg, 1), 0.0, 80.0))


def render_velocities():
    st.header("1. Görev Profili ve Parametreler")

    st.subheader("1.1 Hız Tanımları")
    st.caption(
        "Çeşitli uçuş aşamalarında referans olarak kullanılacak hızlar burada tanımlanır ve sonraki aşamalarda seçilerek kullanılır."
    )

    vcol1, vcol2, vcol3, vcol4, vcol5, vcol6 = st.columns(6)
    with vcol1:
        v_stall = st.number_input(
            "V_stall (m/s)", min_value=1.0, step=0.5, key="v_stall",
            on_change=sync_all_segments_from_global, help=TIPS["v_stall"],
        )
    with vcol2:
        k_to = st.number_input(
            "Takeoff Factor V_to / V_stall", min_value=1.0, max_value=1.5, step=0.05, format="%.2f",
            key="k_to", on_change=sync_all_segments_from_global, help=TIPS["k_to"],
        )
        v_to = get_takeoff_speed()
        st.caption(f"V_to = {k_to:.2f} x {v_stall:.1f} = **{v_to:.2f} m/s**")
    with vcol3:
        v_climb = st.number_input(
            "V_climb (m/s)", min_value=1.0, step=0.5, key="v_climb",
            on_change=sync_all_segments_from_global, help=TIPS["v_climb"],
        )
    with vcol4:
        v_cruise = st.number_input(
            "V_cruise (m/s)", min_value=1.0, step=0.5, key="v_cruise",
            on_change=sync_all_segments_from_global, help=TIPS["v_cruise"],
        )
    with vcol5:
        climb_rate = st.number_input(
            "V_vert_climb (m/s)", min_value=0.0, step=0.5, key="climb_rate",
            on_change=sync_all_segments_from_global, help=TIPS["climb_rate"],
        )
    with vcol6:
        v_descent = st.number_input(
            "V_descent (m/s)", min_value=-15.0, max_value=0.0, step=0.5, key="v_descent",
            on_change=sync_all_segments_from_global, help=TIPS["v_descent"],
        )

    with st.expander("Manage Custom Generic Velocities", expanded=False):
        c_spd1, c_spd2, c_spd3 = st.columns([2, 2, 1])
        with c_spd1:
            new_spd_name = st.text_input(
                "New Velocity Name (e.g., V_loiter, V_dash)", value="", help=TIPS["custom_speed_name"]
            )
        with c_spd2:
            new_spd_val = st.number_input(
                "Velocity Value (m/s)", value=14.0, step=0.5, help=TIPS["custom_speed_value"]
            )
        with c_spd3:
            st.write("")
            st.write("")
            if st.button("Add / Update Speed"):
                clean_name = new_spd_name.strip()
                if clean_name:
                    st.session_state.custom_speeds[clean_name] = float(new_spd_val)
                    sync_all_segments_from_global()
                    st.rerun()

        if st.session_state.custom_speeds:
            st.markdown("**Active Custom Velocities:**")
            for k_spd in list(st.session_state.custom_speeds.keys()):
                cs1, cs2, cs3 = st.columns([2, 2, 1])
                cs1.write(f"**{k_spd}**")
                updated_v = cs2.number_input(
                    f"Value for {k_spd} (m/s)",
                    value=float(st.session_state.custom_speeds[k_spd]),
                    step=0.5,
                    key=f"cust_spd_edit_{k_spd}",
                    help=TIPS["custom_speed_edit"],
                )
                if updated_v != st.session_state.custom_speeds[k_spd]:
                    st.session_state.custom_speeds[k_spd] = float(updated_v)
                    sync_all_segments_from_global()
                if cs3.button("Remove", key=f"del_spd_{k_spd}"):
                    del st.session_state.custom_speeds[k_spd]
                    sync_all_segments_from_global()
                    st.rerun()

    velocity_dict = get_velocity_dict()
    velocity_options = list(velocity_dict.keys())
    velocity_summary_str = " | ".join([f"**{k}**: {v:.2f} m/s" for k, v in velocity_dict.items()])
    st.caption(f"Available Speeds Pool: {velocity_summary_str}")

    st.markdown("---")

    return dict(
        v_stall=v_stall,
        v_to=v_to,
        k_to=k_to,
        v_climb=v_climb,
        v_cruise=v_cruise,
        climb_rate=climb_rate,
        v_descent=v_descent,
        velocity_dict=velocity_dict,
        velocity_options=velocity_options,
    )


def render_aircraft_params(climb_rate, v_climb):
    st.subheader("1.2 Aircraft, Surface, Maneuver & Aero Limits")
    col_p1, col_p2, col_p3 = st.columns(3)

    with col_p1:
        st.markdown("**Weights & Surface**")
        target_mtow = st.number_input(
            "Target MTOW (kg)", min_value=0.1, step=0.1, key="target_mtow", help=TIPS["target_mtow"]
        )
        payload_mass_kg = st.number_input(
            "Payload / Drop Mass (kg)", min_value=0.0, max_value=target_mtow, step=0.05,
            key="payload_mass_kg", help=TIPS["payload_mass_kg"],
        )
        s_g = st.number_input(
            "Ground Run Limit S_g (m)", min_value=1.0, step=1.0, key="s_g", help=TIPS["s_g"]
        )
        runway_friction = st.number_input(
            "Runway Friction Coefficient", min_value=0.0, max_value=1.0, step=0.01,
            key="runway_friction", help=TIPS["runway_friction"],
        )

    with col_p2:
        st.markdown("**Climb & Maneuver Limits**")
        climb_ratio = np.clip(climb_rate / v_climb, -1.0, 1.0)
        climb_angle = np.degrees(np.arcsin(climb_ratio))
        if climb_rate >= v_climb:
            st.warning("Rate of climb cannot exceed or equal climb airspeed!")
        st.caption(f"Tırmanma Açısı (γ): **{climb_angle:.1f}°**")

        bank_angle = st.slider(
            "Sizing Max Bank Angle φ (°)", min_value=0.0, max_value=80.0, step=1.0,
            key="bank_angle", on_change=update_from_bank, help=TIPS["bank_angle"],
        )

        n_turn = st.slider(
            "Sustained Turn Load Factor n", min_value=1.0, max_value=5.75, step=0.05,
            key="n_turn", on_change=update_from_load, help=TIPS["n_turn"],
        )

    with col_p3:
        st.markdown("**Atmosphere & Aero Limits**")
        cl_max_est = st.number_input(
            "Estimated CL_max", min_value=0.1, step=0.05, key="cl_max_est", help=TIPS["cl_max_est"]
        )
        rho = st.number_input(
            "Density rho (kg/m^3)", min_value=0.1, format="%.3f", key="rho", help=TIPS["rho"]
        )
        mu_air = st.number_input(
            "Dynamic Viscosity mu (kg/(m*s))", format="%.3e", key="mu_air", help=TIPS["mu_air"]
        )
        g = st.number_input("Gravity g (m/s^2)", min_value=1.0, format="%.5f", key="g", help=TIPS["g"])
        cd0_active = st.number_input(
            "Parasite Drag CD0", min_value=0.001, format="%.4f", key="cd0_active", help=TIPS["cd0_active"]
        )
        cd_to = st.number_input(
            "Takeoff CD (CD_to)", min_value=0.001, step=0.005, format="%.3f", key="cd_to", help=TIPS["cd_to"]
        )
        cl_to = st.number_input(
            "Takeoff CL (CL_to)", min_value=0.01, step=0.05, key="cl_to", help=TIPS["cl_to"]
        )

    st.markdown("---")

    return dict(
        target_mtow=target_mtow,
        payload_mass_kg=payload_mass_kg,
        s_g=s_g,
        runway_friction=runway_friction,
        bank_angle=bank_angle,
        n_turn=n_turn,
        cl_max_est=cl_max_est,
        rho=rho,
        mu_air=mu_air,
        g=g,
        cd0_active=cd0_active,
        cd_to=cd_to,
        cl_to=cl_to,
    )


def render_segments(velocity_dict, velocity_options, target_mtow, payload_mass_kg):
    """Segment builder. Returns one empty container per segment that Stage 4 fills with the segment checks."""
    st.subheader("1.3 Mission Properties & Segments Builder")

    mp_col1, mp_col2, mp_col3, mp_col4 = st.columns(4)
    with mp_col1:
        st.number_input(
            "Maximum Flight Time Limit (min)", min_value=1.0, step=1.0, key="target_flight_time",
            on_change=sync_all_segments_from_global, help=TIPS["target_flight_time"],
        )
    with mp_col2:
        st.number_input(
            "Mission Time FoS (Factor of Safety)", min_value=1.0, max_value=3.0, step=0.05, key="time_fos",
            on_change=sync_all_segments_from_global, help=TIPS["time_fos"],
        )

    effective_target_time_min = get_effective_target_time()

    with mp_col3:
        st.metric(
            "Effective Target Time",
            f"{effective_target_time_min:.2f} min",
            f"{effective_target_time_min * 60.0:.0f} s",
        )
    with mp_col4:
        st.metric(
            "Loaded / Unloaded Mass",
            f"{target_mtow:.2f} kg",
            f"After Drop: {max(0.1, target_mtow - payload_mass_kg):.2f} kg",
        )

    st.markdown(
        "**Mission Segments** *(Edit **Time Fraction**, **Time (min)**, **Distance (m)** or, for climbing and "
        "descending segments, **End Altitude**. Altitudes are above the field.)*"
    )

    check_slots = {}
    for idx, seg in enumerate(list(st.session_state.mission_segments)):
        sid = seg["id"]
        if st.session_state.get(f"seg_vfwd_{sid}") not in velocity_options:
            st.session_state[f"seg_vfwd_{sid}"] = "V_cruise"
        if st.session_state.get(f"seg_vvert_{sid}") not in velocity_options:
            st.session_state[f"seg_vvert_{sid}"] = "Zero"
        vertical = is_vertical(sid, velocity_dict)
        start_alt = float(st.session_state.get(f"seg_alt_start_{sid}", 0.0))

        with st.container(border=True):
            r1_c1, r1_c2, r1_c3, r1_c4, r1_c5, r1_c6 = st.columns([2.0, 1.5, 1.5, 1.1, 0.9, 0.6])
            with r1_c1:
                seg["name"] = st.text_input(
                    f"#{idx + 1} Segment Name", key=f"seg_name_{sid}", help=TIPS["seg_name"]
                )
            with r1_c2:
                seg["v_forward"] = st.selectbox(
                    f"v_forward ({velocity_dict.get(st.session_state[f'seg_vfwd_{sid}'], 0.0):.1f} m/s)",
                    options=velocity_options,
                    key=f"seg_vfwd_{sid}",
                    on_change=on_seg_vfwd_change,
                    args=(sid,),
                    help=TIPS["seg_vfwd"],
                )
            with r1_c3:
                seg["v_vert"] = st.selectbox(
                    f"v_vert ({velocity_dict.get(st.session_state[f'seg_vvert_{sid}'], 0.0):.1f} m/s)",
                    options=velocity_options,
                    key=f"seg_vvert_{sid}",
                    on_change=on_seg_vvert_change,
                    args=(sid,),
                    help=TIPS["seg_vvert"],
                )
            with r1_c4:
                seg["altitude"] = st.number_input(
                    "End Altitude (m)",
                    min_value=0.0,
                    max_value=5000.0,
                    step=10.0,
                    key=f"seg_alt_{sid}",
                    on_change=on_seg_alt_change,
                    args=(sid,),
                    disabled=not vertical,
                    help=TIPS["seg_alt"] if vertical else TIPS["seg_alt_level"],
                )
                st.caption(f"Starts at {start_alt:.1f} m")
            with r1_c5:
                seg["loaded"] = st.checkbox("Loaded?", key=f"seg_loaded_{sid}", help=TIPS["seg_loaded"])
                seg["ground_roll"] = st.checkbox(
                    "Ground Roll?", key=f"seg_ground_{sid}", help=TIPS["seg_ground"]
                )
            with r1_c6:
                st.write("")
                st.button(
                    "Remove", key=f"del_seg_btn_{sid}", help=TIPS["seg_remove"],
                    on_click=remove_mission_segment, args=(sid,),
                )

            r2_c1, r2_c2, r2_c3, r2_c4, r2_c5 = st.columns(5)
            with r2_c1:
                seg["time_frac"] = st.number_input(
                    "Time Fraction (of Eff. Time)", min_value=0.0, max_value=5.0, step=0.01, format="%.4f",
                    key=f"seg_frac_{sid}", on_change=on_seg_frac_change, args=(sid,), help=TIPS["seg_frac"],
                )
            with r2_c2:
                seg["time_m"] = st.number_input(
                    "Time (min)", min_value=0.0, step=0.05, format="%.2f",
                    key=f"seg_time_{sid}", on_change=on_seg_time_change, args=(sid,), help=TIPS["seg_time"],
                )
            with r2_c3:
                seg["distance_m"] = st.number_input(
                    "Distance (m)", min_value=0.0, step=50.0, format="%.1f",
                    key=f"seg_dist_{sid}", on_change=on_seg_dist_change, args=(sid,), help=TIPS["seg_dist"],
                )
            with r2_c4:
                seg["pct_banked"] = st.number_input(
                    "% Banked Travel", min_value=0.0, max_value=100.0, step=5.0, format="%.1f",
                    key=f"seg_pbank_{sid}", help=TIPS["seg_pbank"],
                )
            with r2_c5:
                seg["bank_angle"] = st.number_input(
                    "Segment Bank Angle φ (°)", min_value=0.0, max_value=75.0, step=5.0, format="%.1f",
                    key=f"seg_bank_{sid}", help=TIPS["seg_bank"],
                )

            check_slots[sid] = st.container()

    btn_col1, btn_col2, btn_col3 = st.columns([1.5, 2.0, 3.5])
    with btn_col1:
        st.button(
            "Add Mission Segment", use_container_width=True, on_click=add_mission_segment, help=TIPS["add_segment"]
        )

    total_frac_sum = sum(
        st.session_state.get(f"seg_frac_{s['id']}", 0.0) for s in st.session_state.mission_segments
    )
    total_mission_time_min = sum(
        st.session_state.get(f"seg_time_{s['id']}", 0.0) for s in st.session_state.mission_segments
    )
    total_mission_dist_m = sum(
        st.session_state.get(f"seg_dist_{s['id']}", 0.0) for s in st.session_state.mission_segments
    )

    with btn_col2:
        st.button(
            "Normalize Time Fractions to 1.0", use_container_width=True,
            on_click=normalize_time_fractions, help=TIPS["normalize"],
        )

    with btn_col3:
        status_text = (
            f"Total Fraction = **{total_frac_sum:.3f}** ({total_frac_sum * 100:.1f}%) | "
            f"Total Time: **{total_mission_time_min:.2f} min** ({total_mission_time_min * 60.0:.0f} s) | "
            f"Total Distance: **{total_mission_dist_m:,.1f} m**"
        )
        if abs(total_frac_sum - 1.0) > 0.01:
            st.warning(status_text)
        else:
            st.success(status_text)

    return dict(
        segment_check_slots=check_slots,
    )
