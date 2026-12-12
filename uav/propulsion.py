"""Propeller polynomial fits and motor/propeller operating-point solver."""
import numpy as np


def calc_poly(coeffs, j):
    return coeffs[0] * (j**3) + coeffs[1] * (j**2) + coeffs[2] * j + coeffs[3]


def find_operating_point(V, T_req, v_batt, kv, ir_mohm, rho_local, ct_cf, cp_cf, D_m, eta_motor_esc):
    """Finds propeller operating point accounting for altitude density and motor voltage sag under load."""
    if T_req <= 0.1:
        return {"RPM": 0.0, "J": 0.0, "Power": 0.0, "Current": 0.0, "Efficiency": 0.0, "Idle": True}

    rpm_no_load = kv * v_batt
    if rpm_no_load <= 100 or D_m <= 0:
        return None

    rpms = np.linspace(100, rpm_no_load, 1500)
    ns = rpms / 60.0
    V_eff = max(V, 0.1)

    Js = V_eff / (ns * D_m)
    CTs = calc_poly(ct_cf, Js)
    CPs = calc_poly(cp_cf, Js)

    # Calculate electrical power and current at each RPM to check motor voltage sag limit
    P_aero = rho_local * (ns**3) * (D_m**5) * np.maximum(CPs, 0.0)
    P_elec = P_aero / eta_motor_esc
    I_req = P_elec / max(v_batt, 0.1)

    v_loaded = v_batt - I_req * (ir_mohm / 1000.0)
    rpm_max_loaded = kv * np.maximum(0.0, v_loaded)

    valid = (CTs > 0) & (CPs > 0) & (rpms <= rpm_max_loaded)
    if not np.any(valid):
        return None

    ns_v, CTs_v, CPs_v, Js_v = ns[valid], CTs[valid], CPs[valid], Js[valid]
    P_elec_v, I_req_v = P_elec[valid], I_req[valid]

    T_avail = rho_local * (ns_v**2) * (D_m**4) * CTs_v

    if np.max(T_avail) < T_req:
        return None

    idx = np.argmin(np.abs(T_avail - T_req))
    eta = Js_v[idx] * (CTs_v[idx] / CPs_v[idx]) if CPs_v[idx] > 0 else 0.0

    return {
        "RPM": float(ns_v[idx] * 60.0),
        "J": float(Js_v[idx]),
        "Power": float(P_elec_v[idx]),
        "Current": float(I_req_v[idx]),
        "Efficiency": float(np.clip(eta, 0.0, 1.0)),
        "Idle": False,
    }
