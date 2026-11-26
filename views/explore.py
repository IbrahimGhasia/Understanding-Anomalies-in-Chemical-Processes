"""Page 2 – Explore an anomaly: one operating point, one sensor, one anomaly.

Layout
  sidebar   operating point, sensor, view (whole run or one anomaly), kept in the URL
  top       back link to the overview
  header    what was done in this experiment
  whole run → line chart with all anomalies shaded
  anomaly   → 4 key facts + before/during/after chart
  both      → comparison with the normal run of the same operating point
"""
import streamlit as st

from core.analysis import describe, event_facts, minutes_since_start, runs_for_comparison
from core.charts import anomaly_chart, comparison_chart, whole_run_chart
from core.config import (
    AFTER, BEFORE, DEFAULT_SENSOR, FLUCTUATION_RATIO, MARGIN, OPERATING_POINTS, SENSOR_LIST,
    SENSORS, SUDDEN_MINUTES,
)
from core.data import describe_disturbances, load_anomalies, load_run
from core.navigation import OVERVIEW_PAGE, WHOLE_RUN, explore_selection, set_explore_url

st.title("Explore an anomaly")


# =============================================================================
# Selection state
# =============================================================================
# The selection lives in the URL (see core/navigation.py), so the browser's back
# button undoes one change at a time. The sidebar widgets (keys w_*) are filled
# from it on every run, and their callbacks write changes back to the URL.
ss = st.session_state
op, sensor, anomaly = explore_selection()


def on_op_change():
    # new operating point -> reset sensor and view
    set_explore_url(ss.w_op, DEFAULT_SENSOR[ss.w_op], WHOLE_RUN)


def on_selection_change():
    set_explore_url(ss.w_op, ss.w_sensor, ss.w_anomaly)


# =============================================================================
# Sidebar
# =============================================================================
ss.w_op, ss.w_sensor = op, sensor
st.sidebar.selectbox("Operating point", OPERATING_POINTS, key="w_op", on_change=on_op_change)
st.sidebar.selectbox(
    "Sensor", SENSOR_LIST, key="w_sensor", on_change=on_selection_change,
    format_func=lambda s: f"{s} – {SENSORS[s]}",
)

df = load_run(op)
anomalies = load_anomalies(op)

views = [WHOLE_RUN, *anomalies.index]
ss.w_anomaly = anomaly if anomaly in views else WHOLE_RUN
choice = st.sidebar.radio(
    "Show", views, key="w_anomaly", on_change=on_selection_change,
    format_func=lambda i: "Whole run" if i == WHOLE_RUN else
    f"Anomaly {i + 1}  ({anomalies.at[i, 'start']:%H:%M}–{anomalies.at[i, 'end']:%H:%M})",
)


# =============================================================================
# Back link
# =============================================================================
st.page_link(OVERVIEW_PAGE, label="Back to overview", icon=":material/arrow_back:")


# =============================================================================
# Header
# =============================================================================
st.subheader(f"{op} · {sensor} – {SENSORS[sensor]}")
st.markdown("**What was done:** " + describe_disturbances(anomalies))


# =============================================================================
# Comparison with normal operation (shown at the end of both views)
# =============================================================================
def show_comparison(highlight=None):
    """Line chart over the whole run: normal run (grey) and anomalous run (blue) overlaid,
    anomalies in red. highlight: optional anomaly number to emphasise.
    """
    st.subheader("Compared with normal operation")
    to_min = lambda t: minutes_since_start(df, t)
    chart = comparison_chart(
        runs_for_comparison(op), sensor,
        intervals=[(to_min(s), to_min(e)) for s, e in zip(anomalies["start"], anomalies["end"])],
        highlight=highlight,
    )
    st.plotly_chart(chart)
    st.caption(
        "Grey = normal run of the same operating point, blue = anomalous run, red = anomaly"
        + (" (selected one darker)" if highlight is not None else "") + ". "
        "Both runs are aligned by minutes since their start. The normal run was recorded "
        "separately, so it can sit at a slightly different level even without any anomaly."
    )


# =============================================================================
# View A: whole run
# =============================================================================
if choice == WHOLE_RUN:
    st.plotly_chart(whole_run_chart(df, sensor, anomalies))
    st.info("Pick an anomaly in the sidebar to see how this sensor changes before, during and after it.")
    show_comparison()
    st.stop()


