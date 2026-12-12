"""Builds an engine design (see uav/engine.py) from the page's current state."""
import copy

import streamlit as st

from uav.segments import is_ground_roll, is_vertical
from uav.state import INPUT_DEFAULTS, get_velocity_dict


def segment_definitions():
    """The mission builder's segments as engine definitions."""
    ss = st.session_state
    v_map = get_velocity_dict()
    defs = []
    for seg in ss.get("mission_segments", []):
        sid = seg["id"]
        defs.append({
            "id": sid,
            "name": ss.get(f"seg_name_{sid}", seg.get("name", "")),
            "v_forward": ss.get(f"seg_vfwd_{sid}", "V_cruise"),
            "v_vert": ss.get(f"seg_vvert_{sid}", "Zero"),
            "time_frac": float(ss.get(f"seg_frac_{sid}", 0.0)),
            "end_alt": float(ss.get(f"seg_alt_{sid}", 0.0)),
            "pct_banked": float(ss.get(f"seg_pbank_{sid}", 0.0)),
            "bank_angle": float(ss.get(f"seg_bank_{sid}", 0.0)),
            "loaded": bool(ss.get(f"seg_loaded_{sid}", False)),
            "ground_roll": is_ground_roll(sid),
            "vertical": is_vertical(sid, v_map),
        })
    return defs


def current_design(ctx):
    """Everything the engine needs, from session state and the values Stage 3 and the mass sheet resolved."""
    ss = st.session_state
    inputs = {key: ss.get(key, default) for key, default in INPUT_DEFAULTS.items()}
    return {
        "inputs": inputs,
        "motor": {"kv": ctx["active_kv"], "ir_mohm": ctx["active_ir_mohm"], "i0_a": ctx["active_i0_a"],
                  "max_current_a": ctx["active_max_amp"], "max_power_w": ctx["active_max_power"]},
        "prop": {"dia_in": ctx["active_prop_dia_inch"], "ct": list(ctx["ct_coeffs"]), "cp": list(ctx["cp_coeffs"]),
                 "generic": ctx["prop_is_generic"]},
        "custom_speeds": dict(ss.get("custom_speeds", {})),
        "eta": {k: float(ss.get(k, d)) for k, d in (("eta_cruise", 0.72), ("eta_climb", 0.65), ("eta_to", 0.50))},
        "x_cg_mm": ctx["x_cg_mm"], "x_cg_after_drop_mm": ctx["x_cg_after_drop_mm"], "cg_known": ctx["cg_from_sheet"],
        "segments": segment_definitions(),
        "labels": {"motor": ss.get("motor_choice") if ss.get("motor_type") == "Database" else "Custom motor",
                   "prop": ss.get("prop_choice") if ss.get("prop_type") == "Database" else "Custom propeller"},
    }


def with_inputs(design, **changes):
    """A copy of the design with some inputs changed."""
    new = copy.deepcopy(design)
    new["inputs"].update(changes)
    return new


def segment_specs_from_state():
    """The builder's segments with the times and altitudes the page already resolved (for Stages 4 and energy)."""
    ss = st.session_state
    specs = []
    for d in segment_definitions():
        sid = d["id"]
        start = float(ss.get(f"seg_alt_start_{sid}", 0.0))
        specs.append(dict(d, alt_start=start, alt_end=float(ss.get(f"seg_alt_actual_{sid}", start)),
                          time_min=float(ss.get(f"seg_time_{sid}", 0.0)),
                          alt_issue=ss.get(f"seg_alt_issue_{sid}", "")))
    return specs
