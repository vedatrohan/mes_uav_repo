"""Analysis engine: every calculation of the page as plain functions, without Streamlit.

The page sections call these functions to show results, and the requirements check, propulsion
shortlist, parameter sweep and report export call evaluate() to run a whole design without the page.

A "design" is a plain dict (see uav/design.py for how the page builds one):
    inputs      every saved input by widget key (see uav.state.INPUT_DEFAULTS)
    motor       kv, ir_mohm, i0_a, max_current_a, max_power_w
    prop        dia_in, ct, cp, generic
    custom_speeds, eta (Stage 2 propeller efficiencies), x_cg_mm, x_cg_after_drop_mm, cg_known,
    segments    list of segment definitions:
                name, v_forward, v_vert, time_frac (level), end_alt (climb/descent),
                pct_banked, bank_angle, loaded, ground_roll
"""
import math

import numpy as np

from uav.propulsion import find_operating_point

STALL_MARGIN_AIRBORNE = 1.2  # recommended minimum V / V_stall in flight
STALL_MARGIN_LIFTOFF = 1.1  # recommended minimum V_liftoff / V_stall
THROTTLE_WARN = 0.90
PROP_ETA_WARN = 0.85
_LEVEL_EPS = 1e-6


# ----------------------------------------------------------------------------- atmosphere, speeds
def isa_density(rho_field, alt_m):
    return rho_field * ((1.0 - 2.25577e-5 * alt_m) ** 4.2561) if alt_m > 0 else rho_field


def velocity_map(inputs, custom_speeds):
    v_to = float(inputs["k_to"]) * float(inputs["v_stall"])
    v = {
        "Zero": 0.0,
        "V_stall": float(inputs["v_stall"]),
        "V_to": v_to,
        "V_to_avg": round(v_to / math.sqrt(2.0), 3),
        "V_climb": float(inputs["v_climb"]),
        "V_cruise": float(inputs["v_cruise"]),
        "V_vert_climb": float(inputs["climb_rate"]),
        "V_descent": float(inputs["v_descent"]),
    }
    for k, val in (custom_speeds or {}).items():
        try:
            v[str(k)] = float(val)
        except (TypeError, ValueError):
            continue
    return v


def effective_time(inputs):
    return float(inputs["target_flight_time"]) / float(inputs["time_fos"])


# ----------------------------------------------------------------------------- Stage 2
def oswald(ar):
    """Raymer straight-wing Oswald efficiency, limited to 0.85."""
    return float(np.clip(1.78 * (1.0 - 0.045 * (ar**0.68)) - 0.64, 0.1, 0.85))


def turn_cases(segments, v_map):
    """Turns flown in a mission: every airborne segment that spends time banked."""
    cases = []
    for s in segments:
        bank, pct = float(s.get("bank_angle", 0.0)), float(s.get("pct_banked", 0.0))
        if s.get("ground_roll") or bank <= 0.0 or pct <= 0.0:
            continue
        speed = abs(float(v_map.get(s["v_forward"], 0.0)))
        if speed > 0.0:
            cases.append({"name": s["name"], "V": speed, "bank": bank,
                          "n": 1.0 / max(math.cos(math.radians(bank)), 0.1)})
    return cases


