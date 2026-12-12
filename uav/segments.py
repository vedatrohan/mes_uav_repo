"""Mission-segment state and the callbacks that keep time, fraction, distance and altitude consistent.

Altitude rules:
- Each segment starts at the end altitude of the segment before it (the first starts at 0 m, the field).
- A level segment (vertical speed 0) ends at its start altitude.
- A climbing or descending segment stores an end altitude. Its time is whatever is needed to get
  there at the selected vertical speed. Changing the altitude therefore changes the time, fraction
  and distance.
- Editing a climbing/descending segment's time, fraction or distance (or its vertical speed) does the
  reverse: the end altitude follows from the new time.

Ground-roll segments are timed by the takeoff run itself: accelerating evenly from rest to the liftoff
speed over the ground run S_g takes t = 2 * S_g / V_liftoff, and the distance is S_g.
"""
import math

import streamlit as st

from uav.state import get_effective_target_time, get_takeoff_speed, get_velocity_dict

SEGMENT_KEY_PREFIXES = [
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
    "seg_alt_start_",
    "seg_alt_actual_",
    "seg_alt_issue_",
]

_LEVEL_EPS = 1e-6


def write_segment_state(seg):
    """Copies a segment dict into the widget keys used by the segment builder."""
    sid = seg["id"]
    st.session_state[f"seg_name_{sid}"] = seg["name"]
    st.session_state[f"seg_vfwd_{sid}"] = seg["v_forward"]
    st.session_state[f"seg_vvert_{sid}"] = seg["v_vert"]
    st.session_state[f"seg_frac_{sid}"] = float(seg.get("time_frac", 0.0))
    st.session_state[f"seg_time_{sid}"] = float(seg.get("time_m", 0.0))
    st.session_state[f"seg_dist_{sid}"] = float(seg.get("distance_m", 0.0))
    st.session_state[f"seg_pbank_{sid}"] = float(seg["pct_banked"])
    st.session_state[f"seg_bank_{sid}"] = float(seg["bank_angle"])
    st.session_state[f"seg_alt_{sid}"] = float(seg["altitude"])
    st.session_state[f"seg_loaded_{sid}"] = bool(seg["loaded"])
    st.session_state[f"seg_ground_{sid}"] = bool(seg["ground_roll"])


def segment_vertical_speed(sid, v_map=None):
    v_map = v_map if v_map is not None else get_velocity_dict()
    return float(v_map.get(st.session_state.get(f"seg_vvert_{sid}", "Zero"), 0.0))


def is_vertical(sid, v_map=None):
    return abs(segment_vertical_speed(sid, v_map)) > _LEVEL_EPS


def is_ground_roll(sid):
    return bool(st.session_state.get(f"seg_ground_{sid}", False))


def liftoff_speed(sid, v_map=None):
    """V_to_avg stands for the takeoff run as a whole, so its liftoff speed is V_to; any other speed is the liftoff speed."""
    v_map = v_map if v_map is not None else get_velocity_dict()
    key = st.session_state.get(f"seg_vfwd_{sid}", "V_to_avg")
    return get_takeoff_speed() if key == "V_to_avg" else abs(float(v_map.get(key, 0.0)))


def _apply_ground_roll(seg, v_map):
    sid = seg["id"]
    s_g = float(st.session_state.get("s_g", 20.0))
    v_lof = liftoff_speed(sid, v_map)
    t_min = 2.0 * s_g / v_lof / 60.0 if v_lof > 0 else 0.0
    set_segment_time(seg, t_min)
    st.session_state[f"seg_dist_{sid}"] = round(s_g, 1)
    seg["distance_m"] = round(s_g, 1)


def is_fixed_time(sid, v_map=None):
    """Segments whose time is set by something other than their fraction (altitude or ground run)."""
    return is_ground_roll(sid) or is_vertical(sid, v_map)


