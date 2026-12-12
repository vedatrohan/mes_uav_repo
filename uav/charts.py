"""Sweep charts, shared by the page (plotly) and the report (matplotlib)."""
import matplotlib.pyplot as plt
from plotly.subplots import make_subplots
import plotly.graph_objects as go

SWEEP_PANELS = [
    ("Wing size", [("Wing area S (m²)", "S (m²)"), ("Span b (m)", "b (m)")]),
    ("Power", [("Required power (W)", "Power (W)")]),
    ("Battery used", [("Task 2 battery (%)", "Task 2"), ("Task 1 battery (%)", "Task 1")]),
    ("Peak motor current", [("Peak motor current (A)", "Current (A)")]),
    ("Stall margin", [("Min stall margin (V/Vs)", "min V / V_stall")]),
    ("Static margin", [("SM before drop (% MAC)", "before drop"), ("SM after drop (% MAC)", "after drop")]),
]


def _limits(panel, lim):
    return {
        "Battery used": [(100.0 - lim["reserve"], "reserve limit")],
        "Peak motor current": [(lim["esc"], "ESC limit"), (lim["motor_max"], "motor max")],
        "Stall margin": [(1.2, "1.2 x V_stall")],
        "Static margin": [(lim["sm"][0], "SM min"), (lim["sm"][1], "SM max")],
    }.get(panel, [])


def sweep_plotly(df, label, current, lim):
    fig = make_subplots(rows=2, cols=3, subplot_titles=[p[0] for p in SWEEP_PANELS], horizontal_spacing=0.07,
                        vertical_spacing=0.16)
    bad = df[~df["Feasible"]]
    for i, (panel, series) in enumerate(SWEEP_PANELS):
        r, c = i // 3 + 1, i % 3 + 1
        for col, name in series:
            fig.add_trace(go.Scatter(x=df["value"], y=df[col], mode="lines+markers", name=name,
                                     legendgroup=panel, showlegend=len(series) > 1), row=r, col=c)
            if not bad.empty:
                fig.add_trace(go.Scatter(x=bad["value"], y=bad[col], mode="markers", name="infeasible",
                                         marker=dict(symbol="x", size=10, color="crimson"), showlegend=False),
                              row=r, col=c)
        for y, name in _limits(panel, lim):
            fig.add_hline(y=y, line_dash="dot", line_color="gray", row=r, col=c, annotation_text=name,
                          annotation_font_size=9)
        fig.add_vline(x=current, line_dash="dash", line_color="black", row=r, col=c)
        fig.update_xaxes(title_text=label, row=r, col=c, title_font_size=10)
    fig.update_layout(height=620, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.08))
    return fig


def sweep_matplotlib(df, label, current, lim):
    fig, axes = plt.subplots(2, 3, figsize=(11.7, 7.0))
    bad = df[~df["Feasible"]]
    for ax, (panel, series) in zip(axes.flat, SWEEP_PANELS):
        for col, name in series:
            ax.plot(df["value"], df[col], marker="o", ms=3, label=name if len(series) > 1 else None)
            if not bad.empty:
                ax.plot(bad["value"], bad[col], "x", color="crimson", ms=7)
        for y, name in _limits(panel, lim):
            ax.axhline(y, ls=":", color="gray", lw=1)
            ax.annotate(name, (1.0, y), xycoords=("axes fraction", "data"), ha="right", va="bottom", fontsize=7,
                        color="gray")
        ax.axvline(current, ls="--", color="black", lw=1)
        ax.set_title(panel, fontsize=10)
        ax.set_xlabel(label, fontsize=8)
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.3)
        if len(series) > 1:
            ax.legend(fontsize=7)
    fig.suptitle(f"Parameter sweep: {label}  (dashed: current design, x: infeasible)", fontsize=11)
    fig.tight_layout()
    return fig

