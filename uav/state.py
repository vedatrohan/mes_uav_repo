"""Session-state defaults, generic speed pool and default mission segments."""
import math

import streamlit as st


# Default value of every saved input, keyed by its widget key. Configurations store these keys.
INPUT_DEFAULTS = {
    # Stage 1
    "target_mtow": 3.0,
    "payload_mass_kg": 0.5,
    "v_stall": 10.0,
    "k_to": 1.1,
    "v_climb": 13.0,
    "v_cruise": 16.0,
    "climb_rate": 3.0,
    "v_descent": -3.0,
    "s_g": 20.0,
    "runway_friction": 0.08,
    "cl_max_est": 1.4,
    "rho": 1.225,
    "mu_air": 1.789e-5,
    "g": 9.80665,
    "cd0_active": 0.035,
    "cd_to": 0.050,
    "cl_to": 0.60,
    "target_flight_time": 8.0,
    "time_fos": 1.2,
    "eta_motor_esc": 0.82,
    # Stage 2
    "ar": 7.0,
    "max_ws_plot": 16.0,
    "max_pw_plot": 350.0,
    # Stage 3
    "batt_s": 4,
    "batt_cap": 5000,
    "motor_type": "Database",
    "c_motor_kv": 1000.0,
    "c_motor_weight": 100.0,
    "c_motor_max_amp": 30.0,
    "c_motor_max_power": 400.0,
    "c_motor_ir": 50.0,
    "c_motor_i0": 1.0,
    "eta_esc": 0.95,
    "esc_max_current": 80.0,
    "prop_type": "Database",
    "c_prop_dia": 10.0,
    "c_prop_pitch": 4.5,
    "ct_a": 0.0,
    "ct_b": 0.0,
    "ct_c": -0.05,
    "ct_d": 0.10,
    "cp_a": 0.0,
    "cp_b": 0.0,
    "cp_c": -0.02,
    "cp_d": 0.05,
    # Energy
    "reserve_soc": 20.0,
    "avionics_power": 15.0,
    # Stage 5
    "apply_taper": False,
    "taper_ratio": 0.65,
    "x_le_wing": 350.0,
    "re_tip_threshold": 100000,
    # Stage 7
    "l_h": 0.65,
    "v_h": 0.60,
    "ar_h": 4.5,
    "taper_h": 1.0,
    "l_v": 0.65,
    "v_v": 0.040,
    "ar_v": 1.8,
    "taper_v": 1.0,
    # Competition Task 1
    "t1_altitude": 50.0,
    "t1_bank": 30.0,
    # Stability
    "sm_range": (8.0, 15.0),
    "tail_eff": 0.45,
    # Drag buildup
    "fuse_len": 0.90,
    "fuse_dia": 0.12,
    "boom_len": 0.0,
    "boom_dia": 0.012,
    "wing_q": 1.0,
    "tail_q": 1.05,
    "misc_drag_pct": 10.0,
    "cd_min_wing": 0.010,
    "cd_min_tail": 0.009,
    **{f"gear_{i}": 0.0 for i in range(8)},
}

# Saved inputs whose options come from the databases; they have no fixed default.
SELECTION_KEYS = ("motor_choice", "prop_choice")

# Internal state that is not an input.
_STATE_DEFAULTS = {
    "eta_cruise": 0.72,
    "eta_climb": 0.65,
    "eta_to": 0.50,
    "custom_speeds": {},
    "next_seg_id": 6,
}


def init_session_state(live_mtow_kg, live_payload_kg):
    defaults = {**INPUT_DEFAULTS, **_STATE_DEFAULTS}
    defaults["target_mtow"] = float(live_mtow_kg)
    defaults["payload_mass_kg"] = float(live_payload_kg)

    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = dict(val) if isinstance(val, dict) else val


def get_takeoff_speed():
    """Liftoff speed = takeoff factor x stall speed."""
    return float(st.session_state.get("k_to", 1.1)) * float(st.session_state.get("v_stall", 10.0))


def get_velocity_dict():
    """Returns the pool of named speeds (m/s) that segments can select."""
    v_dict = {
        "Zero": 0.0,
        "V_stall": float(st.session_state.get("v_stall", 10.0)),
        "V_to": round(get_takeoff_speed(), 3),
        "V_to_avg": round(get_takeoff_speed() / math.sqrt(2.0), 3),
        "V_climb": float(st.session_state.get("v_climb", 13.0)),
        "V_cruise": float(st.session_state.get("v_cruise", 16.0)),
        "V_vert_climb": float(st.session_state.get("climb_rate", 3.0)),
        "V_descent": float(st.session_state.get("v_descent", -3.0)),
    }

    custom = st.session_state.get("custom_speeds", {})
    if isinstance(custom, dict):
        for k, v in custom.items():
            try:
                v_dict[str(k)] = float(v)
            except (ValueError, TypeError):
                continue
    return v_dict


def get_effective_target_time():
    t_flight = float(st.session_state.get("target_flight_time", 8.0))
    fos = float(st.session_state.get("time_fos", 1.2))
    return t_flight / fos


def init_mission_segments():
    """Creates the default mission once per session.

    Level segments get a share of the effective mission time. Climb and descent
    segments get an end altitude instead; their time follows from the vertical
    speed. RTB takes whatever time is left so the fractions add up to 1.
    """
    if "mission_segments" in st.session_state:
        return

    from uav.segments import resolve_altitudes, write_segment_state, set_segment_time

    default_specs = [
        {"id": 0, "name": "Takeoff", "v_forward": "V_to_avg", "v_vert": "Zero", "time_frac": 0.05,
         "pct_banked": 0.0, "bank_angle": 0.0, "altitude": 0.0, "loaded": True, "ground_roll": True},
        {"id": 1, "name": "Climb", "v_forward": "V_climb", "v_vert": "V_vert_climb", "time_frac": 0.0,
         "pct_banked": 10.0, "bank_angle": 20.0, "altitude": 100.0, "loaded": True, "ground_roll": False},
        {"id": 2, "name": "Cruise", "v_forward": "V_cruise", "v_vert": "Zero", "time_frac": 0.40,
         "pct_banked": 25.0, "bank_angle": 35.0, "altitude": 100.0, "loaded": True, "ground_roll": False},
        {"id": 3, "name": "Drop Load", "v_forward": "V_cruise", "v_vert": "Zero", "time_frac": 0.05,
         "pct_banked": 0.0, "bank_angle": 0.0, "altitude": 100.0, "loaded": False, "ground_roll": False},
        {"id": 4, "name": "RTB", "v_forward": "V_cruise", "v_vert": "Zero", "time_frac": 0.0,
         "pct_banked": 25.0, "bank_angle": 35.0, "altitude": 100.0, "loaded": False, "ground_roll": False},
        {"id": 5, "name": "Land", "v_forward": "V_stall", "v_vert": "V_descent", "time_frac": 0.0,
         "pct_banked": 0.0, "bank_angle": 0.0, "altitude": 0.0, "loaded": False, "ground_roll": False},
    ]

    eff_t = get_effective_target_time()
    st.session_state["mission_segments"] = default_specs
    st.session_state["next_seg_id"] = 6
    for seg in default_specs:
        seg["time_m"] = round(seg["time_frac"] * eff_t, 3)
        write_segment_state(seg)
        set_segment_time(seg, seg["time_m"])

    resolve_altitudes()

    rtb = default_specs[4]
    used = sum(float(st.session_state[f"seg_frac_{s['id']}"]) for s in default_specs if s is not rtb)
    set_segment_time(rtb, max(0.0, 1.0 - used) * eff_t)
    resolve_altitudes()
