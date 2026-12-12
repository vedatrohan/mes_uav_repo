"""Drag buildup (component method) and CD0 feedback to Stage 1.

Each component adds CD0_i = Cf_i * FF_i * Q_i * Swet_i / S_ref (bodies) or cd_min * Q * S_i / S_ref
(lifting surfaces, whose airfoil cd_min already contains skin friction and thickness effects):
    Cf   turbulent flat plate at the component's Reynolds number: 0.455 / (log10 Re)^2.58
    FF   body form factor (Raymer): 1 + 60/f^3 + f/400, f = length / diameter
    Q    interference factor: extra drag where the part meets another
    Swet pod: Raymer's projected-area method, Swet = 3.4 * mean projected area (0.8 * L * d);
         boom: pi * d * L
Landing gear uses drag area per frontal area (D/q/A, Raymer). The total is then raised by an
allowance for what the components do not cover (antennas, pitot, camera, screws, gaps, leakage).
"""
import math

import pandas as pd
import streamlit as st

from uav.tooltips import TIPS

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
FLIGHT_CD0_RANGE = (0.03, 0.05)  # flown aircraft of this class (benchmarked Savasan IHA reports)


def update_cd0_callback():
    st.session_state.cd0_active = st.session_state.temp_recalc_cd0


def turbulent_cf(re):
    return 0.455 / (math.log10(re) ** 2.58) if re > 1e3 else 0.0


def body_form_factor(length, dia):
    f = length / dia
    return 1.0 + 60.0 / f**3 + f / 400.0


