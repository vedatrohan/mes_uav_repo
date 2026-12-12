"""Propeller curve fits and the combined propeller / motor / ESC operating-point solver.

Motor model (brushed-equivalent DC model used for brushless motors in conceptual design):
    torque constant     Kt = 60 / (2*pi*KV)               [N*m/A]
    motor current       I  = Q / Kt + I0                  (I0 = no-load current)
    motor voltage       Vm = RPM / KV + I * Rm            (back-EMF + resistive drop)
    motor input power   P_in = Vm * I
    shaft power         P_shaft = Q * omega
    motor efficiency    eta_m = P_shaft / P_in            (copper loss I^2*Rm and no-load loss I0*V_emf)
    battery power       P_batt = P_in / eta_esc
    battery current     I_batt = P_batt / V_batt
The ESC can supply at most the battery voltage and at most its rated current, so a point is
reachable only if Vm <= V_batt and I <= I_esc_max. Throttle is reported as Vm / V_batt.
"""
import math

import numpy as np

GENERIC_CT = [0.0, 0.0, -0.05, 0.100]
GENERIC_CP = [0.0, 0.0, -0.02, 0.050]


def calc_poly(coeffs, j):
    """Cubic curve fit: coeffs = [a, b, c, d] for a*J^3 + b*J^2 + c*J + d."""
    return coeffs[0] * (j**3) + coeffs[1] * (j**2) + coeffs[2] * j + coeffs[3]


def find_operating_point(V, T_req, v_batt, kv, ir_mohm, i0_a, eta_esc, rho_local, ct_cf, cp_cf, D_m, i_esc_max=None):
    """Finds the RPM that gives the required thrust at airspeed V.

    Returns a dict with "status":
      "idle"      - no thrust needed
      "ok"        - operating point found
      "no_thrust" - required thrust is more than the motor/propeller can give ("T_max" holds the most it can give)
    "esc_limited" is True when the ESC current rating, not the battery voltage, sets T_max.
    """
    if T_req <= 0.1:
        return {"status": "idle", "T_max": None}

    rpm_no_load = kv * v_batt
    if rpm_no_load <= 100 or D_m <= 0:
        return {"status": "no_thrust", "T_max": 0.0}

    rpms = np.linspace(100, rpm_no_load, 2000)
    ns = rpms / 60.0
    V_eff = max(V, 0.1)

    Js = V_eff / (ns * D_m)
    CTs = calc_poly(ct_cf, Js)
    CPs = calc_poly(cp_cf, Js)

    thrust = rho_local * (ns**2) * (D_m**4) * CTs
    p_shaft = rho_local * (ns**3) * (D_m**5) * CPs
    torque = p_shaft / (2.0 * math.pi * ns)

    kt = 60.0 / (2.0 * math.pi * kv)
    rm = ir_mohm / 1000.0
    i_motor = torque / kt + i0_a
    v_motor = rpms / kv + i_motor * rm
    p_motor_in = v_motor * i_motor
    p_batt = p_motor_in / max(eta_esc, 1e-3)
    i_batt = p_batt / max(v_batt, 0.1)

    voltage_ok = (CTs > 0) & (CPs > 0) & (v_motor <= v_batt)
    valid = voltage_ok & (i_motor <= i_esc_max) if i_esc_max else voltage_ok
    if not np.any(valid):
        return {"status": "no_thrust", "T_max": 0.0, "esc_limited": bool(np.any(voltage_ok))}

    t_max = float(np.max(thrust[valid]))
    esc_limited = bool(np.any(voltage_ok)) and float(np.max(thrust[voltage_ok])) > t_max + 1e-6
    reachable = np.where(valid & (thrust >= T_req))[0]
    if len(reachable) == 0:
        return {"status": "no_thrust", "T_max": t_max, "esc_limited": esc_limited}

    i = reachable[0]
    eta_prop = Js[i] * CTs[i] / CPs[i]
    return {
        "status": "ok",
        "T_max": t_max,
        "esc_limited": esc_limited,
        "RPM": float(rpms[i]),
        "J": float(Js[i]),
        "Thrust": float(thrust[i]),
        "Shaft Power": float(p_shaft[i]),
        "Motor Power": float(p_motor_in[i]),
        "Power": float(p_batt[i]),
        "Motor Current": float(i_motor[i]),
        "Current": float(i_batt[i]),
        "Throttle": float(v_motor[i] / v_batt),
        "Prop Efficiency": float(eta_prop),
        "Motor Efficiency": float(p_shaft[i] / p_motor_in[i]) if p_motor_in[i] > 0 else 0.0,
    }
