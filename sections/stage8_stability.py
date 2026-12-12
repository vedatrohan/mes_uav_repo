"""Longitudinal static stability: neutral point and static margin before and after the payload drop."""
import streamlit as st

from uav.tooltips import TIPS


def _margin_column(col, title, x_cg_mm, x_np, mac_mm, sm_min, sm_max):
    sm = ((x_np - x_cg_mm) / mac_mm) * 100.0
    with col:
        st.markdown(f"**{title}**")
        m1, m2 = st.columns(2)
        m1.metric("CG (X_CG)", f"{x_cg_mm:.1f} mm")
        m2.metric("Static Margin (SM)", f"{sm:.1f} % MAC")
        if sm < sm_min:
            st.error(
                f"Statik marjin belirlenen sınırın (%{sm_min:.1f}) altında. Ağırlık merkezi öne kaydırılmalı ya da "
                "kuyruk hacmi/kolu artırılmalı."
            )
        elif sm > sm_max:
            st.warning(
                f"Statik marjin belirlenen sınırdan (%{sm_max:.1f}) yüksek. Yüksek trim sürtünmesi yaşanabilir, "
                "ağırlık merkezi geriye alınabilir ya da kuyruk etkisi azaltılabilir."
            )
        else:
            st.success("Statik stabilite belirlenen sınırlar içerisinde.")
    return sm


def render(mac, l_h, s_h, s_req, x_ac_wing, x_cg_mm, x_cg_after_drop_mm, cg_from_sheet):
    st.markdown("---")
    st.subheader("Longitudinal Static Stability Analysis")

    sm_range = st.slider(
        "Allowable Static Margin Range (% MAC)", min_value=-5.0, max_value=35.0, step=0.5,
        key="sm_range", help=TIPS["sm_range"],
    )
    sm_min, sm_max = sm_range

    tail_effectiveness = st.slider(
        "Tail Effectiveness Factor η_eff = (q_t/q) * (a_t/a_w) * (1 - dε/dα)",
        0.20,
        0.70,
        step=0.01,
        key="tail_eff",
        help="Represents dynamic pressure ratio, lift curve slope ratio, and downwash factor. " + TIPS["tail_eff"],
    )

    mac_mm = mac * 1000.0
    delta_x_np_mm = (l_h * 1000.0) * (s_h / s_req) * tail_effectiveness
    x_np = x_ac_wing + delta_x_np_mm

    np_col1, np_col2 = st.columns(2)
    np_col1.metric("Wing Aerodynamic Center (X_AC)", f"{x_ac_wing:.1f} mm")
    np_col2.metric(
        "Aircraft Neutral Point (X_NP)", f"{x_np:.1f} mm", delta=f"+{delta_x_np_mm:.1f} mm aft shift"
    )

    if not cg_from_sheet:
        st.error("The CG is an assumed value (see the notice at the top of the page). These static margins are not meaningful.")

    col_before, col_after = st.columns(2)
    _margin_column(col_before, "Before Payload Drop", x_cg_mm, x_np, mac_mm, sm_min, sm_max)
    _margin_column(col_after, "After Payload Drop", x_cg_after_drop_mm, x_np, mac_mm, sm_min, sm_max)
