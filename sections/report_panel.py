"""Report figures export panel."""
import re

import streamlit as st

from uav import report

_KEY = "report_files"


def render(ctx):
    st.markdown("---")
    st.header("12. Report Figures")
    st.caption(
        "The key graphs and diagrams for the design report, one per page: requirements, constraint diagram, mission "
        "profiles, power per segment, planform and balance, drag buildup, spanwise lift, propeller operating points, "
        "mass and CG (when the mass sheet is loaded) and the last parameter sweep (when one was run)."
    )
    ss = st.session_state
    name = (ss.get("cfg_name") or "").strip() or "MES UAV"
    if st.button("Generate report figures", help="Draws every figure from the current design; takes a few seconds."):
        figures = report.build_figures(ss["analysis_cache"], ctx.get("df_mass"), ss.get("sweep_result"), title=name)
        try:
            ss[_KEY] = {"pdf": report.to_pdf(figures), "zip": report.to_png_zip(figures),
                        "names": [n for n, _ in figures], "title": name}
        finally:
            report.close(figures)

    files = ss.get(_KEY)
    if not files:
        return
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", files["title"]).strip("_") or "report"
    c1, c2 = st.columns(2)
    c1.download_button("Download figures (.pdf)", files["pdf"], file_name=f"{slug}_figures.pdf",
                       mime="application/pdf", use_container_width=True,
                       help="All figures in one PDF, one per A4 landscape page.")
    c2.download_button("Download figures (.png, zip)", files["zip"], file_name=f"{slug}_figures.zip",
                       mime="application/zip", use_container_width=True,
                       help="Each figure as a 200 dpi PNG, ready to place in the report.")
    st.caption("Figures: " + ", ".join(n.split("_", 1)[1].replace("_", " ") for n in files["names"]))
