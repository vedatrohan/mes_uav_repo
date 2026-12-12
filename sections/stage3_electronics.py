"""Stage 3: battery, motor and propeller selection."""
import pandas as pd
import streamlit as st

from uav.parsing import parse_prop_string
from uav.config import add_config_note
from uav.propulsion import GENERIC_CP, GENERIC_CT
from uav.tooltips import TIPS

FALLBACK_MOTOR = {"kv": 1000.0, "max_current_a": 30.0, "max_power_w": 400.0, "resistance_mohm": 50.0, "no_load_current_a": 1.0}
_MOTOR_LABELS = {
    "kv": ("KV", ""),
    "max_current_a": ("max current", "A"),
    "max_power_w": ("max power", "W"),
    "resistance_mohm": ("internal resistance", "mΩ"),
    "no_load_current_a": ("no-load current", "A"),
}


def _num(row, field):
    val = row.get(field) if field in row else None
    return float(val) if val is not None and pd.notna(val) else None


def _fmt(v):
    return f"{v:g}"


def _generic_curve_text():
    return (
        f"CT = {GENERIC_CT[3]:.3f} - {abs(GENERIC_CT[2]):.3f} J and CP = {GENERIC_CP[3]:.3f} - {abs(GENERIC_CP[2]):.3f} J. "
        "RPM, current, efficiency and battery results are not meaningful"
    )