def render(s_req, s_h, s_v, mac_h, re_cruise, rho, v_cruise, mu_air):
    st.header("8. Drag Buildup Verification")
    dg1, dg2 = st.columns(2)

    with dg1:
        st.subheader("Bodies")
        b1, b2 = st.columns(2)
        fuse_len = b1.number_input("Fuselage / Pod Length (m)", min_value=0.1, step=0.05, key="fuse_len",
                                   help=TIPS["fuse_len"])
        fuse_dia = b2.number_input("Fuselage Equivalent Diameter (m)", min_value=0.01, step=0.01, key="fuse_dia",
                                   help=TIPS["fuse_dia"])
        b3, b4 = st.columns(2)
        boom_len = b3.number_input("Tail Boom Length (m)", min_value=0.0, step=0.05, key="boom_len",
                                   help=TIPS["boom_len"])
        boom_dia = b4.number_input("Tail Boom Diameter (m)", min_value=0.001, step=0.002, format="%.3f",
                                   key="boom_dia", help=TIPS["boom_dia"])

        st.markdown("**Lifting Surfaces (airfoil minimum drag)**")
        re_tail = (rho * v_cruise * mac_h) / mu_air if mu_air > 0 else 0.0
        a1, a2 = st.columns(2)
        cd_min_wing = a1.number_input("Wing airfoil cd_min", min_value=0.001, step=0.0005, format="%.4f",
                                      key="cd_min_wing", help=TIPS["cd_wing_airfoil"])
        a1.caption(f"From the wing airfoil's polar at Re ≈ {re_cruise:,.0f}.")
        cd_min_tail = a2.number_input("Tail airfoil cd_min", min_value=0.001, step=0.0005, format="%.4f",
                                      key="cd_min_tail", help=TIPS["cd_tail_airfoil"])
        a2.caption(f"From the tail airfoil's polar at Re ≈ {re_tail:,.0f}.")

        st.markdown("**Interference and Allowances**")
        q1, q2, q3 = st.columns(3)
        wing_q = q1.number_input("Wing interference Q", min_value=1.0, max_value=1.6, step=0.05, key="wing_q",
                                 help=TIPS["wing_q"])
        tail_q = q2.number_input("Tail interference Q", min_value=1.0, max_value=1.3, step=0.01, key="tail_q",
                                 help=TIPS["tail_q"])
        misc_pct = q3.number_input("Excrescences & leakage (%)", min_value=0.0, max_value=60.0, step=5.0,
                                   key="misc_drag_pct", help=TIPS["misc_drag_pct"])

        with st.expander("Landing Gear Frontal Areas (m²)", expanded=False):
            total_gear_dq = 0.0
            for i, (name, dq_val) in enumerate(GEAR_COMPONENTS.items()):
                area = st.number_input(
                    f"{name} (D/q/A = {dq_val})", min_value=0.0, step=0.001, format="%.4f",
                    key=f"gear_{i}", help=TIPS["gear_area"],
                )
                total_gear_dq += area * dq_val

    # Component buildup
    rows = []

    def add(name, re, cf, ff, q, area, cd0, note=""):
        rows.append({"Component": name, "Re": re, "Cf": cf, "FF": ff, "Q": q, "Area (m²)": area, "CD0": cd0,
                     "Note": note})

    re_fuse = rho * v_cruise * fuse_len / mu_air if mu_air > 0 else 0.0
    cf_fuse = turbulent_cf(re_fuse)
    ff_fuse = body_form_factor(fuse_len, fuse_dia)
    swet_fuse = 3.4 * 0.8 * fuse_len * fuse_dia
    add("Fuselage / pod", re_fuse, cf_fuse, ff_fuse, 1.0, swet_fuse, cf_fuse * ff_fuse * swet_fuse / s_req, "wetted")

    if boom_len > 0:
        re_boom = rho * v_cruise * boom_len / mu_air if mu_air > 0 else 0.0
        cf_boom = turbulent_cf(re_boom)
        ff_boom = body_form_factor(boom_len, boom_dia)
        swet_boom = math.pi * boom_dia * boom_len
        add("Tail boom", re_boom, cf_boom, ff_boom, 1.0, swet_boom, cf_boom * ff_boom * swet_boom / s_req, "wetted")

    add("Wing", re_cruise, None, None, wing_q, s_req, cd_min_wing * wing_q, "planform, airfoil cd_min")
    add("Tails (H + V)", re_tail, None, None, tail_q, s_h + s_v, cd_min_tail * tail_q * (s_h + s_v) / s_req,
        "planform, airfoil cd_min")
    add("Landing gear", None, None, None, None, None, total_gear_dq / s_req, "D/q table")

    components_cd0 = sum(r["CD0"] for r in rows)
    misc_cd0 = components_cd0 * misc_pct / 100.0
    add("Excrescences & leakage", None, None, None, None, None, misc_cd0, f"{misc_pct:.0f}% of the components")
    total_recalc_cd0 = components_cd0 + misc_cd0

    with dg2:
        st.subheader("Component Breakdown")
        df = pd.DataFrame(rows)
        df["Share (%)"] = df["CD0"] / total_recalc_cd0 * 100.0 if total_recalc_cd0 > 0 else 0.0
        st.dataframe(
            df.style.format({"Re": "{:,.0f}", "Cf": "{:.4f}", "FF": "{:.2f}", "Q": "{:.2f}", "Area (m²)": "{:.4f}",
                             "CD0": "{:.4f}", "Share (%)": "{:.0f}"}, na_rep="-"),
            hide_index=True, use_container_width=True,
        )
        st.caption(
            f"Fuselage fineness L/d = {fuse_len / fuse_dia:.2f}. Skin friction assumes fully turbulent flow at "
            f"V_cruise = {v_cruise:.1f} m/s."
        )
        st.metric("Total Recalculated CD0", f"{total_recalc_cd0:.4f}")

        if total_gear_dq == 0:
            st.info("No landing gear entered. Fixed gear typically adds 0.003 to 0.010 to CD0 on aircraft this size.")
        if total_recalc_cd0 < FLIGHT_CD0_RANGE[0]:
            st.warning(
                f"The buildup ({total_recalc_cd0:.4f}) is below what aircraft of this class fly at "
                f"({FLIGHT_CD0_RANGE[0]:.2f} to {FLIGHT_CD0_RANGE[1]:.2f} from flight data). Buildups miss propeller "
                "wash, cooling flow and surface imperfections, so treat it as a lower bound."
            )

        if abs(total_recalc_cd0 - st.session_state.cd0_active) > 0.003:
            st.warning(
                f"Drag mismatch: Stage 1 uses {st.session_state.cd0_active:.4f}, the buildup gives {total_recalc_cd0:.4f}."
            )
        else:
            st.success("Stage 1 CD0 matches the buildup.")

    st.session_state.temp_recalc_cd0 = float(total_recalc_cd0)
    st.button("Update Stage 1 Drag Assumption and Recalculate", on_click=update_cd0_callback, help=TIPS["update_cd0"])
