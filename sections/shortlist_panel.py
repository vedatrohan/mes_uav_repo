"""Propulsion shortlist panel."""
import streamlit as st

from uav import shortlist

_KEY = "shortlist_result"


def _apply(choice):
    row = st.session_state[_KEY][0].loc[choice]
    st.session_state["motor_type"] = "Database"
    st.session_state["prop_type"] = "Database"
    st.session_state["motor_choice"] = row["Motor"]
    st.session_state["prop_choice"] = row["Propeller"]
    st.session_state["batt_s"] = int(row["Cells"].rstrip("S"))


def render(df_motors, df_props):
    st.markdown("---")
    st.header("10. Propulsion Shortlist")
    st.caption(
        "Tries every motor in the database with each compatible propeller that has a measured curve, on the current "
        "battery cell count and on the motor's rated cell count. Each combination flies Task 1 and Task 2 with every "
        "other input unchanged (MTOW stays as entered, so a lighter motor or battery is not credited). Energy is "
        "compared in Wh because a pack's mAh holds more energy at a higher cell count."
    )
    if df_motors.empty or df_props.empty:
        st.info("The motor and propeller databases are needed for the shortlist.")
        return

    c1, c2 = st.columns([1, 1])
    sort_by = c1.selectbox("Rank by", list(shortlist.SORT_OPTIONS), key="shortlist_sort",
                           help="Feasible combinations always come first; this orders them.")
    only_ok = c2.checkbox("Show feasible combinations only", value=True, key="shortlist_only_ok",
                          help="Feasible: no FAIL check and the battery stays above the reserve in both tasks.")

    if st.button("Find motor and propeller combinations", help="Runs both tasks for every combination; "
                                                               "takes a few seconds."):
        cache = st.session_state.get("analysis_cache")
        bar = st.progress(0.0, text="Evaluating combinations")
        df, skipped = shortlist.run(cache["design"], df_motors, df_props,
                                    progress=lambda f: bar.progress(f, text=f"Evaluating combinations ({f:.0%})"))
        bar.empty()
        st.session_state[_KEY] = (df, skipped)

    if _KEY not in st.session_state:
        return
    df, skipped = st.session_state[_KEY]
    col, ascending = shortlist.SORT_OPTIONS[sort_by]
    view = df.sort_values(["Feasible", col], ascending=[False, ascending])
    if only_ok:
        view = view[view["Feasible"]]
    st.markdown(f"**{int(df['Feasible'].sum())} of {len(df)} combinations are feasible.**"
                + (f" {skipped} compatible propellers were skipped because the propeller database has no curve for them."
                   if skipped else ""))
    st.dataframe(
        view.head(25).style.format({"Motor mass (g)": "{:.0f}", "Static T/W": "{:.2f}", "Takeoff throttle (%)": "{:.0f}",
                                    "Peak motor current (A)": "{:.1f}", "Task 2 energy (Wh)": "{:.1f}", "Task 1 energy (Wh)": "{:.1f}",
                                    "Task 2 battery (%)": "{:.0f}",
                                    "Task 1 battery (%)": "{:.0f}", "Cruise power (W)": "{:.0f}"}, na_rep="-"),
        use_container_width=True,
    )
    if not view.empty:
        options = list(view.head(25).index)
        a1, a2 = st.columns([3, 1])
        choice = a1.selectbox("Combination to use", options, key="shortlist_choice",
                              format_func=lambda i: f"{view.loc[i, 'Motor']} + {view.loc[i, 'Propeller']} ({view.loc[i, 'Cells']})",
                              help="Sets Stage 3 to this motor, propeller and cell count.")
        a2.write("")
        a2.button("Use this combination", on_click=_apply, args=(choice,), use_container_width=True,
                  help="Sets the Stage 3 motor, propeller and battery cell count to this combination.")