def banked_turn_cases(v_map=None):
    """Turns flown in the mission: one entry per airborne segment that spends time banked."""
    v_map = v_map if v_map is not None else get_velocity_dict()
    cases = []
    for seg in st.session_state.get("mission_segments", []):
        sid = seg["id"]
        bank = float(st.session_state.get(f"seg_bank_{sid}", 0.0))
        pct = float(st.session_state.get(f"seg_pbank_{sid}", 0.0))
        if is_ground_roll(sid) or bank <= 0.0 or pct <= 0.0:
            continue
        speed = abs(float(v_map.get(st.session_state.get(f"seg_vfwd_{sid}"), 0.0)))
        if speed <= 0.0:
            continue
        cases.append({
            "name": st.session_state.get(f"seg_name_{sid}", seg.get("name", "")),
            "V": speed,
            "bank": bank,
            "n": 1.0 / max(math.cos(math.radians(bank)), 0.1),
        })
    return cases


def set_segment_time(seg, t_min):
    """Sets a segment's time and updates its fraction and distance to match."""
    sid = seg["id"]
    eff_t = max(get_effective_target_time(), 1e-4)
    v_fwd = abs(get_velocity_dict().get(st.session_state.get(f"seg_vfwd_{sid}"), 0.0))
    t_min = round(max(0.0, float(t_min)), 3)
    frac = round(t_min / eff_t, 4)
    dist = round(v_fwd * t_min * 60.0, 1)
    st.session_state[f"seg_time_{sid}"] = t_min
    st.session_state[f"seg_frac_{sid}"] = frac
    st.session_state[f"seg_dist_{sid}"] = dist
    seg["time_m"], seg["time_frac"], seg["distance_m"] = t_min, frac, dist


def _find(sid):
    for seg in st.session_state.mission_segments:
        if seg["id"] == sid:
            return seg
    return None


def resolve_altitudes(time_master_sids=()):
    """Walks the mission in order and sets every segment's start and end altitude.

    Climbing/descending segments listed in time_master_sids keep their time and get a new end
    altitude; all other climbing/descending segments keep their end altitude and get a new time.
    """
    v_map = get_velocity_dict()
    h = 0.0
    for seg in st.session_state.mission_segments:
        sid = seg["id"]
        vv = segment_vertical_speed(sid, v_map)
        st.session_state[f"seg_alt_start_{sid}"] = round(h, 1)
        issue = ""

        if is_ground_roll(sid):
            _apply_ground_roll(seg, v_map)
            target = actual = h
        elif abs(vv) <= _LEVEL_EPS:
            target = actual = h
        elif sid in time_master_sids:
            t_min = float(st.session_state.get(f"seg_time_{sid}", 0.0))
            actual = h + vv * t_min * 60.0
            if actual < 0.0:
                actual = 0.0
                set_segment_time(seg, h / abs(vv) / 60.0)
            target = actual
        else:
            target = max(0.0, float(st.session_state.get(f"seg_alt_{sid}", h)))
            t_min = (target - h) / vv / 60.0
            if t_min < 0.0:
                direction = "climbs" if vv > 0 else "descends"
                issue = (
                    f"End altitude {target:.1f} m cannot be reached: the segment starts at {h:.1f} m and {direction}. "
                    "Change the end altitude or the vertical speed."
                )
                t_min = 0.0
                actual = h
            else:
                actual = target
            set_segment_time(seg, t_min)

        target, actual = round(target, 1), round(actual, 1)
        st.session_state[f"seg_alt_{sid}"] = target
        st.session_state[f"seg_alt_actual_{sid}"] = actual
        st.session_state[f"seg_alt_issue_{sid}"] = issue
        seg["altitude"] = target
        h = actual


def sync_all_segments_from_global():
    """Rescales segments after the mission time or a named speed changes.

    Level segments keep their time fraction; climbing/descending segments keep their end altitude.
    """
    eff_t = get_effective_target_time()
    v_map = get_velocity_dict()
    for seg in st.session_state.mission_segments:
        sid = seg["id"]
        if st.session_state.get(f"seg_vfwd_{sid}", seg["v_forward"]) not in v_map:
            st.session_state[f"seg_vfwd_{sid}"] = "V_cruise"
        if st.session_state.get(f"seg_vvert_{sid}", seg["v_vert"]) not in v_map:
            st.session_state[f"seg_vvert_{sid}"] = "Zero"
        frac = float(st.session_state.get(f"seg_frac_{sid}", seg["time_frac"]))
        set_segment_time(seg, frac * eff_t)
    resolve_altitudes()