def constraint_analysis(inputs, eta, turns):
    """Stage 2: design wing loading at the stall limit and the P/W each phase needs there.

    Returns the design point and a function that gives every constraint curve over a W/S range (Pa).
    """
    rho, g = float(inputs["rho"]), float(inputs["g"])
    v_cruise, v_climb, v_stall = float(inputs["v_cruise"]), float(inputs["v_climb"]), float(inputs["v_stall"])
    k_to = float(inputs["k_to"])
    v_to = k_to * v_stall
    cd0, cl_max = float(inputs["cd0_active"]), float(inputs["cl_max_est"])
    eta_m = float(inputs["eta_motor_esc"])
    ar = float(inputs["ar"])
    e0 = oswald(ar)
    k = 1.0 / (math.pi * ar * e0)

    q_cruise = 0.5 * rho * v_cruise**2
    q_climb = 0.5 * rho * v_climb**2
    ws = 0.5 * rho * v_stall**2 * cl_max
    sin_g = float(np.clip(float(inputs["climb_rate"]) / v_climb, 0.0, 0.95))
    cos_g = math.sqrt(1.0 - sin_g**2)
    s_g, cd_to, cl_to, mu = (float(inputs[x]) for x in ("s_g", "cd_to", "cl_to", "runway_friction"))
    eta_c, eta_cl, eta_to = eta["eta_cruise"], eta["eta_climb"], eta["eta_to"]

    def curves(w):
        w = np.asarray(w, dtype=float)
        v_lof = k_to * np.sqrt(2.0 * w / (rho * cl_max))
        v_avg = v_lof / math.sqrt(2.0)
        q_avg = 0.5 * rho * v_avg**2
        out = {
            "Cruise": ((q_cruise * cd0 / w) + (k * w / q_cruise)) * g * v_cruise / (eta_c * eta_m),
            "Climb": (sin_g + q_climb * cd0 / w + k * cos_g**2 * w / q_climb) * g * v_climb / (eta_cl * eta_m),
            "Takeoff Ground Run": ((v_lof**2) / (2 * g * s_g) + q_avg * cd_to / w
                                   + mu * np.maximum(0.0, 1.0 - q_avg * cl_to / w)) * g * v_avg / (eta_to * eta_m),
        }
        if turn is not None:
            q_t = 0.5 * rho * turn["V"] ** 2
            out["Turn"] = q_t * ((cd0 / w) + w * k * ((turn["n"] / q_t) ** 2)) * g * turn["V"] / (eta_c * eta_m)
        return out

    def turn_pw(case):
        q_t = 0.5 * rho * case["V"] ** 2
        return q_t * ((cd0 / ws) + ws * k * ((case["n"] / q_t) ** 2)) * g * case["V"] / (eta_c * eta_m)

    turn = max(turns, key=turn_pw) if turns else None
    pw = {name: float(np.asarray(val)) for name, val in curves(ws).items()}
    governing = max(pw, key=pw.get)
    mtow = float(inputs["target_mtow"])
    s_req = mtow / (ws / g)
    return {
        "e0": e0, "k": k, "ws_pa": ws, "ws_kgm2": ws / g, "pw": pw, "governing": governing,
        "pw_design": pw[governing], "power_w": mtow * pw[governing], "s_req": s_req, "v_to": v_to,
        "turn": turn, "n_turns": len(turns), "curves": curves,
    }


# ----------------------------------------------------------------------------- geometry, stability
def wing_geometry(inputs, s_req):
    ar = float(inputs["ar"])
    span = math.sqrt(ar * s_req)
    if inputs.get("apply_taper"):
        lam = float(inputs["taper_ratio"])
        c_root = (2.0 / (1.0 + lam)) * math.sqrt(s_req / ar)
        mac = (2.0 / 3.0) * c_root * ((1.0 + lam + lam**2) / (1.0 + lam))
    else:
        lam, c_root = 1.0, s_req / span
        mac = c_root
    x_ac = float(inputs["x_le_wing"]) + 0.25 * mac * 1000.0
    return {"span": span, "c_root": c_root, "c_tip": lam * c_root, "taper": lam, "mac": mac, "x_ac_mm": x_ac}


def tail_geometry(inputs, s_req, mac, span):
    s_h = float(inputs["v_h"]) * s_req * mac / float(inputs["l_h"])
    s_v = float(inputs["v_v"]) * s_req * span / float(inputs["l_v"])
    b_h = math.sqrt(float(inputs["ar_h"]) * s_h)
    b_v = math.sqrt(float(inputs["ar_v"]) * s_v)
    lam_h, lam_v = float(inputs["taper_h"]), float(inputs["taper_v"])
    c_root_h = 2.0 * s_h / (b_h * (1.0 + lam_h))
    c_root_v = 2.0 * s_v / (b_v * (1.0 + lam_v))
    mac_h = (2.0 / 3.0) * c_root_h * ((1.0 + lam_h + lam_h**2) / (1.0 + lam_h))
    return {"s_h": s_h, "s_v": s_v, "b_h": b_h, "b_v": b_v, "c_root_h": c_root_h, "c_tip_h": lam_h * c_root_h,
            "c_root_v": c_root_v, "c_tip_v": lam_v * c_root_v, "mac_h": mac_h}


