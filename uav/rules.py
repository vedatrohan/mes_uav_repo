"""Competition rules from the RBS (requirement breakdown) that this tool can check.

Only rules set by the competition are here, not the team's own design targets. Update the numbers in
COMPETITION when the rules change.

Task 1 (YARIŞMA-05) is built automatically from the design: a figure-eight around two poles, flown
without payload at V_cruise and the Task 1 bank angle, for as many laps as fit in the task time.
Task 2 (YARIŞMA-06) is the mission in the segment builder.
"""
import math

from uav.engine import evaluate

COMPETITION = {
    "mtow_max_kg": 4.00,          # FİZ-01
    "takeoff_max_m": 350.0,       # YARIŞMA-11
    "max_altitude_m": 120.0,      # YARIŞMA-08
    "area_m": (200.0, 300.0),     # YARIŞMA-07 (width, length)
    "wind_kmh": 25.0,             # YARIŞMA-09
    "task1_time_min": 5.0,        # YARIŞMA-05-02
    "task1_pole_spacing_m": 150.0,  # YARIŞMA-05
    "task2_time_min": 10.0,       # YARIŞMA-06-01
}
APPROACH_FACTOR = 1.3  # approach speed / stall speed for the automatic Task 1 landing
WIND_SPEED_FACTOR = 2.0  # airspeed >= 2 x wind keeps the ground speed into wind at least half the airspeed


def turn_radius(v, bank_deg, g=9.80665):
    return v**2 / (g * math.tan(math.radians(bank_deg))) if bank_deg > 0 else float("inf")


def figure_eight(v, bank_deg, spacing):
    """Lap of a figure-eight around two poles: circles of the turn radius joined by crossing tangents."""
    r = turn_radius(v, bank_deg)
    if 2.0 * r >= spacing:
        return {"radius": r, "lap_m": 4.0 * math.pi * r, "turn_share": 1.0, "fits_poles": False,
                "length_m": spacing + 2.0 * r, "width_m": 2.0 * r}
    beta = math.asin(2.0 * r / spacing)
    straight = math.sqrt(spacing**2 - 4.0 * r**2)
    arcs = 2.0 * r * (math.pi + 2.0 * beta)
    return {"radius": r, "lap_m": 2.0 * straight + arcs, "turn_share": arcs / (2.0 * straight + arcs),
            "fits_poles": True, "length_m": spacing + 2.0 * r, "width_m": 2.0 * r}


def task1_mission(design):
    """Task 1 segment definitions and figure-eight geometry."""
    inputs = design["inputs"]
    v, bank = float(inputs["v_cruise"]), float(inputs["t1_bank"])
    fig = figure_eight(v, bank, COMPETITION["task1_pole_spacing_m"])
    defs = [
        {"name": "Takeoff", "v_forward": "V_to_avg", "v_vert": "Zero", "time_frac": 0.0, "end_alt": 0.0,
         "pct_banked": 0.0, "bank_angle": 0.0, "loaded": False, "ground_roll": True},
        {"name": "Climb", "v_forward": "V_climb", "v_vert": "V_vert_climb", "time_frac": 0.0,
         "end_alt": float(inputs["t1_altitude"]), "pct_banked": 0.0, "bank_angle": 0.0, "loaded": False,
         "ground_roll": False},
        {"name": "Figure-eight laps", "v_forward": "V_cruise", "v_vert": "Zero", "time_frac": 0.0,
         "end_alt": float(inputs["t1_altitude"]), "pct_banked": fig["turn_share"] * 100.0, "bank_angle": bank,
         "loaded": False, "ground_roll": False},
        {"name": "Descent & landing", "v_forward": "V_approach_t1", "v_vert": "V_descent", "time_frac": 0.0,
         "end_alt": 0.0, "pct_banked": 0.0, "bank_angle": 0.0, "loaded": False, "ground_roll": False},
    ]
    return defs, fig


def evaluate_task1(design):
    """Runs Task 1: fills the task time (divided by the mission time FoS) with figure-eight laps."""
    inputs = design["inputs"]
    d = dict(design, custom_speeds=dict(design.get("custom_speeds") or {},
                                         V_approach_t1=APPROACH_FACTOR * float(inputs["v_stall"])))
    defs, fig = task1_mission(d)
    first = evaluate(d, segments=defs)
    other_min = sum(p["time_min"] for p in first["physics"] if p["name"] != "Figure-eight laps")
    window = COMPETITION["task1_time_min"] / float(inputs["time_fos"])
    laps_min = max(0.0, window - other_min)
    eff_t = float(inputs["target_flight_time"]) / float(inputs["time_fos"])
    defs[2]["time_frac"] = laps_min / eff_t
    res = evaluate(d, segments=defs)
    laps = laps_min * 60.0 * float(inputs["v_cruise"]) / fig["lap_m"] if fig["lap_m"] > 0 else 0.0
    res["task1"] = dict(fig, laps=laps, laps_min=laps_min, window_min=window)
    return res


def _status(ok, warn=False):
    return "PASS" if ok else ("WARN" if warn else "FAIL")


