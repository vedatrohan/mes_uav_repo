"""Saving and loading complete design configurations as JSON.

A configuration holds every input on the page (by widget key), the motor and propeller
selections, the custom speeds and the mission segments. Values that the page calculates
(wing area, efficiencies fed back from Stage 4, ...) are not stored; they are recalculated
after loading.

Loading must happen in a widget callback, before the page's widgets are drawn.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from uav.segments import (
    SEGMENT_KEY_PREFIXES,
    resolve_altitudes,
    set_segment_time,
    write_segment_state,
)
from uav.state import INPUT_DEFAULTS, SELECTION_KEYS, get_velocity_dict

CONFIG_FORMAT = "mes-uav-config"
CONFIG_VERSION = 1
PRESET_DIR = Path(__file__).resolve().parents[1] / "configs"

# (min, max) of inputs whose widgets have limits; None means no limit on that side.
INPUT_LIMITS = {
    "target_mtow": (0.1, None), "payload_mass_kg": (0.0, None), "v_stall": (1.0, None),
    "k_to": (1.0, 1.5), "v_climb": (1.0, None), "v_cruise": (1.0, None), "climb_rate": (0.0, None),
    "v_descent": (-15.0, 0.0), "s_g": (1.0, None), "runway_friction": (0.0, 1.0),
    "cl_max_est": (0.1, None), "rho": (0.1, None),
    "g": (1.0, None), "cd0_active": (0.001, None), "cd_to": (0.001, None), "cl_to": (0.01, None),
    "target_flight_time": (1.0, None), "time_fos": (1.0, 3.0), "eta_motor_esc": (0.70, 0.95),
    "ar": (4.0, 12.0), "batt_s": (1, 14), "batt_cap": (100, 50000), "c_motor_kv": (10.0, None),
    "c_motor_weight": (1.0, None), "c_motor_max_amp": (1.0, None), "c_motor_max_power": (1.0, None),
    "c_motor_ir": (1.0, None), "c_motor_i0": (0.0, None), "eta_esc": (0.70, 1.0), "esc_max_current": (1.0, None),
    "c_prop_dia": (1.0, None), "c_prop_pitch": (1.0, None), "reserve_soc": (0.0, 40.0),
    "avionics_power": (0.0, None), "taper_ratio": (0.2, 1.0), "re_tip_threshold": (50000, 300000),
    "l_h": (0.40, 1.20), "v_h": (0.40, 0.85), "ar_h": (2.0, 8.0), "taper_h": (0.30, 1.00),
    "l_v": (0.40, 1.20), "v_v": (0.020, 0.060), "ar_v": (0.8, 4.0), "taper_v": (0.30, 1.00),
    "tail_eff": (0.20, 0.70), "t1_altitude": (5.0, 500.0), "t1_bank": (5.0, 70.0), "fuse_len": (0.1, None), "fuse_dia": (0.01, None),
    "boom_len": (0.0, None), "boom_dia": (0.001, None), "wing_q": (1.0, 1.6), "tail_q": (1.0, 1.3),
    "misc_drag_pct": (0.0, 60.0), "cd_min_wing": (0.001, None), "cd_min_tail": (0.001, None),
    **{f"gear_{i}": (0.0, None) for i in range(8)},
}
# Stage 2 propeller efficiencies fed back from Stage 4. Saved so a loaded design reproduces exactly.
FEEDBACK_KEYS = {"eta_cruise": 0.72, "eta_climb": 0.65, "eta_to": 0.50}
MESSAGE_KEY = "config_message"

# Inputs that older configuration files may contain but the tool no longer uses.
REMOVED_INPUTS = {"bank_angle", "n_turn", "cf_fuse"}

CHOICE_OPTIONS = {"motor_type": ("Database", "Custom"), "prop_type": ("Database", "Custom")}
SM_LIMITS = (-5.0, 35.0)


def _plain(value):
    """Converts numpy scalars and tuples so the value can be written as JSON."""
    if isinstance(value, tuple):
        return [_plain(v) for v in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def export_config(name):
    """Returns the current page state as a configuration dict."""
    ss = st.session_state
    inputs = {key: _plain(ss.get(key, default)) for key, default in INPUT_DEFAULTS.items()}
    selections = {key: ss[key] for key in SELECTION_KEYS if ss.get(key) is not None}

    segments = []
    for seg in ss.get("mission_segments", []):
        sid = seg["id"]
        segments.append({
            "name": ss.get(f"seg_name_{sid}", seg.get("name", "")),
            "v_forward": ss.get(f"seg_vfwd_{sid}", seg.get("v_forward", "V_cruise")),
            "v_vert": ss.get(f"seg_vvert_{sid}", seg.get("v_vert", "Zero")),
            "time_min": float(ss.get(f"seg_time_{sid}", 0.0)),
            "end_altitude_m": float(ss.get(f"seg_alt_{sid}", 0.0)),
            "pct_banked": float(ss.get(f"seg_pbank_{sid}", 0.0)),
            "bank_angle": float(ss.get(f"seg_bank_{sid}", 0.0)),
            "loaded": bool(ss.get(f"seg_loaded_{sid}", False)),
            "ground_roll": bool(ss.get(f"seg_ground_{sid}", False)),
        })

    return {
        "format": CONFIG_FORMAT,
        "version": CONFIG_VERSION,
        "name": name,
        "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": inputs,
        "selections": selections,
        "feedback": {key: float(ss.get(key, default)) for key, default in FEEDBACK_KEYS.items()},
        "custom_speeds": {k: float(v) for k, v in ss.get("custom_speeds", {}).items()},
        "segments": segments,
    }


def config_to_json(cfg):
    return json.dumps(cfg, indent=2, ensure_ascii=False)


def parse_config(text):
    """Parses JSON text and checks that it is a configuration. Raises ValueError with a readable message."""
    try:
        cfg = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"The file is not valid JSON ({e.msg}, line {e.lineno}).") from e
    if not isinstance(cfg, dict) or cfg.get("format") != CONFIG_FORMAT:
        raise ValueError("The file is not a configuration saved by this tool.")
    if int(cfg.get("version", 0)) > CONFIG_VERSION:
        raise ValueError("The file was saved by a newer version of this tool.")
    return cfg


def _coerce(key, value, notes):
    default = INPUT_DEFAULTS[key]
    try:
        if key == "sm_range":
            lo, hi = sorted(float(v) for v in value)
            clamped = (max(SM_LIMITS[0], lo), min(SM_LIMITS[1], hi))
            if clamped != (lo, hi):
                notes.append(f"sm_range adjusted to {clamped} to fit its slider.")
            return clamped
        if key in CHOICE_OPTIONS:
            if value not in CHOICE_OPTIONS[key]:
                notes.append(f"{key} = {value!r} is not an option; kept {default!r}.")
                return default
            return value
        if isinstance(default, bool):
            return bool(value)
        if isinstance(default, int):
            value = int(round(float(value)))
        else:
            value = float(value)
    except (TypeError, ValueError):
        notes.append(f"{key} = {value!r} is not a valid value; kept the default {default!r}.")
        return default

    lo, hi = INPUT_LIMITS.get(key, (None, None))
    clamped = value
    if lo is not None and clamped < lo:
        clamped = lo
    if hi is not None and clamped > hi:
        clamped = hi
    if clamped != value:
        notes.append(f"{key} = {value:g} is outside its allowed range; set to {clamped:g}.")
    return clamped


def apply_config(cfg):
    """Loads a configuration into the session. Returns a list of notes about values that had to be changed."""
    ss = st.session_state
    notes = []

    inputs = cfg.get("inputs", {})
    for key in INPUT_DEFAULTS:
        if key in inputs:
            ss[key] = _coerce(key, inputs[key], notes)
    unknown = sorted(set(inputs) - set(INPUT_DEFAULTS) - REMOVED_INPUTS)
    if unknown:
        notes.append(f"Ignored unknown inputs: {', '.join(unknown)}.")

    if ss["payload_mass_kg"] > ss["target_mtow"]:
        notes.append(f"Payload {ss['payload_mass_kg']:g} kg is more than MTOW; set to {ss['target_mtow']:g} kg.")
        ss["payload_mass_kg"] = ss["target_mtow"]

    for key in SELECTION_KEYS:
        if key in cfg.get("selections", {}):
            ss[key] = str(cfg["selections"][key])
        else:
            ss.pop(key, None)

    for key, default in FEEDBACK_KEYS.items():
        try:
            ss[key] = min(1.0, max(0.05, float(cfg.get("feedback", {}).get(key, default))))
        except (TypeError, ValueError):
            ss[key] = default

    speeds = {}
    for k, v in cfg.get("custom_speeds", {}).items():
        try:
            speeds[str(k)] = float(v)
        except (TypeError, ValueError):
            notes.append(f"Custom speed {k!r} has an invalid value and was skipped.")
    ss["custom_speeds"] = speeds

    segments = cfg.get("segments")
    if segments:
        _load_segments(segments, notes)
    return notes


def _load_segments(segments, notes):
    ss = st.session_state
    for seg in ss.get("mission_segments", []):
        for prefix in SEGMENT_KEY_PREFIXES:
            ss.pop(f"{prefix}{seg['id']}", None)

    v_map = get_velocity_dict()
    new_segments = []
    for sid, raw in enumerate(segments):
        name = str(raw.get("name", f"Segment {sid + 1}"))
        v_fwd = raw.get("v_forward", "V_cruise")
        v_vert = raw.get("v_vert", "Zero")
        if v_fwd not in v_map:
            notes.append(f"Segment {name}: speed {v_fwd!r} does not exist; using V_cruise.")
            v_fwd = "V_cruise"
        if v_vert not in v_map:
            notes.append(f"Segment {name}: speed {v_vert!r} does not exist; using Zero.")
            v_vert = "Zero"
        seg = {
            "id": sid,
            "name": name,
            "v_forward": v_fwd,
            "v_vert": v_vert,
            "time_frac": 0.0,
            "pct_banked": min(100.0, max(0.0, float(raw.get("pct_banked", 0.0)))),
            "bank_angle": min(75.0, max(0.0, float(raw.get("bank_angle", 0.0)))),
            "altitude": max(0.0, float(raw.get("end_altitude_m", 0.0))),
            "loaded": bool(raw.get("loaded", False)),
            "ground_roll": bool(raw.get("ground_roll", False)),
        }
        new_segments.append(seg)

    ss["mission_segments"] = new_segments
    ss["next_seg_id"] = len(new_segments)
    for seg, raw in zip(new_segments, segments):
        write_segment_state(seg)
        set_segment_time(seg, max(0.0, float(raw.get("time_min", 0.0))))
    # Climb/descent segments keep their saved end altitude; their time follows from it.
    resolve_altitudes()


def add_config_note(note):
    """Adds a note to the configuration message shown in the sidebar (used when a loaded value cannot be used)."""
    ss = st.session_state
    level, text, notes = ss.get(MESSAGE_KEY, ("warning", "The loaded configuration needed changes.", []))
    if note not in notes:
        notes = list(notes) + [note]
    ss[MESSAGE_KEY] = (level, text, notes)


def list_presets():
    """Returns {display name: path} for the configurations stored in the repository's configs/ folder."""
    if not PRESET_DIR.is_dir():
        return {}
    presets = {}
    for path in sorted(PRESET_DIR.glob("*.json")):
        try:
            cfg = parse_config(path.read_text(encoding="utf-8"))
            presets[cfg.get("name") or path.stem] = path
        except (OSError, ValueError):
            continue
    return presets
