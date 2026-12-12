"""Propulsion shortlist: every database motor with its compatible propellers, on both tasks."""
import copy
import math

import pandas as pd

from uav.engine import evaluate
from uav.parsing import parse_prop_string
from uav.propulsion import find_operating_point
from uav.rules import evaluate_task1

FALLBACK = {"resistance_mohm": 50.0, "no_load_current_a": 1.0, "max_current_a": 30.0, "max_power_w": 400.0}
SORT_OPTIONS = {
    "Lowest Task 2 energy use": ("Task 2 energy (Wh)", True),
    "Lightest motor": ("Motor mass (g)", True),
    "Most static thrust": ("Static T/W", False),
}


def motor_label(row):
    return f"{'' if pd.isna(row.get('maker')) else row['maker']} {row['model']} - {float(row['kv']):g}KV".strip()


def _num(row, field):
    val = row.get(field)
    return float(val) if val is not None and not pd.isna(val) and float(val) > 0 else None


def prop_curve(df_props, name):
    dia, pitch = parse_prop_string(name)
    if dia is None:
        return None
    match = df_props[((df_props["diameter_in"] - dia).abs() < 0.05) & ((df_props["pitch_in"] - pitch).abs() < 0.05)]
    if match.empty:
        return None
    r = match.iloc[0]
    ct = [0.0 if pd.isna(r.get(f"ct_{c}")) else float(r[f"ct_{c}"]) for c in "abcd"]
    cp = [0.0 if pd.isna(r.get(f"cp_{c}")) else float(r[f"cp_{c}"]) for c in "abcd"]
    return {"dia_in": dia, "ct": ct, "cp": cp, "generic": False}


def combinations(design, df_motors, df_props):
    """Yields (motor label, motor dict, motor mass, prop name, prop dict, cell count); also counts skipped props."""
    skipped = 0
    combos = []
    for _, row in df_motors.iterrows():
        kv = _num(row, "kv")
        if kv is None:
            continue
        motor = {"kv": kv, "ir_mohm": _num(row, "resistance_mohm") or FALLBACK["resistance_mohm"],
                 "i0_a": _num(row, "no_load_current_a") or FALLBACK["no_load_current_a"],
                 "max_current_a": _num(row, "max_current_a") or FALLBACK["max_current_a"],
                 "max_power_w": _num(row, "max_power_w") or FALLBACK["max_power_w"]}
        cells = {int(design["inputs"]["batt_s"])}
        rated = _num(row, "cell_count")
        if rated:
            cells.add(int(round(rated)))
        for prop_name in dict.fromkeys(row.get("props") or []):
            prop = prop_curve(df_props, prop_name)
            if prop is None:
                skipped += 1
                continue
            for s in sorted(cells):
                combos.append((motor_label(row), motor, _num(row, "mass_g"), prop_name, prop, s))
    return combos, skipped


def run(design, df_motors, df_props, progress=None):
    combos, skipped = combinations(design, df_motors, df_props)
    rows = []
    mtow_n = float(design["inputs"]["target_mtow"]) * float(design["inputs"]["g"])
    for i, (label, motor, mass, prop_name, prop, cells) in enumerate(combos):
        d = copy.deepcopy(design)
        d["motor"], d["prop"] = motor, prop
        d["inputs"]["batt_s"] = cells
        t2, t1 = evaluate(d), evaluate_task1(d)
        static = find_operating_point(0.1, 1e9, 3.7 * cells, motor["kv"], motor["ir_mohm"], motor["i0_a"],
                                      float(d["inputs"]["eta_esc"]), float(d["inputs"]["rho"]), prop["ct"], prop["cp"],
                                      prop["dia_in"] * 0.0254, i_esc_max=float(d["inputs"]["esc_max_current"]))
        s1, s2 = t1["summary"], t2["summary"]
        problems = []
        for name, res in (("Task 2", t2), ("Task 1", t1)):
            fails = [text.split(":")[0] for seg in res["checks"] for lvl, text in seg if lvl == "fail"]
            if fails:
                problems.append(f"{name}: " + ", ".join(sorted(set(fails))))
            if not res["energy"]["reserve_ok"]:
                problems.append(f"{name}: battery below reserve")
        rows.append({
            "Feasible": s1["feasible"] and s2["feasible"],
            "Motor": label, "Propeller": prop_name, "Cells": f"{cells}S",
            "Motor mass (g)": mass if mass is not None else math.nan,
            "Static T/W": static["T_max"] / mtow_n,
            "Takeoff throttle (%)": s2["takeoff_throttle"] * 100.0,
            "Peak motor current (A)": max(s1["max_motor_current"], s2["max_motor_current"]),
            "Task 2 energy (Wh)": t2["energy"]["total_wh"], "Task 1 energy (Wh)": t1["energy"]["total_wh"],
            "Task 2 battery (%)": s2["battery_used_pct"], "Task 1 battery (%)": s1["battery_used_pct"],
            "Cruise power (W)": s2["main_power"],
            "Problems": "; ".join(problems),
        })
        if progress:
            progress((i + 1) / len(combos))
    return pd.DataFrame(rows), skipped