def check_requirements(design, task2, task1, sheet_mtow_kg=None):
    """Returns rows: code, requirement, value, status (PASS / WARN / FAIL)."""
    c = COMPETITION
    inputs = design["inputs"]
    rows = []

    mtow = float(inputs["target_mtow"])
    masses = [f"design {mtow:.2f} kg"] + ([f"mass sheet {sheet_mtow_kg:.2f} kg"] if sheet_mtow_kg else [])
    heaviest = max([mtow] + ([sheet_mtow_kg] if sheet_mtow_kg else []))
    rows.append(("FİZ-01", f"Loaded takeoff mass ≤ {c['mtow_max_kg']:.2f} kg", ", ".join(masses),
                 _status(heaviest <= c["mtow_max_kg"])))

    s_g = float(inputs["s_g"])
    to_fail = any(lvl == "fail" for res in (task2, task1) for p, ch in zip(res["physics"], res["checks"])
                  if p["ground"] for lvl, _ in ch)
    rows.append(("YARIŞMA-11", f"Takeoff run ≤ {c['takeoff_max_m']:.0f} m",
                 f"ground run S_g = {s_g:.0f} m, takeoff thrust {'not enough' if to_fail else 'enough'}",
                 _status(s_g <= c["takeoff_max_m"] and not to_fail)))

    max_alt = max(max(p["alt_end"] for p in res["physics"]) for res in (task2, task1))
    rows.append(("YARIŞMA-08", f"Altitude ≤ {c['max_altitude_m']:.0f} m", f"highest {max_alt:.0f} m",
                 _status(max_alt <= c["max_altitude_m"])))

    width, length = c["area_m"]
    turns = [(p["name"], p["V_op"], s["bank_angle"]) for res in (task2, task1)
             for p, s in zip(res["physics"], res["specs"]) if not p["ground"] and s.get("pct_banked", 0) > 0]
    widest = max(turns, key=lambda t: turn_radius(t[1], t[2]), default=None)
    t1 = task1["task1"]
    dia = 2.0 * turn_radius(widest[1], widest[2]) if widest else 0.0
    fits = dia <= width and t1["length_m"] <= length
    rows.append(("YARIŞMA-07", f"Stay inside the {width:.0f} × {length:.0f} m area",
                 f"widest turn {dia:.0f} m ({widest[0]}), figure-eight {t1['length_m']:.0f} × {t1['width_m']:.0f} m"
                 if widest else "no turns", _status(fits)))

    s1 = task1["summary"]
    t1_ok = t1["laps"] >= 1.0 and t1["fits_poles"] and s1["feasible"]
    reasons = []
    if not t1["fits_poles"]:
        reasons.append("turn too wide for the poles")
    if s1["fails"]:
        reasons.append(f"{s1['fails']} FAIL check(s)")
    if not task1["energy"]["reserve_ok"]:
        reasons.append("battery below reserve")
    rows.append(("YARIŞMA-05, 05-01, 05-02",
                 f"Task 1: figure-eight around poles {c['task1_pole_spacing_m']:.0f} m apart, no payload, "
                 f"≤ {c['task1_time_min']:.0f} min",
                 f"{t1['laps']:.1f} laps of {t1['lap_m']:.0f} m in {s1['mission_min']:.1f} min, "
                 f"{s1['battery_used_pct']:.0f}% battery" + (f" ({', '.join(reasons)})" if reasons else ""),
                 _status(t1_ok)))

    s2 = task2["summary"]
    rows.append(("YARIŞMA-06-01", f"Task 2 within {c['task2_time_min']:.0f} min",
                 f"mission {s2['mission_min']:.1f} min", _status(s2["mission_min"] <= c["task2_time_min"] + 1e-6)))

    loaded = [bool(s.get("loaded")) for s in task2["specs"]]
    first_drop = loaded.index(False) if False in loaded else None
    reloaded = first_drop is not None and any(loaded[first_drop:])
    payload = float(inputs["payload_mass_kg"])
    carries = payload > 0 and loaded and loaded[0] and first_drop is not None and not reloaded
    note = (f"payload {payload:.2f} kg, dropped in '{task2['specs'][first_drop]['name']}'" if first_drop is not None
            else f"payload {payload:.2f} kg, never dropped")
    if reloaded:
        note += "; a segment after the drop is marked loaded"
    rows.append(("YARIŞMA-06, YÜK-01", "Task 2: take off with the payload and drop it", note, _status(carries)))

    reasons = []
    if s2["fails"]:
        reasons.append(f"{s2['fails']} FAIL check(s)")
    if not task2["energy"]["reserve_ok"]:
        reasons.append("battery below reserve")
    rows.append(("YARIŞMA-01", "Each task flown on one battery charge (only the battery may change between tasks)",
                 f"Task 1 uses {s1['battery_used_pct']:.0f}%, Task 2 uses {s2['battery_used_pct']:.0f}% "
                 f"(reserve {float(inputs['reserve_soc']):.0f}%)" + (f"; Task 2: {', '.join(reasons)}" if reasons else ""),
                 _status(task1["energy"]["reserve_ok"] and s2["feasible"])))

    wind = c["wind_kmh"] / 3.6
    slowest = min(((p["V_op"], p["name"]) for res in (task2, task1) for p in res["physics"] if not p["ground"]),
                  default=(0.0, ""))
    rows.append(("YARIŞMA-09", f"Operable in winds up to {c['wind_kmh']:.0f} km/h ({wind:.1f} m/s)",
                 f"slowest airspeed {slowest[0]:.1f} m/s ({slowest[1]}); rule of thumb ≥ {WIND_SPEED_FACTOR:.0f} × wind "
                 f"= {WIND_SPEED_FACTOR * wind:.1f} m/s", _status(slowest[0] >= WIND_SPEED_FACTOR * wind, warn=True)))
    return rows
