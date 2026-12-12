"""Session-state defaults, generic speed pool and default mission segments."""
import math

import streamlit as st


def init_session_state(live_mtow_kg, live_payload_kg):
    # -------------------------------------------------------------
    # CONFIGURATION & STATE INITIALIZATION
    # -------------------------------------------------------------
    default_config = {
        "target_mtow": float(live_mtow_kg),
        "payload_mass_kg": float(live_payload_kg),
        "v_to": 11.0,
        "s_g": 20.0,
        "runway_friction": 0.08,
        "v_cruise": 16.0,
        "v_climb": 13.0,
        "climb_rate": 3.0,
        "v_descent": -3.0,  # Negative for descent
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
        "sm_range": (8.0, 15.0),
        "target_flight_time": 8.0,
        "time_fos": 1.2,
        "custom_speeds": {},
        "next_seg_id": 6,
    }

    for key, val in default_config.items():
        if key not in st.session_state:
            st.session_state[key] = val


# -------------------------------------------------------------
# HELPER FUNCTIONS
# -------------------------------------------------------------
def get_velocity_dict():
    """Returns the complete dictionary of defined generic speeds (m/s)."""
    v_dict = {
        "Zero": 0.0,
        "V_stall": float(st.session_state.get("v_stall", 10.0)),
        "V_to": float(st.session_state.get("v_to", 11.0)),
        "V_to_avg": round(float(st.session_state.get("v_to", 11.0)) / math.sqrt(2.0), 3),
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
    # -------------------------------------------------------------
    # MISSION SEGMENTS INITIALIZATION
    # -------------------------------------------------------------
    if "mission_segments" not in st.session_state:
        eff_t0 = get_effective_target_time()
        v_map0 = get_velocity_dict()

        default_specs = [
            {
                "id": 0,
                "name": "Takeoff",
                "v_forward": "V_to_avg",
                "v_vert": "Zero",
                "time_frac": 0.05,
                "pct_banked": 0.0,
                "bank_angle": 0.0,
                "altitude": 0.0,
                "loaded": True,
                "ground_roll": True,
            },
            {
                "id": 1,
                "name": "Climb",
                "v_forward": "V_climb",
                "v_vert": "V_vert_climb",
                "time_frac": 0.15,
                "pct_banked": 10.0,
                "bank_angle": 20.0,
                "altitude": 50.0,
                "loaded": True,
                "ground_roll": False,
            },
            {
                "id": 2,
                "name": "Cruise",
                "v_forward": "V_cruise",
                "v_vert": "Zero",
                "time_frac": 0.35,
                "pct_banked": 25.0,
                "bank_angle": 35.0,
                "altitude": 100.0,
                "loaded": True,
                "ground_roll": False,
            },
            {
                "id": 3,
                "name": "Drop Load",
                "v_forward": "V_cruise",
                "v_vert": "Zero",
                "time_frac": 0.05,
                "pct_banked": 0.0,
                "bank_angle": 0.0,
                "altitude": 80.0,
                "loaded": False,
                "ground_roll": False,
            },
            {
                "id": 4,
                "name": "RTB",
                "v_forward": "V_cruise",
                "v_vert": "Zero",
                "time_frac": 0.30,
                "pct_banked": 25.0,
                "bank_angle": 35.0,
                "altitude": 80.0,
                "loaded": False,
                "ground_roll": False,
            },
            {
                "id": 5,
                "name": "Land",
                "v_forward": "V_stall",
                "v_vert": "V_descent",
                "time_frac": 0.10,
                "pct_banked": 0.0,
                "bank_angle": 0.0,
                "altitude": 0.0,
                "loaded": False,
                "ground_roll": False,
            },
        ]

        for seg in default_specs:
            t_m = round(seg["time_frac"] * eff_t0, 2)
            vf = abs(v_map0.get(seg["v_forward"], 0.0))
            d_m = round(vf * t_m * 60, 2)
            seg["time_m"] = t_m
            seg["distance_m"] = d_m
            sid = seg["id"]

            st.session_state[f"seg_name_{sid}"] = seg["name"]
            st.session_state[f"seg_vfwd_{sid}"] = seg["v_forward"]
            st.session_state[f"seg_vvert_{sid}"] = seg["v_vert"]
            st.session_state[f"seg_frac_{sid}"] = float(seg["time_frac"])
            st.session_state[f"seg_time_{sid}"] = float(seg["time_m"])
            st.session_state[f"seg_dist_{sid}"] = float(seg["distance_m"])
            st.session_state[f"seg_pbank_{sid}"] = float(seg["pct_banked"])
            st.session_state[f"seg_bank_{sid}"] = float(seg["bank_angle"])
            st.session_state[f"seg_alt_{sid}"] = float(seg["altitude"])
            st.session_state[f"seg_loaded_{sid}"] = bool(seg["loaded"])
            st.session_state[f"seg_ground_{sid}"] = bool(seg["ground_roll"])

        st.session_state["mission_segments"] = default_specs
        st.session_state["next_seg_id"] = 6
