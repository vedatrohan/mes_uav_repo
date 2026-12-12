"""Parameter sweep panel."""
import streamlit as st

from uav import sweep
from uav.charts import sweep_plotly

_KEY = "sweep_result"


def limits_from_state(ctx):
    ss = st.session_state
    return {"reserve": float(ss["reserve_soc"]), "esc": float(ss["esc_max_current"]),
            "motor_max": float(ctx["active_max_amp"]), "sm": tuple(ss["sm_range"])}


def render(ctx):
    st.markdown("---")
    st.header("11. Parameter Sweep")
    st.caption(
        "Changes one input over a range, runs Task 1, Task 2 and the requirements check at every value, and plots the "
        "results against it. Everything else stays as entered. Red crosses mark values where a check fails or a "
        "requirement is not met; the dashed line is the current value."
    )
    ss = st.session_state
    cache = ss.get("analysis_cache")
    keys = list(sweep.PARAMETERS)
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    key = c1.selectbox("Parameter", keys, format_func=lambda k: sweep.PARAMETERS[k][0], key="sweep_param",
                       help="The input to vary. Only this input changes; the mission and every other input stay as set.")
    current = float(cache["design"]["inputs"][key])
    lo_default, hi_default = sweep.default_range(key, current)
    if ss.get("sweep_param_last") != key:
        ss["sweep_lo"], ss["sweep_hi"], ss["sweep_param_last"] = float(lo_default), float(hi_default), key
    lo = c2.number_input("From", key="sweep_lo", help="First value of the sweep.")
    hi = c3.number_input("To", key="sweep_hi", help="Last value of the sweep.")
    n = c4.number_input("Points", min_value=3, max_value=25, value=9, step=1, key="sweep_n",
                        help="Number of values between From and To.")

    if st.button("Run sweep", help="Evaluates the design at every value; takes a few seconds."):
        if hi <= lo:
            st.error("'To' must be larger than 'From'.")
        else:
            bar = st.progress(0.0, text="Running sweep")
            vals = sweep.values(key, lo, hi, int(n))
            sheet = ctx["live_mtow_kg"] if ctx.get("use_live_sheet") else None
            df = sweep.run(cache["design"], key, vals, sheet,
                           progress=lambda f: bar.progress(f, text=f"Running sweep ({f:.0%})"))
            bar.empty()
            ss[_KEY] = {"key": key, "label": sweep.PARAMETERS[key][0], "current": current, "df": df,
                        "limits": limits_from_state(ctx)}

    result = ss.get(_KEY)
    if not result:
        return
    st.plotly_chart(sweep_plotly(result["df"], result["label"], result["current"], result["limits"]),
                    use_container_width=True)
    with st.expander("Sweep table", expanded=False):
        st.dataframe(result["df"].round(3), hide_index=True, use_container_width=True)
        st.download_button("Download sweep table (.csv)", result["df"].to_csv(index=False).encode("utf-8"),
                           file_name=f"sweep_{result['key']}.csv", mime="text/csv",
                           help="The table above as a CSV file.")
