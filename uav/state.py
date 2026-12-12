"""Session-state defaults, generic speed pool and default mission segments."""
import math

import streamlit as st


def init_session_state(live_mtow_kg, live_payload_kg):
    default_config = {
        "target_mtow": float(live_mtow_kg),
        "payload_mass_kg": float(live_payload_kg),
        "k_to": 1.1,
        "s_g": 20.0,
        "runway_friction": 0.08,
        "v_cruise": 16.0,
        "v_climb": 13.0,
        "climb_rate": 3.0,
        "v_descent": -3.0,
        "bank_angle": 45.0,
        "n_turn": 1.41,
        "v_stall": 10.0,
        "cl_max_est": 1.4,
        "rho": 1.225,
        "mu_air": 1.789e-5,
        "g": 9.80665,
        "cd0_active": 0.035,
        "cd_to": 0.050,
        "cl_to": 0.60,
        "x_le_wing": 350.0,
        "eta_cruise": 0.72,
        "eta_climb": 0.65,
        "eta_to": 0.50,
        "eta_motor_esc": 0.82,
        "eta_esc": 0.95,
        "sm_range": (8.0, 15.0),
        "target_flight_time": 8.0,
        "time_fos": 1.2,
        "custom_speeds": {},
        "next_seg_id": 6,
    }

    for key, val in default_config.items():
        if key not in st.session_state:
            st.session_state[key] = val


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
