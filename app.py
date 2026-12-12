"""Bilkent UAV Sizing Suite - Streamlit entry point.

Each page section lives in its own module under ``sections/`` and the shared
helpers/calculations live under ``uav/``. Sections run top to bottom in the same
order as the page. Every section's ``render`` function names its inputs as
parameters and returns the values that later sections need; ``run_stage`` feeds
those values in from a shared ``ctx`` dictionary.
"""
import inspect
import sys

import streamlit as st

# Streamlit re-reads this file on every run but keeps imported modules in memory, so after a
# deployment the page could mix the new app.py with old section files. Dropping the project's
# own modules here makes every run import the current code.
for _module in [m for m in sys.modules if m in ("sections", "uav") or m.startswith(("sections.", "uav."))]:
    del sys.modules[_module]

from sections import (  # noqa: E402
    assumptions_banner,
    config_panel,
    header,
    report_panel,
    requirements,
    shortlist_panel,
    sweep_panel,
    sidebar_mass,
    stage1_mission,
    stage2_constraints,
    stage3_electronics,
    stage4_energy,
    stage4_propulsion,
    stage5_wing,
    stage6_airfoil,
    stage7_empennage,
    stage8_stability,
    stage9_drag,
)
from uav.state import init_mission_segments, init_session_state  # noqa: E402


def run_stage(render_fn, ctx):
    """Call ``render_fn`` with the ctx values its parameters name, then store what it returns."""
    params = inspect.signature(render_fn).parameters
    outputs = render_fn(**{name: ctx[name] for name in params})
    if outputs:
        ctx.update(outputs)


st.set_page_config(page_title="Bilkent UAV Sizing Suite", layout="wide")

ctx = {}

# Sidebar: databases + live mass buildup, then session-state defaults
run_stage(sidebar_mass.render, ctx)
init_session_state(ctx["live_mtow_kg"], ctx["live_payload_kg"])
init_mission_segments()
run_stage(config_panel.render, ctx)
run_stage(header.render, ctx)

# Filled at the end with every assumption the sections report
banner_slot = st.container()

# 1. Mission profile & parameters
run_stage(stage1_mission.render_velocities, ctx)
run_stage(stage1_mission.render_aircraft_params, ctx)
run_stage(stage1_mission.render_segments, ctx)

# 2. Constraint analysis
run_stage(stage2_constraints.render, ctx)

# 3. Electronic components
run_stage(stage3_electronics.render, ctx)

# 4. Propulsion & mission energy
run_stage(stage4_propulsion.render, ctx)
run_stage(stage4_energy.render, ctx)

# 5-7. Wing, airfoil, empennage
run_stage(stage5_wing.render, ctx)
run_stage(stage6_airfoil.render, ctx)
run_stage(stage7_empennage.render, ctx)

# 8. Stability
run_stage(stage8_stability.render, ctx)

# Drag buildup verification
run_stage(stage9_drag.render, ctx)

# 9. Competition requirements (both tasks, through the analysis engine)
requirements.render(ctx)

# 10. Propulsion shortlist
run_stage(shortlist_panel.render, ctx)

# 11. Parameter sweep
sweep_panel.render(ctx)

# 12. Report figures
report_panel.render(ctx)

assumptions_banner.render(banner_slot, ctx["assumptions"], ctx["stage3_assumptions"], ctx["data_notes"])

# The page finished without an automatic rerun: clear the configuration message once it has been shown.
if st.session_state.get("config_message") == st.session_state.get("config_message_shown"):
    st.session_state.pop("config_message", None)