def stability(inputs, wing, tails, s_req, x_cg, x_cg_after):
    mac_mm = wing["mac"] * 1000.0
    x_np = wing["x_ac_mm"] + float(inputs["l_h"]) * 1000.0 * (tails["s_h"] / s_req) * float(inputs["tail_eff"])
    return {"x_np_mm": x_np, "sm_before": (x_np - x_cg) / mac_mm * 100.0,
            "sm_after": (x_np - x_cg_after) / mac_mm * 100.0}


def spanwise_cl_ratio(span, s_ref, c_root, taper, n=201):
    """Schrenk's approximation: (2y/b, cl(y)/CL) for a straight-tapered wing."""
    eta = np.linspace(0.0, 0.995, n)
    chord = c_root * (1.0 - (1.0 - taper) * eta)
    c_ell = (4.0 * s_ref / (math.pi * span)) * np.sqrt(1.0 - eta**2)
    return eta, 0.5 * (1.0 + c_ell / chord)


# ----------------------------------------------------------------------------- drag buildup
GEAR_COMPONENTS = {
    "Regular wheel and tire": 0.25,
    "Second wheel and tire in tandem": 0.15,
    "Streamlined wheel and tire": 0.18,
    "Wheel and tire with fairing": 0.13,
    "Streamline strut (1/6 < t/c < 1/3)": 0.05,
    "Round strut or wire": 0.30,
    "Flat spring gear leg": 1.40,
    "Fork, bogey, irregular fitting": 1.20,
}


def turbulent_cf(re):
    return 0.455 / (math.log10(re) ** 2.58) if re > 1e3 else 0.0


def body_form_factor(length, dia):
    f = length / dia
    return 1.0 + 60.0 / f**3 + f / 400.0


def drag_buildup(inputs, s_req, mac, s_h, s_v, mac_h):
    """Component drag buildup. Returns (rows, total CD0); see sections/stage9_drag.py for the method."""
    rho, mu, v = float(inputs["rho"]), float(inputs["mu_air"]), float(inputs["v_cruise"])
    re_of = (lambda length: rho * v * length / mu if mu > 0 else 0.0)
    rows = []

    def add(name, re, cf, ff, q, area, cd0, note=""):
        rows.append({"Component": name, "Re": re, "Cf": cf, "FF": ff, "Q": q, "Area (m²)": area, "CD0": cd0,
                     "Note": note})

    fl, fd = float(inputs["fuse_len"]), float(inputs["fuse_dia"])
    re_f = re_of(fl)
    cf_f, ff_f, sw_f = turbulent_cf(re_f), body_form_factor(fl, fd), 3.4 * 0.8 * fl * fd
    add("Fuselage / pod", re_f, cf_f, ff_f, 1.0, sw_f, cf_f * ff_f * sw_f / s_req, "wetted")
    bl, bd = float(inputs["boom_len"]), float(inputs["boom_dia"])
    if bl > 0:
        re_b = re_of(bl)
        cf_b, ff_b, sw_b = turbulent_cf(re_b), body_form_factor(bl, bd), math.pi * bd * bl
        add("Tail boom", re_b, cf_b, ff_b, 1.0, sw_b, cf_b * ff_b * sw_b / s_req, "wetted")
    wq, tq = float(inputs["wing_q"]), float(inputs["tail_q"])
    add("Wing", re_of(mac), None, None, wq, s_req, float(inputs["cd_min_wing"]) * wq, "planform, airfoil cd_min")
    add("Tails (H + V)", re_of(mac_h), None, None, tq, s_h + s_v,
        float(inputs["cd_min_tail"]) * tq * (s_h + s_v) / s_req, "planform, airfoil cd_min")
    gear_dq = sum(float(inputs[f"gear_{i}"]) * dq for i, dq in enumerate(GEAR_COMPONENTS.values()))
    add("Landing gear", None, None, None, None, None, gear_dq / s_req, "D/q table")
    comp = sum(r["CD0"] for r in rows)
    pct = float(inputs["misc_drag_pct"])
    add("Excrescences & leakage", None, None, None, None, None, comp * pct / 100.0, f"{pct:.0f}% of the components")
    return rows, comp * (1.0 + pct / 100.0), gear_dq


