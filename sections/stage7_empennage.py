"""Stage 7: horizontal and vertical tail sizing."""
import math

import numpy as np
import streamlit as st


def render(s_req, mac, wingspan_total):
    # -------------------------------------------------------------
    # STAGE 7: EMPENNAGE SIZING & TAIL GEOMETRY
    # -------------------------------------------------------------
    st.header("7. Empennage Sizing & Detailed Geometry")
    tl1, tl2 = st.columns(2)

    # ==========================================
    # 1. HORIZONTAL TAIL (HT)
    # ==========================================
    with tl1:
        st.subheader("Horizontal Tail")
        l_h = st.slider(
            "Horizontal Moment Arm l_H (m)",
            0.40,
            1.20,
            0.65,
            step=0.05,
            help="Distance from Wing AC to Horizontal Tail AC (at tail MAC quarter-chord)",
        )
        v_h = st.slider("Volume Coefficient V_H", 0.40, 0.85, 0.60, step=0.05)

        s_h = (v_h * s_req * mac) / l_h

        if "ar_h" not in st.session_state:
            st.session_state.ar_h = 4.5
        if "b_h" not in st.session_state or abs(st.session_state.get("prev_s_h", 0.0) - s_h) > 1e-4:
            st.session_state.b_h = float(
                np.clip(round(math.sqrt(st.session_state.ar_h * s_h), 3), 0.30, 2.00)
            )
            st.session_state.prev_s_h = s_h

        def sync_ht_from_ar():
            st.session_state.b_h = float(
                np.clip(round(math.sqrt(st.session_state.ar_h * s_h), 3), 0.30, 2.00)
            )

        def sync_ht_from_b():
            st.session_state.ar_h = float(
                np.clip(round((st.session_state.b_h**2) / max(s_h, 1e-4), 2), 2.0, 8.0)
            )

        col_ar_h, col_b_h = st.columns(2)
        with col_ar_h:
            ar_h = st.slider(
                "Aspect Ratio (AR_H)", 2.0, 8.0, step=0.1, key="ar_h", on_change=sync_ht_from_ar
            )
        with col_b_h:
            b_h = st.slider(
                "Span b_H (m)", 0.30, 2.00, step=0.01, key="b_h", on_change=sync_ht_from_b
            )

        taper_h = st.slider("Taper Ratio λ_H (c_tip / c_root)", 0.30, 1.00, 1.00, step=0.05)

        c_root_h = (2.0 * s_h) / (b_h * (1.0 + taper_h))
        c_tip_h = taper_h * c_root_h
        mac_h = (2.0 / 3.0) * c_root_h * ((1.0 + taper_h + taper_h**2) / (1.0 + taper_h))
        y_mac_h = (b_h / 6.0) * ((1.0 + 2.0 * taper_h) / (1.0 + taper_h))

        ht_m1, ht_m2, ht_m3, ht_m4 = st.columns(4)
        ht_m1.metric("Area (S_H)", f"{s_h:.3f} m²")
        ht_m2.metric("Span (b_H)", f"{b_h * 100:.1f} cm")
        ht_m3.metric("Root Chord", f"{c_root_h * 100:.1f} cm")
        ht_m4.metric("MAC (c_H)", f"{mac_h * 100:.1f} cm")

    # ==========================================
    # 2. VERTICAL TAIL (VT)
    # ==========================================
    with tl2:
        st.subheader("Vertical Tail")
        l_v = st.slider(
            "Vertical Moment Arm l_V (m)",
            0.40,
            1.20,
            0.65,
            step=0.05,
            help="Distance from Wing AC to Vertical Tail AC",
        )

        v_v = st.slider(
            "Volume Coefficient V_V",
            min_value=0.020,
            max_value=0.060,
            value=0.040,
            step=0.005,
            format="%.3f",
        )

        s_v = (v_v * s_req * wingspan_total) / l_v

        if "ar_v" not in st.session_state:
            st.session_state.ar_v = 1.8
        if "b_v" not in st.session_state or abs(st.session_state.get("prev_s_v", 0.0) - s_v) > 1e-4:
            st.session_state.b_v = float(
                np.clip(round(math.sqrt(st.session_state.ar_v * s_v), 3), 0.15, 1.20)
            )
            st.session_state.prev_s_v = s_v

        def sync_vt_from_ar():
            st.session_state.b_v = float(
                np.clip(round(math.sqrt(st.session_state.ar_v * s_v), 3), 0.15, 1.20)
            )

        def sync_vt_from_b():
            st.session_state.ar_v = float(
                np.clip(round((st.session_state.b_v**2) / max(s_v, 1e-4), 2), 0.8, 4.0)
            )

        col_ar_v, col_b_v = st.columns(2)
        with col_ar_v:
            ar_v = st.slider(
                "Fin Aspect Ratio (AR_V)", 0.8, 4.0, step=0.1, key="ar_v", on_change=sync_vt_from_ar
            )
        with col_b_v:
            b_v = st.slider(
                "Height / Span b_V (m)", 0.15, 1.20, step=0.01, key="b_v", on_change=sync_vt_from_b
            )

        taper_v = st.slider("Taper Ratio λ_V (c_tip / c_root)", 0.30, 1.00, 1.00, step=0.05)

        c_root_v = (2.0 * s_v) / (b_v * (1.0 + taper_v))
        c_tip_v = taper_v * c_root_v
        mac_v = (2.0 / 3.0) * c_root_v * ((1.0 + taper_v + taper_v**2) / (1.0 + taper_v))
        z_mac_v = (b_v / 3.0) * ((1.0 + 2.0 * taper_v) / (1.0 + taper_v))

        vt_m1, vt_m2, vt_m3, vt_m4 = st.columns(4)
        vt_m1.metric("Area (S_V)", f"{s_v:.3f} m²")
        vt_m2.metric("Height (b_V)", f"{b_v * 100:.1f} cm")
        vt_m3.metric("Root Chord", f"{c_root_v * 100:.1f} cm")
        vt_m4.metric("MAC (c_V)", f"{mac_v * 100:.1f} cm")
    return dict(
        l_h=l_h,
        s_h=s_h,
        b_h=b_h,
        c_root_h=c_root_h,
        c_tip_h=c_tip_h,
        l_v=l_v,
        b_v=b_v,
        c_root_v=c_root_v,
        c_tip_v=c_tip_v,
    )
