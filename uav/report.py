"""Report figures: the key graphs and diagrams as a PDF (one per page) and as PNG files."""
import io
import textwrap
import zipfile
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Polygon, Rectangle  # noqa: E402

from uav.charts import sweep_matplotlib  # noqa: E402
from uav.engine import spanwise_cl_ratio  # noqa: E402
from uav.propulsion import calc_poly  # noqa: E402

A4_LANDSCAPE = (11.69, 8.27)
STATUS_COLORS = {"PASS": "#d7efdc", "WARN": "#fbe8c8", "FAIL": "#f6d0cc"}


def _footer(fig, title):
    fig.text(0.99, 0.01, f"{title}  |  {date.today():%d.%m.%Y}", ha="right", va="bottom", fontsize=7, color="gray")


def fig_requirements(rows):
    fig, ax = plt.subplots(figsize=A4_LANDSCAPE)
    ax.axis("off")
    widths = (16, 48, 58)
    cells = [[textwrap.fill(code, widths[0]), textwrap.fill(req, widths[1]), textwrap.fill(val, widths[2]), status]
             for code, req, val, status in rows]
    table = ax.table(cellText=cells, colLabels=["Code", "Requirement", "This design", "Status"], loc="upper center",
                     colWidths=[0.14, 0.38, 0.40, 0.08], cellLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    line_h = 0.032
    for (r, c), cell in table.get_celld().items():
        lines = 1 if r == 0 else max(str(v).count("\n") + 1 for v in cells[r - 1])
        cell.set_height(line_h * (lines + 0.8))
        cell.PAD = 0.03
        if r == 0:
            cell.set_facecolor("#e6e6e6")
            cell.set_text_props(weight="bold")
        elif c == 3:
            cell.set_facecolor(STATUS_COLORS.get(cells[r - 1][3], "white"))
    passed = sum(r[3] == "PASS" for r in rows)
    ax.set_title(f"Competition requirements: {passed} of {len(rows)} pass", fontsize=13, pad=12)
    return fig


def fig_constraint(res):
    sz, inputs = res["sizing"], res["inputs"]
    g = float(inputs["g"])
    ws = np.linspace(1.0, float(inputs["max_ws_plot"]) * g, 300)
    curves = sz["curves"](ws)
    fig, ax = plt.subplots(figsize=A4_LANDSCAPE)
    colors = {"Cruise": "crimson", "Climb": "royalblue", "Turn": "purple", "Takeoff Ground Run": "forestgreen"}
    for name, vals in curves.items():
        label = f"Turn ({sz['turn']['name']}, {sz['turn']['bank']:.0f}°)" if name == "Turn" else name
        ax.plot(ws / g, vals, label=label, color=colors.get(name))
    upper = np.maximum.reduce(list(curves.values()))
    mask = ws / g <= sz["ws_kgm2"]
    ax.fill_between(ws[mask] / g, upper[mask], float(inputs["max_pw_plot"]), color="lightgray", alpha=0.5,
                    label="Feasible region")
    ax.axvline(sz["ws_kgm2"], color="black", ls="--", lw=1.2, label="Stall limit")
    ax.plot(sz["ws_kgm2"], sz["pw_design"], "o", color="red", ms=8,
            label=f"Design point ({sz['ws_kgm2']:.2f} kg/m², {sz['pw_design']:.0f} W/kg, {sz['governing']})")
    ax.set_xlim(0, float(inputs["max_ws_plot"]))
    ax.set_ylim(0, float(inputs["max_pw_plot"]))
    ax.set_xlabel("Wing loading W/S (kg/m²)")
    ax.set_ylabel("Electrical power loading P/W (W/kg)")
    ax.set_title("Constraint diagram")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9)
    return fig


def _profile(ax, res, title):
    t, alt, soc = [0.0], [0.0], [100.0]
    for p, rec in zip(res["physics"], res["energy"]["records"]):
        t.append(t[-1] + p["time_min"])
        alt.append(p["alt_end"])
        soc.append(rec["Ending SOC (%)"])
    ax.plot(t, alt, color="navy", marker="o", ms=3)
    ax.set_ylabel("Altitude (m)", color="navy")
    ax.set_xlabel("Time (min)")
    ax.set_ylim(0, max(max(alt), 1.0) * 1.3)
    for i, p in enumerate(res["physics"]):
        if i % 2 == 0:
            ax.axvspan(t[i], t[i + 1], color="#f2f2f2", zorder=0)
        ax.text((t[i] + t[i + 1]) / 2, 0.04, p["name"], transform=ax.get_xaxis_transform(), rotation=90,
                ha="center", va="bottom", fontsize=7, color="dimgray")
    ax2 = ax.twinx()
    ax2.plot(t, soc, color="crimson", ls="--")
    ax2.axhline(float(res["inputs"]["reserve_soc"]), color="crimson", ls=":", lw=1)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Battery SOC (%)", color="crimson")
    ax.set_title(title, fontsize=11)
    ax.grid(alpha=0.3)