# ----------------------------------------------------------------------------- mission
def resolve_mission(defs, v_map, eff_t, s_g, v_to):
    """Times and altitudes of a mission from its segment definitions (the same rules as the segment builder).

    Level segments: time = fraction x effective time. Climb/descent: time to reach the end altitude.
    Ground roll: t = 2 S_g / V_liftoff.
    """
    h, out = 0.0, []
    for d in defs:
        vv = float(v_map.get(d["v_vert"], 0.0))
        spec = dict(d, alt_start=h, alt_issue="")
        if d.get("ground_roll"):
            v_lof = v_to if d["v_forward"] == "V_to_avg" else abs(float(v_map.get(d["v_forward"], 0.0)))
            spec["time_min"] = 2.0 * s_g / v_lof / 60.0 if v_lof > 0 else 0.0
            end = h
        elif abs(vv) <= _LEVEL_EPS:
            spec["time_min"] = float(d.get("time_frac", 0.0)) * eff_t
            end = h
        else:
            target = max(0.0, float(d.get("end_alt", h)))
            t = (target - h) / vv / 60.0
            if t < 0.0:
                spec["alt_issue"] = (f"End altitude {target:.1f} m cannot be reached: the segment starts at {h:.1f} m "
                                     f"and {'climbs' if vv > 0 else 'descends'}. Change the end altitude or the vertical speed.")
                t, end = 0.0, h
            else:
                end = target
            spec["time_min"] = t
        spec["alt_end"] = end
        out.append(spec)
        h = end
    return out


def segment_physics(spec, v_map, inputs, s_req, k_factor):
    """Required thrust and flight condition of one resolved segment."""
    rho, g = float(inputs["rho"]), float(inputs["g"])
    mtow, payload = float(inputs["target_mtow"]), float(inputs["payload_mass_kg"])
    s_g, cd_to, cl_to, mu = (float(inputs[x]) for x in ("s_g", "cd_to", "cl_to", "runway_friction"))
    cd0, cl_max = float(inputs["cd0_active"]), float(inputs["cl_max_est"])
    v_to = float(inputs["k_to"]) * float(inputs["v_stall"])

    v_fwd_key = spec["v_forward"]
    V_fwd = abs(float(v_map.get(v_fwd_key, 16.0)))
    V_vert = float(v_map.get(spec["v_vert"], 0.0))
    alt_start, alt_end = float(spec["alt_start"]), float(spec["alt_end"])
    rho_alt = isa_density(rho, 0.5 * (alt_start + alt_end))
    mass = mtow if spec.get("loaded", True) else max(0.1, mtow - payload)
    W = mass * g
    out = {"id": spec.get("id"), "name": spec["name"], "V_vert": V_vert, "alt_start": alt_start, "alt_end": alt_end,
           "rho": rho_alt, "mass": mass, "ground": bool(spec.get("ground_roll")), "net_force": None,
           "climb_ratio": 0.0, "time_min": float(spec.get("time_min", 0.0)), "alt_issue": spec.get("alt_issue", "")}

    if out["ground"]:
        # V_to_avg is already V_liftoff / sqrt(2); any other speed is taken as the liftoff speed.
        if v_fwd_key == "V_to_avg":
            V_liftoff, V_op = v_to, V_fwd
        else:
            V_liftoff, V_op = V_fwd, V_fwd / math.sqrt(2.0)
        q_to = 0.5 * rho_alt * (max(V_op, 0.1) ** 2)
        T_req = ((V_liftoff**2) / (2.0 * g * s_g)) * W + q_to * s_req * cd_to + mu * max(0.0, W - q_to * s_req * cl_to)
        out["V_liftoff"] = V_liftoff
        out["V_stall"] = math.sqrt(2.0 * W / (rho_alt * s_req * cl_max))
        out["n_max"] = 1.0
    else:
        V_op = max(V_fwd, 0.1)
        q = 0.5 * rho_alt * V_op**2
        out["climb_ratio"] = V_vert / V_op
        sin_g = float(np.clip(V_vert / V_op, -0.95, 0.95))
        cos_g = math.sqrt(1.0 - sin_g**2)
        bank = float(spec.get("bank_angle", 0.0))
        pct = float(np.clip(float(spec.get("pct_banked", 0.0)) / 100.0, 0.0, 1.0))
        n_bank = 1.0 / max(math.cos(math.radians(bank)), 0.1)
        cl_level, cl_banked = W * cos_g / (q * s_req), W * n_bank / (q * s_req)
        cd_eff = (1.0 - pct) * (cd0 + k_factor * cl_level**2) + pct * (cd0 + k_factor * cl_banked**2)
        out["net_force"] = q * s_req * cd_eff + W * sin_g
        T_req = max(0.0, out["net_force"])
        out["n_max"] = max(cos_g, n_bank if pct > 0 else 0.0)
        out["V_stall"] = math.sqrt(2.0 * W * out["n_max"] / (rho_alt * s_req * cl_max))
    out["V_op"] = V_op
    out["T_req"] = max(0.0, T_req)
    return out