def on_seg_frac_change(sid):
    seg = _find(sid)
    set_segment_time(seg, float(st.session_state[f"seg_frac_{sid}"]) * get_effective_target_time())
    resolve_altitudes(time_master_sids={sid})


def on_seg_time_change(sid):
    seg = _find(sid)
    set_segment_time(seg, float(st.session_state[f"seg_time_{sid}"]))
    resolve_altitudes(time_master_sids={sid})


def on_seg_dist_change(sid):
    seg = _find(sid)
    v_fwd = abs(get_velocity_dict().get(st.session_state[f"seg_vfwd_{sid}"], 0.0))
    if v_fwd > 0:
        d_m = float(st.session_state[f"seg_dist_{sid}"])
        set_segment_time(seg, d_m / v_fwd / 60.0)
        st.session_state[f"seg_dist_{sid}"] = d_m
        seg["distance_m"] = d_m
        resolve_altitudes(time_master_sids={sid})


def on_seg_vfwd_change(sid):
    seg = _find(sid)
    seg["v_forward"] = st.session_state[f"seg_vfwd_{sid}"]
    set_segment_time(seg, float(st.session_state[f"seg_time_{sid}"]))
    if is_ground_roll(sid):
        resolve_altitudes()


def on_seg_ground_change(sid):
    seg = _find(sid)
    seg["ground_roll"] = is_ground_roll(sid)
    resolve_altitudes(time_master_sids={sid})


def on_seg_vvert_change(sid):
    seg = _find(sid)
    seg["v_vert"] = st.session_state[f"seg_vvert_{sid}"]
    resolve_altitudes(time_master_sids={sid})


def on_seg_alt_change(sid):
    resolve_altitudes()


def add_mission_segment():
    sid = int(st.session_state.get("next_seg_id", len(st.session_state.mission_segments)))
    st.session_state.next_seg_id = sid + 1
    prev_alt = 0.0
    if st.session_state.mission_segments:
        last = st.session_state.mission_segments[-1]["id"]
        prev_alt = float(st.session_state.get(f"seg_alt_actual_{last}", 0.0))
    new_seg = {
        "id": sid,
        "name": f"Segment {len(st.session_state.mission_segments) + 1}",
        "v_forward": "V_cruise",
        "v_vert": "Zero",
        "time_frac": 0.05,
        "pct_banked": 0.0,
        "bank_angle": 0.0,
        "altitude": prev_alt,
        "loaded": False,
        "ground_roll": False,
    }
    st.session_state.mission_segments.append(new_seg)
    write_segment_state(new_seg)
    set_segment_time(new_seg, new_seg["time_frac"] * get_effective_target_time())
    resolve_altitudes()


def remove_mission_segment(sid):
    st.session_state.mission_segments = [
        s for s in st.session_state.mission_segments if s["id"] != sid
    ]
    for prefix in SEGMENT_KEY_PREFIXES:
        st.session_state.pop(f"{prefix}{sid}", None)
    resolve_altitudes()


def normalize_time_fractions():
    """Scales the level segments so all fractions add up to 1.

    Climbing/descending segments keep their end altitude and ground-roll segments keep the time of
    the takeoff run. If those alone already use the whole mission, every other segment is scaled instead.
    """
    segs = st.session_state.mission_segments
    v_map = get_velocity_dict()
    eff_t = get_effective_target_time()
    fixed = sum(float(st.session_state[f"seg_frac_{s['id']}"]) for s in segs if is_fixed_time(s["id"], v_map))
    level = [s for s in segs if not is_fixed_time(s["id"], v_map)]
    level_sum = sum(float(st.session_state[f"seg_frac_{s['id']}"]) for s in level)

    if level and level_sum > 0 and fixed < 1.0:
        scale = (1.0 - fixed) / level_sum
        for s in level:
            set_segment_time(s, float(st.session_state[f"seg_frac_{s['id']}"]) * scale * eff_t)
        resolve_altitudes()
    else:
        total = fixed + level_sum
        if total <= 0:
            return
        for s in segs:
            set_segment_time(s, float(st.session_state[f"seg_frac_{s['id']}"]) / total * eff_t)
        resolve_altitudes(time_master_sids={s["id"] for s in segs})
