"""Sidebar: database loading and live mass buildup from Google Drive."""
import streamlit as st

from uav.data_sources import (
    database_sheet_id,
    design_sheet_gid,
    design_sheet_id,
    load_and_clean_mass_table,
    load_gsheet_csv,
    motor_sheet_gid,
    propeller_sheet_gid,
)


def render():
    # -------------------------------------------------------------
    # GOOGLE DRIVE / SHEETS MASS BUILDUP INGESTION
    # -------------------------------------------------------------
    st.sidebar.header("Mass Buildup (Google Drive)")

    df_motors = load_gsheet_csv(database_sheet_id, motor_sheet_gid, header_row=2)
    df_props = load_gsheet_csv(database_sheet_id, propeller_sheet_gid, header_row=1)

    # Fallbacks
    live_mtow_kg = 3.0
    live_payload_kg = 0.5
    x_cg_mm = 250.0
    use_live_sheet = False
    df_mass = None

    try:
        df_mass = load_and_clean_mass_table(design_sheet_id, design_sheet_gid)
        total_mass_gr = df_mass["Ağırlık(gr)"].sum()

        if total_mass_gr > 0:
            live_mtow_kg = total_mass_gr / 1000.0

            if "X (mm)" in df_mass.columns:
                total_moment_x = (df_mass["Ağırlık(gr)"] * df_mass["X (mm)"]).sum()
                x_cg_mm = total_moment_x / total_mass_gr

            if "Kategori" in df_mass.columns:
                norm_categories = (
                    df_mass["Kategori"]
                    .astype(str)
                    .str.lower()
                    .str.replace("ı", "i")
                    .str.replace("ü", "u")
                    .str.strip()
                )
                payload_mask = norm_categories.str.contains("faydali yuk|payload", regex=True)
                payload_mass_gr = df_mass.loc[payload_mask, "Ağırlık(gr)"].sum()
                live_payload_kg = payload_mass_gr / 1000.0

            st.sidebar.success("Mass table synced from Drive.")
            st.sidebar.metric("Live MTOW", f"{live_mtow_kg:.3f} kg")
            st.sidebar.metric("Payload Mass", f"{live_payload_kg:.3f} kg")
            st.sidebar.metric("Longitudinal CG (from Nose)", f"{x_cg_mm:.1f} mm")
            use_live_sheet = True
        else:
            st.sidebar.warning("Mass table is empty (sum = 0). Using manual defaults.")
    except Exception as e:
        st.sidebar.warning(f"Could not load live sheet: {e}")
        st.sidebar.info("Falling back to manual weights.")
    return dict(
        df_motors=df_motors,
        df_props=df_props,
        df_mass=df_mass,
        live_mtow_kg=live_mtow_kg,
        live_payload_kg=live_payload_kg,
        x_cg_mm=x_cg_mm,
        use_live_sheet=use_live_sheet,
    )