def segment_checks(p, op, T_req, motor, esc_max_current, prop_generic, is_last):
    """PASS/WARN/FAIL lines for one segment: list of (level, text)."""
    checks = []
    status = op["status"]
    if status == "idle":
        checks.append(("pass", "Thrust: none needed (gliding)."))
    elif status == "no_thrust":
        limit = f" (limited by the {esc_max_current:g} A ESC)" if op.get("esc_limited") else ""
        checks.append(("fail", f"Thrust: needs {T_req:.2f} N but the motor and propeller give at most "
                               f"{op['T_max']:.2f} N at {p['V_op']:.1f} m/s{limit}."))
    else:
        level = "warn" if op["Throttle"] > THROTTLE_WARN else "pass"
        extra = " Little thrust margin left." if level == "warn" else ""
        if op.get("esc_limited"):
            extra += f" Maximum thrust is limited by the {esc_max_current:g} A ESC."
        checks.append((level, f"Thrust: {T_req:.2f} N of {op['T_max']:.2f} N available, "
                              f"throttle {op['Throttle'] * 100:.0f}%.{extra}"))

    if p["ground"]:
        ratio = p["V_liftoff"] / p["V_stall"]
        text = f"Stall: liftoff at {p['V_liftoff']:.1f} m/s is {ratio:.2f} x stall speed ({p['V_stall']:.1f} m/s)."
        if ratio < 1.0:
            checks.append(("fail", text + " The wing cannot lift the aircraft at this speed."))
        elif ratio < STALL_MARGIN_LIFTOFF:
            checks.append(("warn", text + f" Liftoff is usually at least {STALL_MARGIN_LIFTOFF:.1f} x stall speed."))
        else:
            checks.append(("pass", text))
    else:
        ratio = p["V_op"] / p["V_stall"]
        text = (f"Stall: {p['V_op']:.1f} m/s is {ratio:.2f} x stall speed "
                f"({p['V_stall']:.1f} m/s at n = {p['n_max']:.2f}, {p['mass']:.2f} kg).")
        if ratio < 1.0:
            checks.append(("fail", text + " The wing stalls in this segment."))
        elif ratio < STALL_MARGIN_AIRBORNE:
            checks.append(("warn", text + f" Keep at least {STALL_MARGIN_AIRBORNE:.1f} x stall speed in flight."))
        else:
            checks.append(("pass", text))

    if status == "ok":
        over = []
        if op["Motor Current"] > motor["max_current_a"]:
            over.append(f"current {op['Motor Current']:.1f} A > {motor['max_current_a']:g} A")
        if op["Motor Power"] > motor["max_power_w"]:
            over.append(f"power {op['Motor Power']:.0f} W > {motor['max_power_w']:g} W")
        if over:
            checks.append(("fail", "Motor limit: " + ", ".join(over) + "."))
        else:
            checks.append(("pass", f"Motor limit: {op['Motor Current']:.1f} A of {motor['max_current_a']:g} A, "
                                   f"{op['Motor Power']:.0f} W of {motor['max_power_w']:g} W."))
        checks.append(("pass", f"ESC: {op['Motor Current']:.1f} A of {esc_max_current:g} A "
                               f"({op['Motor Current'] / esc_max_current * 100:.0f}%)."))
        eta = op["Prop Efficiency"]
        if eta > 1.0:
            checks.append(("fail", f"Propeller data: efficiency {eta:.2f} > 1 at J = {op['J']:.2f}. "
                                   "The CT/CP curve is not valid here."))
        elif eta > PROP_ETA_WARN:
            checks.append(("warn", f"Propeller data: efficiency {eta:.2f} at J = {op['J']:.2f} is unusually high. "
                                   "Check the CT/CP curve."))
        if prop_generic:
            checks.append(("warn", "Propeller data: generic curve in use, not a measured propeller."))

    if not p["ground"]:
        if abs(p["climb_ratio"]) > 0.95:
            checks.append(("fail", f"Flight path: vertical speed {p['V_vert']:.1f} m/s is too high for "
                                   f"{p['V_op']:.1f} m/s forward speed."))
        if p["net_force"] is not None and p["net_force"] < 0:
            checks.append(("warn", f"Descent: steeper than the glide path. The aircraft speeds up unless "
                                   f"{-p['net_force']:.2f} N of extra drag (airbrakes, flaps) is available, "
                                   "or the descent rate is reduced."))

    if p["ground"] and p["alt_start"] > 0.5:
        checks.append(("warn", f"Ground roll: this segment starts at {p['alt_start']:.1f} m, not on the ground."))
    if p.get("alt_issue"):
        checks.append(("fail", "Altitude: " + p["alt_issue"]))
    if p["time_min"] <= 0.0:
        checks.append(("warn", "Duration: this segment has zero time."))
    if is_last and p["alt_end"] > 0.5:
        checks.append(("warn", f"Altitude: the mission ends at {p['alt_end']:.1f} m, not on the ground."))
    return checks