def fig_profiles(task2, task1):
    fig, axes = plt.subplots(2, 1, figsize=A4_LANDSCAPE)
    _profile(axes[0], task2, f"Task 2 mission: {task2['energy']['total_min']:.1f} min, "
                             f"{task2['summary']['battery_used_pct']:.0f}% battery")
    _profile(axes[1], task1, f"Task 1 mission: {task1['task1']['laps']:.1f} figure-eight laps, "
                             f"{task1['summary']['battery_used_pct']:.0f}% battery")
    fig.tight_layout()
    return fig


def fig_power(task2, task1):
    fig, axes = plt.subplots(1, 2, figsize=A4_LANDSCAPE, sharey=True)
    for ax, res, title in ((axes[0], task2, "Task 2"), (axes[1], task1, "Task 1")):
        names = [p["name"] for p in res["physics"]]
        power = [r["Total Power (W)"] for r in res["energy"]["records"]]
        current = [r["Current Draw (A)"] for r in res["energy"]["records"]]
        bars = ax.bar(range(len(names)), power, color="steelblue")
        for b, c in zip(bars, current):
            ax.annotate(f"{c:.1f} A", (b.get_x() + b.get_width() / 2, b.get_height()), ha="center", va="bottom",
                        fontsize=8)
        ax.set_xticks(range(len(names)), names, rotation=30, ha="right", fontsize=8)
        ax.set_title(f"{title}: battery power per segment (current above bars)", fontsize=10)
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("Battery power (W)")
    fig.tight_layout()
    return fig


