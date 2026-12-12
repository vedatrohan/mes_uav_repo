"""Drag buildup verification and CD0 feedback to Stage 1."""
import math

import streamlit as st

from uav.tooltips import TIPS


def update_cd0_callback():
    st.session_state.cd0_active = st.session_state.temp_recalc_cd0


def render(s_req, s_h, s_v, mac_h, re_cruise, rho, v_cruise, mu_air):
    st.header("8. Drag Buildup Verification")
    dg1, dg2 = st.columns(2)

    with dg1:
        st.subheader("Geometry & Friction Inputs")
        fuse_len = st.number_input("Fuselage Length (m)", min_value=0.1, step=0.05, key="fuse_len", help=TIPS["fuse_len"])
        fuse_dia = st.number_input(
            "Fuselage Equivalent Diameter (m)", min_value=0.01, step=0.01, key="fuse_dia", help=TIPS["fuse_dia"]
        )
        cf_fuse = st.number_input("Skin Friction Cf", min_value=0.0001, format="%.4f", key="cf_fuse", help=TIPS["cf_fuse"])

        st.markdown("**Lifting Surfaces (airfoil minimum drag)**")
        re_tail = (rho * v_cruise * mac_h) / mu_air if mu_air > 0 else 0.0
        cd_min_wing = st.number_input(
            "Wing airfoil cd_min", min_value=0.001, step=0.0005, format="%.4f",
            key="cd_min_wing", help=TIPS["cd_wing_airfoil"],
        )
        st.caption(f"Read from the wing airfoil's polar at Re ≈ {re_cruise:,.0f}.")
        cd_min_tail = st.number_input(
            "Tail airfoil cd_min", min_value=0.001, step=0.0005, format="%.4f",
            key="cd_min_tail", help=TIPS["cd_tail_airfoil"],
        )
        st.caption(f"Read from the tail airfoil's polar at Re ≈ {re_tail:,.0f}.")
        # Section cd is per unit planform area, so each surface counts with its planform area over S_ref.
        cd0_wing = cd_min_wing
        cd0_tail = cd_min_tail * (s_h + s_v) / s_req if s_req > 0 else 0.0
        cd_wing_emp = cd0_wing + cd0_tail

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
            for i, (name, dq_val) in enumerate(gear_components.items()):
                area = st.number_input(
                    f"{name} (D/q/A = {dq_val})", min_value=0.0, step=0.001, format="%.4f",
                    key=f"gear_{i}", help=TIPS["gear_area"],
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
        l_col1, l_col2 = st.columns(2)
        l_col1.metric("Wing Profile CD0", f"{cd0_wing:.4f}")
        l_col2.metric("Tail Profile CD0", f"{cd0_tail:.4f}")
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
    st.button("Update Stage 1 Drag Assumption and Recalculate", on_click=update_cd0_callback, help=TIPS["update_cd0"])