# =============================================================================
# How the 4 key facts are calculated (shown when hovering the ⓘ next to them)
# =============================================================================
def explain(facts, start, end):
    """Hover text per key fact: the method in general, then the numbers for this anomaly."""
    ref = f"{start - BEFORE:%H:%M}–{start:%H:%M}"  # reference window before the anomaly
    f = facts
    n = lambda x: f"{x:.4g}"
    return {
        "peak": (
            f"**Normal level** = average of {sensor} in the {BEFORE.seconds // 60} minutes before "
            f"the anomaly ({ref}): **{n(f['mean'])}**.\n\n"
            f"**Biggest change** = the reading during the anomaly that is farthest from that level: "
            f"{n(f['peak_value'])} at {f['peak_time']:%H:%M:%S}, so "
            f"{n(f['peak_value'])} − {n(f['mean'])} = **{f['peak_change']:+.3g}**.\n\n"
            f"**× normal fluctuation** = that change divided by the standard deviation of the "
            f"same {BEFORE.seconds // 60} minutes ({n(f['std'])}): "
            f"{abs(f['peak_change']):.3g} ÷ {n(f['std'])} ≈ **{f['peak_ratio']:.0f}×**."
        ),
        "time": (
            f"Time from the **start of the anomaly** ({start:%H:%M:%S}) to the **biggest change** "
            f"({f['peak_time']:%H:%M:%S}) = **{f['minutes_to_peak']:.1f} min**.\n\n"
            f"Under {SUDDEN_MINUTES} min counts as **sudden**, otherwise **gradual**."
        ),
        "fluctuation": (
            f"How much {sensor} wiggles **during** the anomaly compared with **before** it: "
            f"standard deviation during ({start:%H:%M}–{end:%H:%M}) ÷ standard deviation in "
            f"the {BEFORE.seconds // 60} minutes before ({ref}) = **{f['fluctuation']:.1f}×**.\n\n"
            f"Above {FLUCTUATION_RATIO}× counts as **stronger than before**."
        ),
        "recovery": (
            f"**Normal range** = normal level ± 2 standard deviations of the "
            f"{BEFORE.seconds // 60} minutes before: {n(f['low'])} to {n(f['high'])} "
            f"(the green band in the chart).\n\n"
            f"After the anomaly ends ({end:%H:%M}), the readings are smoothed with a 1-minute "
            f"moving average. The first moment that average is inside the normal range counts as "
            f"**back to normal**. Only the {AFTER.seconds // 60} minutes after the end are checked.\n\n"
            + (
                f"Here: **{f['recovered_at']:%H:%M:%S}**, {f['recovery_min']:.0f} min after the end."
                if describe(f)["recovered"] else
                "Here: the average did not return to the normal range within that time."
            )
        ),
    }


# =============================================================================
# View B: one anomaly (before -> during -> after)
# =============================================================================
a = anomalies.loc[choice]
facts = event_facts(df, a["start"], a["end"], sensor)
text = describe(facts)

# 4 key facts (hover the ⓘ next to a label to see how it was calculated)
help_text = explain(facts, a["start"], a["end"])
c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Biggest change", f"{facts['peak_change']:+.3g}",
    f"{facts['peak_ratio']:.0f}× normal fluctuation", delta_color="off", help=help_text["peak"],
)
c2.metric(
    "Time to biggest change", f"{facts['minutes_to_peak']:.1f} min", text["speed"],
    delta_color="off", help=help_text["time"],
)
c3.metric(
    "Fluctuation during", f"{facts['fluctuation']:.1f}×", text["fluctuation"],
    delta_color="off", help=help_text["fluctuation"],
)
if text["recovered"]:
    c4.metric(
        "Back to normal range", f"{facts['recovered_at']:%H:%M}",
        f"{facts['recovery_min']:.0f} min after end", delta_color="off", help=help_text["recovery"],
    )
else:
    c4.metric("Back to normal range", "Not within 15 min", help=help_text["recovery"])

# chart
window = df[df["Time"].between(a["start"] - MARGIN, a["end"] + MARGIN)]
st.plotly_chart(anomaly_chart(window, sensor, a["start"], a["end"], facts, label=f"Anomaly {choice + 1}"))
st.caption(
    "Green band = normal range (mean ± 2 std of the 10 minutes before the anomaly). "
    "Red area = annotated anomaly. Red dot = biggest change."
)

show_comparison(highlight=choice)