def fig_planform(res, cg_known):
    inputs, w, t, st_ = res["inputs"], res["wing"], res["tails"], res["stability"]
    mm = 1000.0
    x_le, b2 = float(inputs["x_le_wing"]), w["span"] * mm / 2
    fig, ax = plt.subplots(figsize=A4_LANDSCAPE)
    fl, fd = float(inputs["fuse_len"]) * mm, float(inputs["fuse_dia"]) * mm
    x_ac_h = w["x_ac_mm"] + float(inputs["l_h"]) * mm
    x_le_h = x_ac_h - 0.25 * t["mac_h"] * mm
    ax.add_patch(Rectangle((0, -fd / 2), fl, fd, fc="#d9d9d9", ec="black", lw=1))
    tail_end = x_le_h + t["c_root_h"] * mm
    bl, bd = float(inputs["boom_len"]) * mm, max(float(inputs["boom_dia"]) * mm, 4.0)
    if bl > 0:
        ax.add_patch(Rectangle((fl, -bd / 2), max(bl, tail_end - fl), bd, fc="#bfbfbf", ec="black", lw=0.8))
    elif tail_end > fl:
        ax.plot([fl, tail_end], [0, 0], color="gray", ls="--", lw=1)
    for sign in (1, -1):
        ax.add_patch(Polygon([(x_le, 0), (x_le, sign * b2), (x_le + w["c_tip"] * mm, sign * b2),
                              (x_le + w["c_root"] * mm, 0)], fc="#cfe2f3", ec="black", lw=1))
        bh2 = t["b_h"] * mm / 2
        ax.add_patch(Polygon([(x_le_h, 0), (x_le_h, sign * bh2), (x_le_h + t["c_tip_h"] * mm, sign * bh2),
                              (x_le_h + t["c_root_h"] * mm, 0)], fc="#cfe2f3", ec="black", lw=1))
    x_le_v = w["x_ac_mm"] + float(inputs["l_v"]) * mm - 0.25 * t["c_root_v"] * mm
    ax.plot([x_le_v, x_le_v + t["c_root_v"] * mm], [0, 0], color="darkblue", lw=4, solid_capstyle="butt",
            label="Vertical tail root")
    ax.plot(w["x_ac_mm"], 0, "^", color="black", ms=9, label=f"Wing AC {w['x_ac_mm']:.0f} mm")
    ax.plot(st_["x_np_mm"], 0, "D", color="purple", ms=8, label=f"Neutral point {st_['x_np_mm']:.0f} mm")
    cg_note = "" if cg_known else " (assumed)"
    ax.plot(res["x_cg_mm"], 0, "o", color="red", ms=9,
            label=f"CG before drop {res['x_cg_mm']:.0f} mm, SM {st_['sm_before']:.1f}%{cg_note}")
    ax.plot(res["x_cg_after_mm"], 0, "o", mfc="none", mec="red", ms=11, mew=2,
            label=f"CG after drop {res['x_cg_after_mm']:.0f} mm, SM {st_['sm_after']:.1f}%{cg_note}")
    fig.text(0.02, 0.025, f"b = {w['span']:.2f} m, S = {res['sizing']['s_req']:.3f} m², AR = {float(inputs['ar']):.1f}, "
             f"MAC = {w['mac'] * 100:.1f} cm  |  S_H = {t['s_h']:.3f} m², S_V = {t['s_v']:.3f} m², "
             f"l_H = {float(inputs['l_h']):.2f} m", fontsize=9)
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.set_xlabel("x from nose (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title("Planform and balance (top view, to scale)")
    ax.legend(fontsize=9, loc="upper left", bbox_to_anchor=(1.02, 1.0), borderaxespad=0)
    ax.grid(alpha=0.2)
    fig.subplots_adjust(left=0.07, right=0.62, top=0.93, bottom=0.14)
    return fig


def fig_drag(res):
    rows = [r for r in res["drag_rows"] if r["CD0"] > 0]
    total = res["cd0_buildup"]
    fig, ax = plt.subplots(figsize=A4_LANDSCAPE)
    names = [r["Component"] for r in rows]
    vals = [r["CD0"] for r in rows]
    bars = ax.barh(names, vals, color="indianred")
    for b, v in zip(bars, vals):
        ax.annotate(f"{v:.4f} ({v / total * 100:.0f}%)", (b.get_width(), b.get_y() + b.get_height() / 2),
                    xytext=(4, 0), textcoords="offset points", va="center", fontsize=9)
    ax.invert_yaxis()
    used = float(res["inputs"]["cd0_active"])
    ax.set_title(f"Drag buildup: CD0 = {total:.4f} (value used in the analysis: {used:.4f})")
    ax.set_xlabel("CD0 contribution")
    ax.set_xlim(0, max(vals) * 1.35)
    ax.grid(axis="x", alpha=0.3)
    return fig


def fig_spanwise(res):
    inputs, w = res["inputs"], res["wing"]
    s = res["sizing"]["s_req"]
    g, rho, v = float(inputs["g"]), float(inputs["rho"]), float(inputs["v_cruise"])
    cl_cruise = float(inputs["target_mtow"]) * g / (0.5 * rho * v**2 * s)
    eta, ratio = spanwise_cl_ratio(w["span"], s, w["c_root"], w["taper"])
    fig, ax = plt.subplots(figsize=A4_LANDSCAPE)
    ax.plot(eta * 100, ratio * cl_cruise, label=f"Cruise (CL = {cl_cruise:.2f})")
    ax.plot(eta * 100, ratio * float(inputs["cl_max_est"]), label=f"Wing at CL_max = {float(inputs['cl_max_est']):.2f}")
    i = int(np.argmax(ratio))
    ax.axvline(eta[i] * 100, color="gray", ls=":", lw=1)
    ax.set_xlabel("Spanwise station (% semispan)")
    ax.set_ylabel("Section cl")
    ax.set_title(f"Spanwise section lift (Schrenk): peak cl/CL = {ratio[i]:.3f} at {eta[i] * 100:.0f}% semispan")
    ax.grid(alpha=0.3)
    ax.legend()
    return fig


def fig_propeller(design, res):
    ct, cp = design["prop"]["ct"], design["prop"]["cp"]
    j = np.linspace(0.01, 1.2, 300)
    ctv, cpv = calc_poly(ct, j), calc_poly(cp, j)
    ok = (ctv > 0) & (cpv > 0)
    fig, ax = plt.subplots(figsize=A4_LANDSCAPE)
    ax.plot(j[ok], np.clip(j[ok] * ctv[ok] / cpv[ok], 0, 1) * 100, color="royalblue", lw=2, label="Propeller efficiency")
    for p, op in zip(res["physics"], res["ops"]):
        if op["status"] == "ok":
            ax.plot(op["J"], min(op["Prop Efficiency"], 1.0) * 100, "x", ms=10, mew=2)
            ax.annotate(p["name"], (op["J"], min(op["Prop Efficiency"], 1.0) * 100), xytext=(4, 4),
                        textcoords="offset points", fontsize=8)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Advance ratio J")
    ax.set_ylabel("Efficiency (%)")
    label = design.get("labels", {})
    ax.set_title(f"Propeller operating points: {label.get('prop', '')} on {label.get('motor', '')}")
    ax.grid(alpha=0.3)
    return fig


def fig_mass(df_mass, x_cg, x_cg_after):
    df = df_mass.dropna(subset=["mass_g"]).copy()
    df = df.sort_values("mass_g", ascending=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=A4_LANDSCAPE, gridspec_kw={"width_ratios": [1, 1.4]})
    ax1.barh(df["item"].astype(str), df["mass_g"], color="slategray")
    ax1.set_xlabel("Mass (g)")
    ax1.set_title(f"Mass breakdown: total {df['mass_g'].sum():.0f} g", fontsize=11)
    ax1.tick_params(axis="y", labelsize=7)
    has_x = df["x_mm"].notna() if "x_mm" in df.columns else None
    if has_x is not None and has_x.any():
        d = df[has_x]
        ax2.scatter(d["x_mm"], np.zeros(len(d)), s=d["mass_g"] / d["mass_g"].max() * 900, alpha=0.4, color="slategray")
        for k, (_, r) in enumerate(d.sort_values("x_mm").iterrows()):
            lift = 12 + 45 * (k % 3)
            ax2.annotate(str(r["item"]), (r["x_mm"], 0), rotation=60, fontsize=7, xytext=(0, lift),
                         textcoords="offset points", arrowprops=dict(arrowstyle="-", color="lightgray", lw=0.6))
        ax2.axvline(x_cg, color="red", lw=2, label=f"CG before drop {x_cg:.0f} mm")
        ax2.axvline(x_cg_after, color="red", ls="--", lw=1.5, label=f"CG after drop {x_cg_after:.0f} mm")
        ax2.set_yticks([])
        ax2.set_xlabel("x from nose (mm)")
        ax2.legend(fontsize=8, loc="lower right")
    ax2.set_title("Item positions (marker size = mass)", fontsize=11)
    fig.tight_layout()
    return fig


def build_figures(cache, df_mass=None, sweep=None, title="MES UAV"):
    design, t2, t1 = cache["design"], cache["task2"], cache["task1"]
    t2 = dict(t2, x_cg_mm=design["x_cg_mm"], x_cg_after_mm=design["x_cg_after_drop_mm"])
    figures = [
        ("01_requirements", fig_requirements(cache["rows"])),
        ("02_constraint_diagram", fig_constraint(t2)),
        ("03_mission_profiles", fig_profiles(t2, t1)),
        ("04_power_per_segment", fig_power(t2, t1)),
        ("05_planform_balance", fig_planform(t2, design["cg_known"])),
        ("06_drag_buildup", fig_drag(t2)),
        ("07_spanwise_lift", fig_spanwise(t2)),
        ("08_propeller", fig_propeller(design, t2)),
    ]
    if df_mass is not None and not df_mass.empty:
        figures.append(("09_mass_cg", fig_mass(df_mass, design["x_cg_mm"], design["x_cg_after_drop_mm"])))
    if sweep:
        f = sweep_matplotlib(sweep["df"], sweep["label"], sweep["current"], sweep["limits"])
        f.set_size_inches(*A4_LANDSCAPE)
        figures.append((f"10_sweep_{sweep['key']}", f))
    for _, fig in figures:
        _footer(fig, title)
    return figures


def to_pdf(figures):
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        for _, fig in figures:
            pdf.savefig(fig)
    return buf.getvalue()


def to_png_zip(figures, dpi=200):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, fig in figures:
            img = io.BytesIO()
            fig.savefig(img, format="png", dpi=dpi, bbox_inches="tight")
            z.writestr(f"{name}.png", img.getvalue())
    return buf.getvalue()


def close(figures):
    for _, fig in figures:
        plt.close(fig)

