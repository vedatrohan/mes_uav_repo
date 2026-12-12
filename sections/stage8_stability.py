"""Longitudinal static stability (neutral point and static margin)."""
import streamlit as st


def render(mac, l_h, s_h, s_req, x_ac_wing, x_cg_mm):
    st.markdown("---")
    st.subheader("Longitudinal Static Stability Analysis")

    sm_range = st.slider(
        "Allowable Static Margin Range (% MAC)",
        min_value=-5.0,
        max_value=35.0,
        step=0.5,
        key="sm_range",
    )
    sm_min, sm_max = sm_range

    tail_effectiveness = st.slider(
        "Tail Effectiveness Factor η_eff = (q_t/q) * (a_t/a_w) * (1 - dε/dα)",
        0.20,
        0.70,
        0.45,
        step=0.01,
        help="Represents dynamic pressure ratio, lift curve slope ratio, and downwash factor.",
    )

    mac_mm = mac * 1000.0
    delta_x_np_mm = (l_h * 1000.0) * (s_h / s_req) * tail_effectiveness

    x_np = x_ac_wing + delta_x_np_mm
    true_static_margin = ((x_np - x_cg_mm) / mac_mm) * 100.0

    np_col1, np_col2, np_col3 = st.columns(3)
    np_col1.metric("Wing Aerodynamic Center (X_AC)", f"{x_ac_wing:.1f} mm")
    np_col2.metric(
        "Aircraft Neutral Point (X_NP)", f"{x_np:.1f} mm", delta=f"+{delta_x_np_mm:.1f} mm aft shift"
    )
    np_col3.metric("Static Margin (SM)", f"{true_static_margin:.1f} % MAC")

    if true_static_margin < sm_min:
        st.error(
            f"Statik marjin belirlenen sınırın (%{sm_min:.1f}) altında. Ağırlık merkezi öne kaydırılmalı ya da kuyruk hacmi/kolu arttırılmalı."
        )
    elif true_static_margin > sm_max:
        st.warning(
            f"Statik marjin belirlenen sınırdan (%{sm_max:.1f}) yüksek. Yüksek trim sürtünmesi yaşanabilir, ağırlık merkezi geriye alınabilir ya da kuyruk etkisi azaltılabilir."
        )
    else:
        st.success("Statik stabilite belirlenen sınırlar içerisinde.")
