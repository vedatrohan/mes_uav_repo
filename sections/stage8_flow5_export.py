"""Flow5 XML export download buttons."""
import streamlit as st

from uav.flow5 import generate_flow5_masses_xml, generate_flow5_plane_xml


def render(
    x_le_wing,
    c_root,
    c_tip,
    wingspan_total,
    x_ac_wing,
    l_h,
    c_root_h,
    b_h,
    c_tip_h,
    l_v,
    c_root_v,
    b_v,
    c_tip_v,
    use_live_sheet,
    df_mass,
):
    st.header("8. Flow5 Export")
    st.markdown("Generate XML definitions for Flow5 geometry and mass/inertia modeling.")

    # Layout for the download buttons
    col_export1, col_export2 = st.columns(2)

    with col_export1:
        st.subheader("Geometry Export")
        try:
            plane_xml_data = generate_flow5_plane_xml(
            x_le_wing, c_root, c_tip, wingspan_total, x_ac_wing,
            l_h, c_root_h, b_h, c_tip_h,
            l_v, c_root_v, b_v, c_tip_v,
        )
            st.download_button(
                label="💾 Download Flow5 Plane Geometry (.xml)",
                data=plane_xml_data,
                file_name="UAV_Geometry.xml",
                mime="application/xml",
                help="Generates an XML file with Wing, Horizontal Tail, and Vertical Tail definitions."
            )
        except Exception as e:
            st.error(f"Could not generate geometry XML: {e}")

    with col_export2:
        st.subheader("Point Mass / Inertia Export")
        if use_live_sheet and df_mass is not None and not df_mass.empty:
            try:
                mass_xml_data = generate_flow5_masses_xml(df_mass)
                st.download_button(
                    label="📦 Download Flow5 Point Masses (.xml)",
                    data=mass_xml_data,
                    file_name="UAV_PointMasses.xml",
                    mime="application/xml",
                    help="Generates an <Inertia> XML block populated directly from your Google Sheets mass buildup."
                )
            except Exception as e:
                st.error(f"Could not generate mass XML: {e}")
        else:
            st.info("Live Mass Sheet is empty or not loaded. Point Mass generation is disabled.")
