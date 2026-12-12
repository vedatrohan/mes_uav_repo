"""Callbacks that keep mission-segment time, fraction and distance in sync."""
import streamlit as st

from uav.state import get_effective_target_time, get_velocity_dict


# Callbacks for mission segment synchronization
def sync_all_segments_from_global():
    """Recalculates segment times & distances when effective target time or generic speeds change."""
    eff_t = get_effective_target_time()
    v_map = get_velocity_dict()
    for seg in st.session_state.mission_segments:
        sid = seg["id"]
        frac = float(st.session_state.get(f"seg_frac_{sid}", seg["time_frac"]))
        vf_key = st.session_state.get(f"seg_vfwd_{sid}", seg["v_forward"])
        if vf_key not in v_map:
            vf_key = "V_cruise"
            st.session_state[f"seg_vfwd_{sid}"] = vf_key
        vf = abs(v_map.get(vf_key, 0.0))
        new_t = round(frac * eff_t, 2)
        new_d = round(vf * new_t * 60, 2)
        st.session_state[f"seg_time_{sid}"] = float(new_t)
        st.session_state[f"seg_dist_{sid}"] = float(new_d)
        seg["time_frac"] = frac
        seg["time_m"] = float(new_t)
        seg["distance_m"] = float(new_d)


def on_seg_frac_change(sid):
    eff_t_min = get_effective_target_time()
    v_map = get_velocity_dict()
    frac = float(st.session_state[f"seg_frac_{sid}"])
    t_min = round(frac * eff_t_min, 3)
    st.session_state[f"seg_time_{sid}"] = t_min

    v_fwd = abs(v_map.get(st.session_state[f"seg_vfwd_{sid}"], 0.0))
    d_m = round(v_fwd * (t_min * 60.0), 1)
    st.session_state[f"seg_dist_{sid}"] = d_m
    for seg in st.session_state.mission_segments:
        if seg["id"] == sid:
            seg["time_frac"] = frac
            seg["time_m"] = t_min
            seg["distance_m"] = d_m
            break


def on_seg_time_change(sid):
    eff_t_min = max(get_effective_target_time(), 1e-4)
    v_map = get_velocity_dict()
    t_min = float(st.session_state[f"seg_time_{sid}"])
    frac = round(t_min / eff_t_min, 4)
    st.session_state[f"seg_frac_{sid}"] = frac

    v_fwd = abs(v_map.get(st.session_state[f"seg_vfwd_{sid}"], 0.0))
    d_m = round(v_fwd * (t_min * 60.0), 1)
    st.session_state[f"seg_dist_{sid}"] = d_m
    for seg in st.session_state.mission_segments:
        if seg["id"] == sid:
            seg["time_frac"] = frac
            seg["time_m"] = t_min
            seg["distance_m"] = d_m
            break


def on_seg_dist_change(sid):
    v_map = get_velocity_dict()
    v_fwd = abs(v_map.get(st.session_state[f"seg_vfwd_{sid}"], 0.0))
    if v_fwd > 0:
        d_m = float(st.session_state[f"seg_dist_{sid}"])
        t_min = round((d_m / v_fwd) / 60.0, 3)
        eff_t_min = max(get_effective_target_time(), 1e-4)
        frac = round(t_min / eff_t_min, 4)
        st.session_state[f"seg_time_{sid}"] = t_min
        st.session_state[f"seg_frac_{sid}"] = frac
        for seg in st.session_state.mission_segments:
            if seg["id"] == sid:
                seg["time_frac"] = frac
                seg["time_m"] = t_min
                seg["distance_m"] = d_m
                break


def on_seg_vfwd_change(sid):
    v_map = get_velocity_dict()
    vf_key = st.session_state[f"seg_vfwd_{sid}"]
    vf = abs(v_map.get(vf_key, 0.0))
    cur_t = float(st.session_state[f"seg_time_{sid}"])
    new_d = round(vf * cur_t * 60, 2)
    st.session_state[f"seg_dist_{sid}"] = float(new_d)
    for seg in st.session_state.mission_segments:
        if seg["id"] == sid:
            seg["v_forward"] = vf_key
            seg["distance_m"] = float(new_d)
            break


def add_mission_segment():
    sid = int(st.session_state.get("next_seg_id", len(st.session_state.mission_segments)))
    st.session_state.next_seg_id = sid + 1
    eff_t = get_effective_target_time()
    v_map = get_velocity_dict()
    frac = 0.05
    t_m = round(frac * eff_t, 2)
    vf = abs(v_map.get("V_cruise", 16.0))
    d_m = round(vf * t_m * 60, 2)
    new_seg = {
        "id": sid,
        "name": f"Segment {len(st.session_state.mission_segments) + 1}",
        "v_forward": "V_cruise",
        "v_vert": "Zero",
        "time_frac": frac,
        "time_m": t_m,
        "distance_m": d_m,
        "pct_banked": 0.0,
        "bank_angle": 0.0,
        "altitude": 100.0,
        "loaded": False,
        "ground_roll": False,
    }
    st.session_state[f"seg_name_{sid}"] = new_seg["name"]
    st.session_state[f"seg_vfwd_{sid}"] = new_seg["v_forward"]
    st.session_state[f"seg_vvert_{sid}"] = new_seg["v_vert"]
    st.session_state[f"seg_frac_{sid}"] = float(new_seg["time_frac"])
    st.session_state[f"seg_time_{sid}"] = float(new_seg["time_m"])
    st.session_state[f"seg_dist_{sid}"] = float(new_seg["distance_m"])
    st.session_state[f"seg_pbank_{sid}"] = float(new_seg["pct_banked"])
    st.session_state[f"seg_bank_{sid}"] = float(new_seg["bank_angle"])
    st.session_state[f"seg_alt_{sid}"] = float(new_seg["altitude"])
    st.session_state[f"seg_loaded_{sid}"] = bool(new_seg["loaded"])
    st.session_state[f"seg_ground_{sid}"] = bool(new_seg["ground_roll"])
    st.session_state.mission_segments.append(new_seg)


def remove_mission_segment(sid):
    st.session_state.mission_segments = [
        s for s in st.session_state.mission_segments if s["id"] != sid
    ]
    for prefix in [
        "seg_name_",
        "seg_vfwd_",
        "seg_vvert_",
        "seg_frac_",
        "seg_time_",
        "seg_dist_",
        "seg_pbank_",
        "seg_bank_",
        "seg_alt_",
        "seg_loaded_",
        "seg_ground_",
    ]:
        st.session_state.pop(f"{prefix}{sid}", None)
