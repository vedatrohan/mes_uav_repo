"""Sidebar: database loading and live mass buildup from Google Drive."""
import pandas as pd
import streamlit as st

from uav.data_sources import (
    database_sheet_id,
    design_sheet_gid,
    design_sheet_id,
    load_mass_table,
    load_motor_table,
    load_prop_table,
    motor_sheet_gid,
    propeller_sheet_gid,
)
from uav.mass import summarize_mass_table

FALLBACK_MTOW_KG = 3.0
FALLBACK_PAYLOAD_KG = 0.5
FALLBACK_X_CG_MM = 250.0


def _date_note(label, date_cells):
    shown = "; ".join(date_cells[:6]) + (f"; and {len(date_cells) - 6} more" if len(date_cells) > 6 else "")
    return (
        "error",
        f"{label} sheet: {len(date_cells)} number {'cell was' if len(date_cells) == 1 else 'cells were'} "
        "turned into dates by the spreadsheet and ignored "
        f"({shown}). Format those cells as numbers and retype them.",
    )


def _load_database(loader, gid, label, data_notes):
    try:
        df, missing, date_cells = loader(database_sheet_id, gid)
        if missing:
            data_notes.append(("warning", f"{label} sheet has no column for: {', '.join(missing)}."))
        if date_cells:
            data_notes.append(_date_note(label, date_cells))
        return df, None
    except Exception as e:
        return pd.DataFrame(), str(e)


def render():
    st.sidebar.header("Mass Buildup (Google Drive)")

    assumptions = []
    data_notes = []

    df_motors, motor_error = _load_database(load_motor_table, motor_sheet_gid, "Motor", data_notes)
    df_props, prop_error = _load_database(load_prop_table, propeller_sheet_gid, "Propeller", data_notes)

    live_mtow_kg = FALLBACK_MTOW_KG
    live_payload_kg = FALLBACK_PAYLOAD_KG
    x_cg_mm = FALLBACK_X_CG_MM
    x_cg_after_drop_mm = FALLBACK_X_CG_MM
    cg_from_sheet = False
    use_live_sheet = False

    fallback_text = (
        f"MTOW {FALLBACK_MTOW_KG:.1f} kg, payload {FALLBACK_PAYLOAD_KG:.1f} kg and CG {FALLBACK_X_CG_MM:.0f} mm "
        "from the nose (before and after the drop). CG and static margin results are not meaningful."
    )
    try:
        df_mass, missing, date_cells = load_mass_table(design_sheet_id, design_sheet_gid)
        if missing:
            data_notes.append(("warning", f"Mass sheet has no column for: {', '.join(missing)}."))
        if date_cells:
            data_notes.append(_date_note("Mass", date_cells))
        summary = summarize_mass_table(df_mass)
        data_notes.extend(summary["issues"])

        if summary["total_g"] > 0:
            live_mtow_kg = summary["total_g"] / 1000.0
            live_payload_kg = summary["payload_g"] / 1000.0
            use_live_sheet = True
            if summary["x_cg_mm"] is not None:
                x_cg_mm = summary["x_cg_mm"]
                x_cg_after_drop_mm = summary["x_cg_after_drop_mm"] if summary["x_cg_after_drop_mm"] is not None else x_cg_mm
                cg_from_sheet = True
            else:
                assumptions.append(
                    f"**CG**: no item in the mass sheet has an X coordinate. Using CG {FALLBACK_X_CG_MM:.0f} mm "
                    "from the nose before and after the drop. Static margin results are not meaningful."
                )

            st.sidebar.success("Mass table synced from Drive.")
            st.sidebar.metric("Live MTOW", f"{live_mtow_kg:.3f} kg")
            st.sidebar.metric("Payload Mass", f"{live_payload_kg:.3f} kg")
            st.sidebar.metric("Longitudinal CG (from Nose)", f"{x_cg_mm:.1f} mm")
            st.sidebar.metric("CG after Payload Drop", f"{x_cg_after_drop_mm:.1f} mm")
        else:
            df_mass = None
            assumptions.append(f"**Mass sheet is empty** (total mass 0). Using {fallback_text}")
    except Exception as e:
        df_mass = None
        assumptions.append(f"**Mass sheet could not be loaded** ({e}). Using {fallback_text}")

    if motor_error:
        data_notes.append(("error", f"Motor database could not be loaded: {motor_error}"))
    if prop_error:
        data_notes.append(("error", f"Propeller database could not be loaded: {prop_error}"))

    return dict(
        df_motors=df_motors,
        df_props=df_props,
        df_mass=df_mass,
        live_mtow_kg=live_mtow_kg,
        live_payload_kg=live_payload_kg,
        x_cg_mm=x_cg_mm,
        x_cg_after_drop_mm=x_cg_after_drop_mm,
        cg_from_sheet=cg_from_sheet,
        use_live_sheet=use_live_sheet,
        assumptions=assumptions,
        data_notes=data_notes,
    )