def operating_point(p, T_req, inputs, motor, prop):
    return find_operating_point(
        p["V_op"], T_req, 3.7 * int(inputs["batt_s"]), motor["kv"], motor["ir_mohm"], motor["i0_a"],
        float(inputs["eta_esc"]), p["rho"], prop["ct"], prop["cp"], prop["dia_in"] * 0.0254,
        i_esc_max=float(inputs["esc_max_current"]),
    )


def mission_energy(physics, ops, T_reqs, inputs, eta_cruise, motor):
    """Steps through the segments; returns per-segment records and totals."""
    batt_cap = float(inputs["batt_cap"])
    v_batt = 3.7 * int(inputs["batt_s"])
    avionics = float(inputs["avionics_power"])
    reserve = float(inputs["reserve_soc"])
    rpm_empty = motor["kv"] * v_batt
    remaining = batt_cap
    records, failure = [], False
    for p, op, t_req in zip(physics, ops, T_reqs):
        t_min = p["time_min"]
        if op["status"] != "no_thrust":
            p_prop, rpm = op.get("Power", 0.0), op.get("RPM", 0.0)
        else:
            failure = True
            p_prop = (t_req * max(p["V_op"], 1.0)) / (eta_cruise * float(inputs["eta_motor_esc"]))
            rpm = rpm_empty
        p_total = p_prop + avionics
        current = p_total / v_batt
        hours = t_min / 60.0
        spent_mah = current * hours * 1000.0
        remaining -= spent_mah
        records.append({
            "Segment": p["name"], "Duration (min)": t_min, "Req Thrust (N)": t_req, "Prop RPM": rpm,
            "Total Power (W)": p_total, "Current Draw (A)": current, "Energy Spent (Wh)": p_total * hours,
            "Capacity Spent (mAh)": spent_mah, "Ending SOC (%)": max(0.0, remaining / batt_cap * 100.0),
            "Rem. Cap (mAh)": max(0.0, remaining),
        })
    total_mah = sum(r["Capacity Spent (mAh)"] for r in records)
    total_min = sum(r["Duration (min)"] for r in records)
    final_soc = max(0.0, remaining / batt_cap * 100.0)
    return {
        "records": records, "total_mah": total_mah, "total_wh": sum(r["Energy Spent (Wh)"] for r in records),
        "total_min": total_min, "final_soc": final_soc, "remaining_mah": remaining, "power_failure": failure,
        "avg_current": total_mah / 1000.0 / (total_min / 60.0) if total_min > 0 else 0.0,
        "reserve_ok": final_soc >= reserve and remaining > 0, "pack_wh": batt_cap / 1000.0 * v_batt,
    }


def prop_efficiency_feedback(physics, ops):
    """Average propeller efficiency per Stage 2 phase, from plausible operating points."""
    groups = {"eta_to": [], "eta_climb": [], "eta_cruise": []}
    for p, op in zip(physics, ops):
        if op["status"] == "ok" and 0.05 < op["Prop Efficiency"] <= PROP_ETA_WARN:
            if p["ground"]:
                groups["eta_to"].append(op["Prop Efficiency"])
            elif p["V_vert"] > 0.05:
                groups["eta_climb"].append(op["Prop Efficiency"])
            elif p["V_vert"] >= -0.05:
                groups["eta_cruise"].append(op["Prop Efficiency"])
    return {k: sum(v) / len(v) for k, v in groups.items() if v}


