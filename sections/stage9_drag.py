"""Drag buildup verification and CD0 feedback to Stage 1."""
import math

import streamlit as st


def update_cd0_callback():
    st.session_state.cd0_active = st.session_state.temp_recalc_cd0


def render(s_req):
    # -------------------------------------------------------------
    # STAGE 8: DRAG BUILDUP VERIFICATION & BREAKDOWN
    # -------------------------------------------------------------
    st.header("8. Drag Buildup Verification")
    dg1, dg2 = st.columns(2)

    with dg1:
        st.subheader("Geometry & Friction Inputs")
        fuse_len = st.number_input("Fuselage Length (m)", min_value=0.1, value=0.90, step=0.05)
        fuse_dia = st.number_input(
            "Fuselage Equivalent Diameter (m)", min_value=0.01, value=0.12, step=0.01
        )
        cf_fuse = st.number_input("Skin Friction Cf", min_value=0.0001, value=0.005, format="%.4f")
        cd_wing_emp = st.number_input(
            "Wing & Tail Profile Drag (referenced to S_wing)",
            min_value=0.001,
            value=0.012,
            format="%.4f",
        )

        st.markdown("**Landing Gear Frontal Areas (m²)**")

        gear_components = {
            "Regular wheel and tire": 0.25,
            "Second wheel and tire in tandem": 0.15,
            "Streamlined wheel and tire": 0.18,
            "Wheel and tire with fairing": 0.13,
            "Streamline strut (1/6 < t/c < 1/3)": 0.05,
            "Round strut or wire": 0.30,
            "Flat spring gear leg": 1.40,
            "Fork, bogey, irregular fitting": 1.20,
        }

        with st.expander("Configure Landing Gear Components", expanded=False):
            total_gear_dq = 0.0
            for name, dq_val in gear_components.items():
                area = st.number_input(
                    f"{name} (D/q/A = {dq_val})", min_value=0.0, value=0.0, step=0.001, format="%.4f"
                )
                total_gear_dq += area * dq_val

        gear_cd = total_gear_dq / s_req if s_req > 0 else 0.0

        s_wet_fuse = math.pi * fuse_dia * fuse_len * 0.8
        fineness = fuse_len / fuse_dia
        form_factor = 1.0 + (60.0 / (fineness**3)) + (fineness / 400.0)
        cd0_fuse = (cf_fuse * form_factor * s_wet_fuse) / s_req
        total_recalc_cd0 = cd0_fuse + cd_wing_emp + gear_cd

    with dg2:
        st.subheader("Component & Breakdown Factors")
        f_col1, f_col2 = st.columns(2)
        f_col1.metric("Fineness Ratio (L/D)", f"{fineness:.2f}")
        f_col1.metric("Form Factor (FF)", f"{form_factor:.3f}")
        f_col2.metric("Fuselage S_wet", f"{s_wet_fuse:.3f} m²")
        f_col2.metric("Fuselage CD0", f"{cd0_fuse:.4f}")

        st.markdown("---")
        st.metric("Landing Gear CD", f"{gear_cd:.4f}")
        st.metric("Total Recalculated CD0", f"{total_recalc_cd0:.4f}")

        pct_fuse = (cd0_fuse / total_recalc_cd0) * 100.0 if total_recalc_cd0 > 0 else 0
        pct_wing_emp = (cd_wing_emp / total_recalc_cd0) * 100.0 if total_recalc_cd0 > 0 else 0
        pct_gear = (gear_cd / total_recalc_cd0) * 100.0 if total_recalc_cd0 > 0 else 0

        st.caption(
            f"Drag Share: Fuselage: **{pct_fuse:.1f}%** | Lifting Surfaces: **{pct_wing_emp:.1f}%** | Gear: **{pct_gear:.1f}%**"
        )

        if abs(total_recalc_cd0 - st.session_state.cd0_active) > 0.003:
            st.warning(
                f"Drag mismatch: Initial {st.session_state.cd0_active:.4f} vs Buildup {total_recalc_cd0:.4f}"
            )
        else:
            st.success("Drag assumption aligns with geometry.")

    st.session_state.temp_recalc_cd0 = float(total_recalc_cd0)
    st.button("Update Stage 1 Drag Assumption and Recalculate", on_click=update_cd0_callback)
