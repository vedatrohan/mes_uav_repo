"""Stage 6: airfoil (2D section) requirements from the wing's spanwise lift distribution.

Method (Schrenk's approximation):
    The section lift per unit span, c(y)*cl(y), is taken as the average of the actual chord
    distribution and an elliptical chord distribution of the same area:
        c(y) * cl(y) = CL * (c(y) + c_ell(y)) / 2,   c_ell(y) = 4S / (pi*b) * sqrt(1 - (2y/b)^2)
    so the local section lift coefficient is
        cl(y) / CL = (1 + c_ell(y) / c(y)) / 2.
    The highest cl(y)/CL along the span is the "peak factor". That station reaches the airfoil's
    cl_max first, so:
        design section cl (cruise)  = CL_cruise * peak factor
        required airfoil cl_max     = CL_max (wing) * peak factor
    The method assumes an untwisted, unswept wing; washout lowers the outboard cl.
"""
import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

TIP_STALL_STATION = 0.6  # peak cl outboard of 60% semispan means tip stall tendency


def spanwise_cl_ratio(wingspan, s_ref, c_root, taper, n=201):
    """Returns (2y/b, cl(y)/CL) for a straight-tapered wing using Schrenk's approximation."""
    eta = np.linspace(0.0, 0.995, n)
    chord = c_root * (1.0 - (1.0 - taper) * eta)
    c_ell = (4.0 * s_ref / (math.pi * wingspan)) * np.sqrt(1.0 - eta**2)
    return eta, 0.5 * (1.0 + c_ell / chord)


def render(target_mtow, payload_mass_kg, g, rho, v_cruise, s_req, cl_max_est, wingspan_total, c_root,
           lambda_val, re_cruise):
    st.header("6. Airfoil 2D Lift Requirements")

    q_cruise = 0.5 * rho * v_cruise**2
    cl_3d_cruise = target_mtow * g / (q_cruise * s_req)
    cl_3d_cruise_light = max(0.1, target_mtow - payload_mass_kg) * g / (q_cruise * s_req)

    eta, ratio = spanwise_cl_ratio(wingspan_total, s_req, c_root, lambda_val)
    i_peak = int(np.argmax(ratio))
    peak_factor = float(ratio[i_peak])
    peak_station = float(eta[i_peak])

    cl_2d_cruise = cl_3d_cruise * peak_factor
    cl_2d_stall = cl_max_est * peak_factor

    af1, af2, af3, af4 = st.columns(4)
    af1.metric("Wing CL at Cruise (loaded)", f"{cl_3d_cruise:.3f}", f"after drop: {cl_3d_cruise_light:.3f}",
               delta_color="off")
    af2.metric("Peak Section cl / CL", f"{peak_factor:.3f}", f"at {peak_station * 100:.0f}% semispan",
               delta_color="off")
    af3.metric("Design Section cl (Cruise)", f"{cl_2d_cruise:.3f}")
    af4.metric("Required Airfoil cl_max", f"{cl_2d_stall:.3f}")

    st.caption(
        f"Pick an airfoil whose polar at **Re ≈ {re_cruise:,.0f}** (cruise, MAC) has its low-drag range around "
        f"cl = {cl_3d_cruise_light:.2f} to {cl_2d_cruise:.2f} and a cl_max of at least {cl_2d_stall:.2f}. "
        "Then enter its minimum section drag cd_min in the Drag Buildup section."
    )

    if peak_station > TIP_STALL_STATION:
        st.warning(
            f"The highest section cl is at {peak_station * 100:.0f}% of the semispan: the wing will stall near the tip "
            "first, which costs aileron control at stall. Use less taper or add washout."
        )

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=eta * 100, y=ratio * cl_3d_cruise, mode="lines", name="Cruise (loaded)"))
    fig.add_trace(go.Scatter(x=eta * 100, y=ratio * cl_max_est, mode="lines", name=f"Wing at CL_max = {cl_max_est:.2f}"))
    fig.update_layout(
        title="Spanwise Section Lift Coefficient (Schrenk)",
        xaxis_title="Spanwise station (% semispan)",
        yaxis_title="Section cl",
        margin=dict(l=20, r=20, t=40, b=20),
        height=320,
    )
    st.plotly_chart(fig, use_container_width=True)