# ----------------------------------------------------------------------------- whole design
def evaluate(design, segments=None, iterate=False):
    """Runs the full analysis of a design (optionally on another mission) and returns every result.

    iterate=True lets the Stage 2 propeller efficiencies settle on the values Stage 4 computes,
    as the page does over reruns.
    """
    inputs = design["inputs"]
    defs = segments if segments is not None else design["segments"]
    motor, prop = design["motor"], design["prop"]
    eta = dict(design["eta"])
    v_map = velocity_map(inputs, design.get("custom_speeds"))

    for _ in range(4 if iterate else 1):
        turns = turn_cases(defs, v_map)
        sizing = constraint_analysis(inputs, eta, turns)
        s_req, k = sizing["s_req"], sizing["k"]
        specs = resolve_mission(defs, v_map, effective_time(inputs), float(inputs["s_g"]), sizing["v_to"])
        physics = [segment_physics(s, v_map, inputs, s_req, k) for s in specs]
        ops = [operating_point(p, p["T_req"], inputs, motor, prop) for p in physics]
        if not iterate:
            break
        new_eta = prop_efficiency_feedback(physics, ops)
        if all(abs(new_eta.get(key, eta[key]) - eta[key]) < 0.005 for key in eta):
            break
        eta.update(new_eta)

    checks = [segment_checks(p, op, p["T_req"], motor, float(inputs["esc_max_current"]), prop["generic"],
                             i == len(physics) - 1) for i, (p, op) in enumerate(zip(physics, ops))]
    energy = mission_energy(physics, ops, [p["T_req"] for p in physics], inputs, eta["eta_cruise"], motor)
    wing = wing_geometry(inputs, s_req)
    tails = tail_geometry(inputs, s_req, wing["mac"], wing["span"])
    stab = stability(inputs, wing, tails, s_req, design["x_cg_mm"], design["x_cg_after_drop_mm"])
    drag_rows, cd0_buildup, gear_dq = drag_buildup(inputs, s_req, wing["mac"], tails["s_h"], tails["s_v"],
                                                   tails["mac_h"])
    return {
        "inputs": inputs, "v_map": v_map, "eta": eta, "sizing": sizing, "wing": wing, "tails": tails,
        "stability": stab, "drag_rows": drag_rows, "cd0_buildup": cd0_buildup, "gear_dq": gear_dq,
        "specs": specs, "physics": physics, "ops": ops, "checks": checks, "energy": energy,
        "summary": summarize(physics, ops, checks, energy, inputs),
    }


def summarize(physics, ops, checks, energy, inputs):
    airborne = [(p, op) for p, op in zip(physics, ops) if not p["ground"]]
    ground = [(p, op) for p, op in zip(physics, ops) if p["ground"]]
    powered = [op for op in ops if op["status"] == "ok"]
    levels = [c[0] for seg in checks for c in seg]
    level_air = [(p, op) for p, op in airborne if abs(p["V_vert"]) < 0.05 and op["status"] == "ok"]
    main = max(level_air, key=lambda x: x[0]["time_min"]) if level_air else None
    return {
        "fails": levels.count("fail"), "warns": levels.count("warn"),
        "min_stall_ratio": min((p["V_op"] / p["V_stall"] for p, _ in airborne), default=float("nan")),
        "liftoff_ratio": min((p["V_liftoff"] / p["V_stall"] for p, _ in ground), default=float("nan")),
        "max_current": max((op["Current"] for op in powered), default=0.0),
        "max_motor_current": max((op["Motor Current"] for op in powered), default=0.0),
        "max_throttle": max((op["Throttle"] for op in powered), default=0.0),
        "takeoff_throttle": max((op.get("Throttle", float("nan")) for _, op in ground), default=float("nan")),
        "main_power": main[1]["Power"] if main else float("nan"),
        "main_name": main[0]["name"] if main else "",
        "battery_used_pct": energy["total_mah"] / float(inputs["batt_cap"]) * 100.0,
        "final_soc": energy["final_soc"], "mission_min": energy["total_min"],
        "feasible": levels.count("fail") == 0 and energy["reserve_ok"] and not energy["power_failure"],
    }
