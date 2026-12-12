"""Stage 6: 3D-to-2D airfoil lift requirements."""
import streamlit as st


def render(target_mtow, g, rho, v_cruise, s_req, ar, e0, cl_max_est):
    # -------------------------------------------------------------
    # STAGE 6: AIRFOIL TRANSLATION
    # -------------------------------------------------------------
    st.header("6. Airfoil 2D Lift Requirements")
    cl_3d_cruise = (2.0 * target_mtow * g) / (rho * (v_cruise**2) * s_req)

    # Finite-wing 3D-to-2D lift-curve slope correction: a_3D = a_2D / (1 + a_2D / (pi * AR * e0))
    # Using thin-airfoil a_2D ≈ 2*pi, the ratio Cl_2D / CL_3D at a given effective AoA is (1 + 2 / (AR * e0))
    slope_correction = 1.0 + (2.0 / (ar * e0))
    cl_2d_cruise = cl_3d_cruise * slope_correction

    # Spanwise stall progression typically limits 3D CL_max to ~0.90 of 2D airfoil Cl_max
    cl_2d_stall = cl_max_est / 0.90

    af1, af2, af3 = st.columns(3)
    af1.metric("Target 3D Cruise CL", f"{cl_3d_cruise:.3f}")
    af2.metric("Target 2D Airfoil Cl (Cruise)", f"{cl_2d_cruise:.3f}")
    af3.metric("Target 2D Airfoil Cl_max", f"{cl_2d_stall:.3f}")