def render(df_motors, df_props):
    st.header("3. Electronic Components")
    st.subheader("Battery Configuration")
    col_bat1, col_bat2 = st.columns(2)
    with col_bat1:
        batt_s = st.number_input(
            "Battery Voltage (Cells / S)", min_value=1, max_value=14, step=1, key="batt_s", help=TIPS["batt_s"]
        )
    with col_bat2:
        batt_cap = st.number_input(
            "Battery Capacity (mAh)", min_value=100, max_value=50000, step=100, key="batt_cap", help=TIPS["batt_cap"]
        )

    total_energy_wh = (batt_cap / 1000.0) * batt_s * 3.7

    st.markdown("---")

    assumptions = []
    col_el1, col_el2 = st.columns(2)
    compatible_props = []

    with col_el1:
        st.subheader("Motor Selection")
        motor_type = st.radio("Motor Definition", ["Database", "Custom"], horizontal=True, key="motor_type", help=TIPS["motor_type"])

        motor = dict(FALLBACK_MOTOR)

        if motor_type == "Database":
            if not df_motors.empty:
                display = (
                    df_motors["maker"].fillna("").astype(str) + " " + df_motors["model"].astype(str)
                    + " - " + df_motors["kv"].map(_fmt) + "KV"
                )
                motor_options = list(display.unique())
                saved = st.session_state.get("motor_choice")
                if saved is not None and saved not in motor_options:
                    add_config_note(f"Motor {saved} is not in the motor database; using {motor_options[0]}.")
                    assumptions.append(f"**Saved motor {saved}** is not in the motor database. Using {motor_options[0]}.")
                    del st.session_state["motor_choice"]
                motor_choice = st.selectbox(
                    "Select a Motor", motor_options, key="motor_choice", help=TIPS["motor_choice"]
                )
                motor_data = df_motors[display == motor_choice].iloc[0]

                missing = []
                for field in motor:
                    val = _num(motor_data, field)
                    if val is not None and val > 0:
                        motor[field] = val
                    elif field != "kv":
                        missing.append(field)
                if missing:
                    used = ", ".join(f"{_MOTOR_LABELS[f][0]} {_fmt(motor[f])} {_MOTOR_LABELS[f][1]}".rstrip() for f in missing)
                    assumptions.append(f"**Motor {motor_choice}** has no value in the database for: {used} (assumed).")

                mass = _num(motor_data, "mass_g")
                st.info(
                    f"**Weight:** {_fmt(mass) if mass is not None else 'N/A'} g  \n"
                    f"**Max Power:** {_fmt(motor['max_power_w'])} W  \n"
                    f"**Max Amps:** {_fmt(motor['max_current_a'])} A  \n"
                    f"**Internal Res:** {_fmt(motor['resistance_mohm'])} mΩ  \n"
                    f"**No-Load Current:** {_fmt(motor['no_load_current_a'])} A"
                )
                compatible_props = list(motor_data.get("props", []) or [])
            else:
                st.warning("Motor database is empty or could not be loaded.")
                used = ", ".join(f"{_MOTOR_LABELS[f][0]} {_fmt(v)} {_MOTOR_LABELS[f][1]}".rstrip() for f, v in motor.items())
                assumptions.append(f"**Motor database not loaded.** Using a generic motor: {used}.")
        else:
            motor["kv"] = st.number_input("KV Rating", min_value=10.0, step=50.0, key="c_motor_kv", help=TIPS["kv"])
            st.number_input("Motor Weight (g)", min_value=1.0, step=5.0, key="c_motor_weight", help=TIPS["motor_weight"])
            motor["max_current_a"] = st.number_input(
                "Max Continuous Current (A)", min_value=1.0, step=1.0, key="c_motor_max_amp", help=TIPS["max_amp"]
            )
            motor["max_power_w"] = st.number_input(
                "Max Power (W)", min_value=1.0, step=10.0, key="c_motor_max_power", help=TIPS["max_power"]
            )
            motor["resistance_mohm"] = st.number_input(
                "Internal Resistance (mOhm)", min_value=1.0, step=1.0, key="c_motor_ir", help=TIPS["ir_mohm"]
            )
            motor["no_load_current_a"] = st.number_input(
                "No-Load Current I0 (A)", min_value=0.0, step=0.1, format="%.2f", key="c_motor_i0", help=TIPS["i0"]
            )

        esc_col1, esc_col2 = st.columns(2)
        esc_max_current = esc_col1.number_input(
            "ESC Max Continuous Current (A)", min_value=1.0, step=5.0, key="esc_max_current",
            help=TIPS["esc_max_current"],
        )
        eta_esc = esc_col2.number_input(
            "ESC Efficiency", min_value=0.70, max_value=1.0, step=0.01, key="eta_esc", help=TIPS["eta_esc"]
        )

        st.markdown("**Motor RPM Performance**")
        v_batt_nominal = batt_s * 3.7
        rpm_empty = motor["kv"] * v_batt_nominal

        st.metric("No-Load RPM (Nominal Voltage)", f"{rpm_empty:,.0f} RPM", f"{v_batt_nominal:.1f} V")

        sim_current = st.slider(
            "Simulate Current Draw (A)", 0.0, float(motor["max_current_a"]),
            value=float(motor["max_current_a"]) / 2.0, help=TIPS["sim_current"],
        )
        v_drop = sim_current * (motor["resistance_mohm"] / 1000.0)
        rpm_loaded = motor["kv"] * max(0.0, v_batt_nominal - v_drop)

        st.metric(
            f"Loaded Max RPM @ {sim_current:.1f}A",
            f"{rpm_loaded:,.0f} RPM",
            f"Voltage Drop: -{v_drop:.2f} V",
            delta_color="inverse",
        )

    with col_el2:
        st.subheader("Propeller Selection")
        prop_type = st.radio("Propeller Definition", ["Database", "Custom"], horizontal=True, key="prop_type", help=TIPS["prop_type"])

        active_prop_dia_inch = 10.0
        ct_coeffs = list(GENERIC_CT)
        cp_coeffs = list(GENERIC_CP)
        prop_is_generic = False

        if prop_type == "Database":
            if not df_props.empty:
                prop_display = (
                    df_props["maker"].fillna("").astype(str) + " "
                    + df_props["diameter_in"].map(_fmt) + "x" + df_props["pitch_in"].map(_fmt)
                )

                if motor_type == "Database" and compatible_props:
                    st.caption("Filtered to compatible propellers for selected motor:")
                    prop_options = compatible_props
                else:
                    prop_options = prop_display.unique()
                prop_options = list(prop_options)
                saved = st.session_state.get("prop_choice")
                if saved is not None and saved not in prop_options:
                    add_config_note(f"Propeller {saved} is not in the list for this motor; using {prop_options[0]}.")
                    assumptions.append(f"**Saved propeller {saved}** is not in the list for this motor. Using {prop_options[0]}.")
                    del st.session_state["prop_choice"]

                prop_choice = st.selectbox(
                    "Select a Propeller", prop_options, key="prop_choice", help=TIPS["prop_choice"]
                )

                target_dia, target_pitch = parse_prop_string(prop_choice)
                prop_data = None

                if target_dia is not None and target_pitch is not None:
                    match = df_props[
                        ((df_props["diameter_in"] - target_dia).abs() < 0.05)
                        & ((df_props["pitch_in"] - target_pitch).abs() < 0.05)
                    ]
                    if not match.empty:
                        prop_data = match.iloc[0]

                if prop_data is not None:
                    active_prop_dia_inch = float(prop_data["diameter_in"])
                    st.success(
                        f"Matched Profile: **{prop_data.get('maker', '')} "
                        f"{_fmt(active_prop_dia_inch)}x{_fmt(prop_data['pitch_in'])}**"
                    )
                    ct_coeffs = [float(prop_data.get(f"ct_{c}", 0.0) or 0.0) for c in "abcd"]
                    cp_coeffs = [float(prop_data.get(f"cp_{c}", 0.0) or 0.0) for c in "abcd"]
                    ct_coeffs = [0.0 if pd.isna(v) else v for v in ct_coeffs]
                    cp_coeffs = [0.0 if pd.isna(v) else v for v in cp_coeffs]
                else:
                    prop_is_generic = True
                    if target_dia is not None:
                        active_prop_dia_inch = target_dia
                    st.warning(
                        f"Extracted [Dia: {target_dia}\", Pitch: {target_pitch}\"] from '{prop_choice}', "
                        "but no exact match exists in the Propeller Database. Using fallback coefficients."
                    )
                    assumptions.append(
                        f"**Propeller {prop_choice}** has no curve in the propeller database. Using diameter "
                        f"{_fmt(active_prop_dia_inch)} in and the generic curve {_generic_curve_text()}."
                    )
            else:
                prop_is_generic = True
                st.warning("Propeller database is empty or could not be loaded.")
                assumptions.append(
                    f"**Propeller database not loaded.** Using a {_fmt(active_prop_dia_inch)} in propeller with "
                    f"the generic curve {_generic_curve_text()}."
                )

        else:
            active_prop_dia_inch = st.number_input(
                "Diameter (inch)", min_value=1.0, step=0.5, key="c_prop_dia", help=TIPS["prop_dia"]
            )
            st.number_input("Pitch (inch)", min_value=1.0, step=0.5, key="c_prop_pitch", help=TIPS["prop_pitch"])

            st.markdown("**Thrust Coefficient ($C_T$) Curve Fits**")
            st.caption("Format: $C_T = a J^3 + b J^2 + c J + d$")
            ct1, ct2, ct3, ct4 = st.columns(4)
            ct_coeffs[0] = ct1.number_input("$C_T$ (a - cubic)", key="ct_a", format="%.4f", help=TIPS["prop_coef"])
            ct_coeffs[1] = ct2.number_input("$C_T$ (b - square)", key="ct_b", format="%.4f", help=TIPS["prop_coef"])
            ct_coeffs[2] = ct3.number_input("$C_T$ (c - linear)", key="ct_c", format="%.4f", help=TIPS["prop_coef"])
            ct_coeffs[3] = ct4.number_input("$C_T$ (d - const)", key="ct_d", format="%.4f", help=TIPS["prop_coef"])

            st.markdown("**Power Coefficient ($C_P$) Curve Fits**")
            st.caption("Format: $C_P = a J^3 + b J^2 + c J + d$")
            cp1, cp2, cp3, cp4 = st.columns(4)
            cp_coeffs[0] = cp1.number_input("$C_P$ (a - cubic)", key="cp_a", format="%.4f", help=TIPS["prop_coef"])
            cp_coeffs[1] = cp2.number_input("$C_P$ (b - square)", key="cp_b", format="%.4f", help=TIPS["prop_coef"])
            cp_coeffs[2] = cp3.number_input("$C_P$ (c - linear)", key="cp_c", format="%.4f", help=TIPS["prop_coef"])
            cp_coeffs[3] = cp4.number_input("$C_P$ (d - const)", key="cp_d", format="%.4f", help=TIPS["prop_coef"])

    return dict(
        batt_cap=batt_cap,
        total_energy_wh=total_energy_wh,
        active_kv=motor["kv"],
        active_max_amp=motor["max_current_a"],
        active_max_power=motor["max_power_w"],
        active_ir_mohm=motor["resistance_mohm"],
        active_i0_a=motor["no_load_current_a"],
        eta_esc=eta_esc,
        esc_max_current=esc_max_current,
        v_batt_nominal=v_batt_nominal,
        rpm_empty=rpm_empty,
        active_prop_dia_inch=active_prop_dia_inch,
        ct_coeffs=ct_coeffs,
        cp_coeffs=cp_coeffs,
        prop_is_generic=prop_is_generic,
        stage3_assumptions=assumptions,
    )
