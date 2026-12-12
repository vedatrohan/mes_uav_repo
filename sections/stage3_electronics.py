"""Stage 3: battery, motor and propeller selection."""
import streamlit as st

from uav.parsing import parse_prop_string, safe_get_coef


def render(df_motors, df_props):
    # ---------------------------------------------------------
    # 3. ELECTRONIC COMPONENTS
    # ---------------------------------------------------------
    st.header("3. Electronic Components")
    st.subheader("Battery Configuration")
    col_bat1, col_bat2 = st.columns(2)
    with col_bat1:
        batt_s = st.number_input("Battery Voltage (Cells / S)", min_value=1, max_value=14, value=4, step=1)
    with col_bat2:
        batt_cap = st.number_input("Battery Capacity (mAh)", min_value=100, max_value=50000, value=5000, step=100)

    total_energy_wh = (batt_cap / 1000.0) * batt_s * 3.7

    st.markdown("---")

    col_el1, col_el2 = st.columns(2)
    selected_motor_compatible_props = []

    # --- MOTOR COLUMN ---
    with col_el1:
        st.subheader("Motor Selection")
        motor_type = st.radio("Motor Definition", ["Database", "Custom"], horizontal=True)

        active_kv = 1000.0
        active_max_amp = 30.0
        active_max_power = 400.0
        active_ir_mohm = 50.0

        if motor_type == "Database":
            if not df_motors.empty:
                df_motors_clean = df_motors.copy()
                df_motors_clean["Display"] = (
                    df_motors_clean["Üretici"].astype(str)
                    + " "
                    + df_motors_clean["Model"].astype(str)
                    + " - "
                    + df_motors_clean["KV"].astype(str)
                    + "KV"
                )

                motor_choice = st.selectbox("Select a Motor", df_motors_clean["Display"].dropna().unique())
                motor_data = df_motors_clean[df_motors_clean["Display"] == motor_choice].iloc[0]

                active_kv = safe_get_coef(motor_data, "KV", 1000.0)
                active_max_amp = safe_get_coef(motor_data, "Max. Amper", 30.0)
                active_max_power = safe_get_coef(motor_data, "Max. Güç", 400.0)
                active_ir_mohm = safe_get_coef(motor_data, "İç Direnç (mOhm)", 50.0)

                st.info(
                    f"**Weight:** {motor_data.get('Ağırlık', 'N/A')} g  \n"
                    f"**Max Power:** {active_max_power} W  \n"
                    f"**Max Amps:** {active_max_amp} A  \n"
                    f"**Internal Res:** {active_ir_mohm} mΩ"
                )

                prop_cols = motor_data.index[10:]
                valid_props = motor_data[prop_cols].dropna().astype(str).tolist()
                selected_motor_compatible_props = [
                    p.strip() for p in valid_props if p.strip() and p.strip().lower() != "nan"
                ]
            else:
                st.warning("Motor database is empty or could not be loaded.")
        else:
            active_kv = st.number_input("KV Rating", min_value=10.0, value=1000.0, step=50.0)
            c_motor_weight = st.number_input("Motor Weight (g)", min_value=1.0, value=100.0, step=5.0)
            active_max_amp = st.number_input("Max Continuous Current (A)", min_value=1.0, value=30.0, step=1.0)
            active_max_power = st.number_input("Max Power (W)", min_value=1.0, value=400.0, step=10.0)
            active_ir_mohm = st.number_input("Internal Resistance (mOhm)", min_value=1.0, value=50.0, step=1.0)

        # --- RPM Math & Current Slider ---
        st.markdown("**Motor RPM Performance**")
        v_batt_nominal = batt_s * 3.7
        rpm_empty = active_kv * v_batt_nominal

        st.metric("No-Load RPM (Nominal Voltage)", f"{rpm_empty:,.0f} RPM", f"{v_batt_nominal:.1f} V")

        sim_current = st.slider(
            "Simulate Current Draw (A)", 0.0, float(active_max_amp), value=float(active_max_amp) / 2.0
        )
        v_drop = sim_current * (active_ir_mohm / 1000.0)
        rpm_loaded = active_kv * max(0.0, v_batt_nominal - v_drop)

        st.metric(
            f"Loaded Max RPM @ {sim_current:.1f}A",
            f"{rpm_loaded:,.0f} RPM",
            f"Voltage Drop: -{v_drop:.2f} V",
            delta_color="inverse",
        )

    with col_el2:
        st.subheader("Propeller Selection")
        prop_type = st.radio("Propeller Definition", ["Database", "Custom"], horizontal=True)

        active_prop_dia_inch = 10.0
        ct_coeffs = [0.0, 0.0, -0.05, 0.100]  # a(J^3), b(J^2), c(J), d(const)
        cp_coeffs = [0.0, 0.0, -0.02, 0.050]

        if prop_type == "Database":
            if not df_props.empty:
                df_props_clean = df_props.copy()
                df_props_clean["Display"] = (
                    df_props_clean["Üretici"].astype(str)
                    + " "
                    + df_props_clean["Diameter"].astype(str)
                    + "x"
                    + df_props_clean["Pitch"].astype(str)
                )

                if motor_type == "Database" and selected_motor_compatible_props:
                    st.caption("Filtered to compatible propellers for selected motor:")
                    prop_options = selected_motor_compatible_props
                else:
                    prop_options = df_props_clean["Display"].dropna().unique()

                prop_choice = st.selectbox("Select a Propeller", prop_options)

                target_dia, target_pitch = parse_prop_string(prop_choice)
                prop_data = None

                if target_dia is not None and target_pitch is not None:
                    for idx, row in df_props_clean.iterrows():
                        try:
                            db_dia = safe_get_coef(row, "Diameter", -1.0)
                            db_pitch = safe_get_coef(row, "Pitch", -1.0)
                            if abs(db_dia - target_dia) < 0.05 and abs(db_pitch - target_pitch) < 0.05:
                                prop_data = row
                                break
                        except Exception:
                            continue

                if prop_data is not None:
                    active_prop_dia_inch = safe_get_coef(prop_data, "Diameter", 10.0)
                    st.success(
                        f"Matched Profile: **{prop_data.get('Üretici', '')} {active_prop_dia_inch}x{prop_data.get('Pitch', '')}**"
                    )

                    ct_coeffs = [
                        safe_get_coef(prop_data, "CT vs J (a)"),
                        safe_get_coef(prop_data, "CT vs J (b)"),
                        safe_get_coef(prop_data, "CT vs J (c)"),
                        safe_get_coef(prop_data, "CT vs J (d)"),
                    ]
                    cp_coeffs = [
                        safe_get_coef(prop_data, "CP vs J (a)"),
                        safe_get_coef(prop_data, "CP vs J (b)"),
                        safe_get_coef(prop_data, "CP vs J (c)"),
                        safe_get_coef(prop_data, "CP vs J (d)"),
                    ]
                else:
                    st.warning(
                        f"Extracted [Dia: {target_dia}\", Pitch: {target_pitch}\"] from '{prop_choice}', "
                        "but no exact match exists in the Propeller Database. Using fallback coefficients."
                    )
            else:
                st.warning("Propeller database is empty or could not be loaded.")

        else:
            active_prop_dia_inch = st.number_input("Diameter (inch)", min_value=1.0, value=10.0, step=0.5)
            c_prop_pitch = st.number_input("Pitch (inch)", min_value=1.0, value=4.5, step=0.5)

            st.markdown("**Thrust Coefficient ($C_T$) Curve Fits**")
            st.caption("Format: $C_T = a J^3 + b J^2 + c J + d$")
            ct1, ct2, ct3, ct4 = st.columns(4)
            ct_coeffs[0] = ct1.number_input("$C_T$ (a - cubic)", value=0.0000, format="%.4f")
            ct_coeffs[1] = ct2.number_input("$C_T$ (b - square)", value=0.0000, format="%.4f")
            ct_coeffs[2] = ct3.number_input("$C_T$ (c - linear)", value=-0.0500, format="%.4f")
            ct_coeffs[3] = ct4.number_input("$C_T$ (d - const)", value=0.1000, format="%.4f")

            st.markdown("**Power Coefficient ($C_P$) Curve Fits**")
            st.caption("Format: $C_P = a J^3 + b J^2 + c J + d$")
            cp1, cp2, cp3, cp4 = st.columns(4)
            cp_coeffs[0] = cp1.number_input("$C_P$ (a - cubic)", value=0.0000, format="%.4f")
            cp_coeffs[1] = cp2.number_input("$C_P$ (b - square)", value=0.0000, format="%.4f")
            cp_coeffs[2] = cp3.number_input("$C_P$ (c - linear)", value=-0.0200, format="%.4f")
            cp_coeffs[3] = cp4.number_input("$C_P$ (d - const)", value=0.0500, format="%.4f")
    return dict(
        batt_cap=batt_cap,
        total_energy_wh=total_energy_wh,
        active_kv=active_kv,
        active_max_amp=active_max_amp,
        active_max_power=active_max_power,
        active_ir_mohm=active_ir_mohm,
        v_batt_nominal=v_batt_nominal,
        rpm_empty=rpm_empty,
        active_prop_dia_inch=active_prop_dia_inch,
        ct_coeffs=ct_coeffs,
        cp_coeffs=cp_coeffs,
    )
