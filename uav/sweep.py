"""Parameter sweep: change one input over a range and record the key results of both tasks."""
import copy

import numpy as np
import pandas as pd

from uav.config import INPUT_LIMITS
from uav.engine import evaluate
from uav.rules import check_requirements, evaluate_task1

# input key: (label, integer?)
PARAMETERS = {
    "ar": ("Aspect ratio AR", False),
    "v_cruise": ("Cruise speed V_cruise (m/s)", False),
    "v_stall": ("Stall speed V_stall (m/s)", False),
    "cl_max_est": ("Wing CL_max", False),
    "target_mtow": ("MTOW (kg)", False),
    "payload_mass_kg": ("Payload mass (kg)", False),
    "cd0_active": ("Parasite drag CD0", False),
    "batt_cap": ("Battery capacity (mAh)", True),
    "batt_s": ("Battery cells (S)", True),
    "climb_rate": ("Climb rate (m/s)", False),
    "k_to": ("Takeoff factor V_to / V_stall", False),
    "s_g": ("Ground run S_g (m)", False),
    "avionics_power": ("Avionics power (W)", False),
    "esc_max_current": ("ESC max current (A)", False),
    "x_le_wing": ("Wing leading edge X_LE (mm)", False),
    "l_h": ("Horizontal tail arm l_H (m)", False),
    "v_h": ("Horizontal tail volume V_H", False),
    "t1_bank": ("Task 1 bank angle (°)", False),
    "rho": ("Air density (kg/m³)", False),
}


def default_range(key, current):
    lo, hi = INPUT_LIMITS.get(key, (None, None))
    a, b = current * 0.6, current * 1.4
    if key == "batt_s":
        a, b = max(1, current - 2), current + 2
    if lo is not None:
        a = max(a, lo)
    if hi is not None:
        b = min(b, hi)
    return a, b


def values(key, lo, hi, n):
    is_int = PARAMETERS[key][1]
    vals = np.linspace(lo, hi, n)
    return sorted(set(int(round(v)) for v in vals)) if is_int else [float(v) for v in vals]


def run(design, key, vals, sheet_mtow=None, progress=None):
    rows = []
    for i, v in enumerate(vals):
        d = copy.deepcopy(design)
        d["inputs"][key] = v
        t2 = evaluate(d, iterate=True)
        d["eta"] = t2["eta"]
        t1 = evaluate_task1(d)
        req = check_requirements(d, t2, t1, sheet_mtow)
        s1, s2 = t1["summary"], t2["summary"]
        rows.append({
            "value": v,
            "Wing area S (m²)": t2["sizing"]["s_req"], "Span b (m)": t2["wing"]["span"],
            "Required power (W)": t2["sizing"]["power_w"], "P/W (W/kg)": t2["sizing"]["pw_design"],
            "Governing phase": t2["sizing"]["governing"],
            "Task 2 battery (%)": s2["battery_used_pct"], "Task 1 battery (%)": s1["battery_used_pct"],
            "Task 2 energy (Wh)": t2["energy"]["total_wh"], "Task 1 laps": t1["task1"]["laps"],
            "Peak motor current (A)": max(s1["max_motor_current"], s2["max_motor_current"]),
            "Takeoff throttle (%)": s2["takeoff_throttle"] * 100.0,
            "Min stall margin (V/Vs)": min(s1["min_stall_ratio"], s2["min_stall_ratio"]),
            "SM before drop (% MAC)": t2["stability"]["sm_before"], "SM after drop (% MAC)": t2["stability"]["sm_after"],
            "FAIL checks": s1["fails"] + s2["fails"],
            "Requirements passed": sum(r[3] == "PASS" for r in req), "Requirements": len(req),
            "Feasible": s1["feasible"] and s2["feasible"] and all(r[3] != "FAIL" for r in req),
        })
        if progress:
            progress((i + 1) / len(vals))
    return pd.DataFrame(rows)
