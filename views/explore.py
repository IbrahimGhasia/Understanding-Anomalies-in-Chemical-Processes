"""Page 2 – Explore an anomaly: one operating point, one sensor, one anomaly.

Layout
  sidebar   operating point, sensor, view (whole run or one anomaly)
  header    what was done in this experiment
  whole run → line chart with all anomalies shaded
  anomaly   → 4 key facts + before/during/after chart
  both      → comparison with the normal run of the same operating point
"""
import streamlit as st

from core.analysis import describe, event_facts, minutes_since_start, runs_for_comparison
from core.charts import anomaly_chart, comparison_chart, whole_run_chart
from core.config import DEFAULT_SENSOR, MARGIN, OPERATING_POINTS, SENSOR_LIST, SENSORS
from core.data import describe_disturbances, load_anomalies, load_run

st.title("Explore an anomaly")


# =============================================================================
# Selection state
# =============================================================================
# The current selection lives in sel_* so the overview page can open a specific
# anomaly. The sidebar widgets (keys w_*) are filled from it on every run, and
# their callbacks write changes back.
ss = st.session_state
if "sel_op" not in ss:
    ss.sel_op = OPERATING_POINTS[0]
    ss.sel_sensor = DEFAULT_SENSOR[ss.sel_op]
    ss.sel_anomaly = -1  # -1 = whole run


def on_op_change():
    ss.sel_op = ss.w_op
    ss.sel_sensor = DEFAULT_SENSOR[ss.sel_op]  # new operating point -> reset sensor and view
    ss.sel_anomaly = -1


def on_sensor_change():
    ss.sel_sensor = ss.w_sensor


def on_view_change():
    ss.sel_anomaly = ss.w_anomaly


# =============================================================================
# Sidebar
# =============================================================================
ss.w_op, ss.w_sensor = ss.sel_op, ss.sel_sensor
op = st.sidebar.selectbox("Operating point", OPERATING_POINTS, key="w_op", on_change=on_op_change)
sensor = st.sidebar.selectbox(
    "Sensor", SENSOR_LIST, key="w_sensor", on_change=on_sensor_change,
    format_func=lambda s: f"{s} – {SENSORS[s]}",
)

df = load_run(op)
anomalies = load_anomalies(op)

views = [-1, *anomalies.index]
ss.w_anomaly = ss.sel_anomaly if ss.sel_anomaly in views else -1
choice = st.sidebar.radio(
    "Show", views, key="w_anomaly", on_change=on_view_change,
    format_func=lambda i: "Whole run" if i == -1 else
    f"Anomaly {i + 1}  ({anomalies.at[i, 'start']:%H:%M}–{anomalies.at[i, 'end']:%H:%M})",
)


# =============================================================================
# Header
# =============================================================================
st.subheader(f"{op} · {sensor} – {SENSORS[sensor]}")
st.markdown("**What was done:** " + describe_disturbances(anomalies))


# =============================================================================
# Comparison with normal operation (shown at the end of both views)
# =============================================================================
def show_comparison(intervals, zoom=None):
    """Line chart: normal run (grey) and anomalous run (blue) overlaid, anomalies in red.

    intervals: anomalies as (start, end) times of day. zoom: optional (start, end) to zoom in.
    """
    st.subheader("Compared with normal operation")
    to_min = lambda t: minutes_since_start(df, t)
    chart = comparison_chart(
        runs_for_comparison(op), sensor,
        intervals=[(to_min(s), to_min(e)) for s, e in intervals],
        x_range=None if zoom is None else (to_min(zoom[0]), to_min(zoom[1])),
    )
    st.plotly_chart(chart)
    st.caption(
        "Grey = normal run of the same operating point, blue = anomalous run, red = anomaly. "
        "Both runs are aligned by minutes since their start. The normal run was recorded "
        "separately, so it can sit at a slightly different level even without any anomaly."
    )


# =============================================================================
# View A: whole run
# =============================================================================
if choice == -1:
    st.plotly_chart(whole_run_chart(df, sensor, anomalies))
    st.info("Pick an anomaly in the sidebar to see how this sensor changes before, during and after it.")
    show_comparison(list(zip(anomalies["start"], anomalies["end"])))
    st.stop()


# =============================================================================
# View B: one anomaly (before -> during -> after)
# =============================================================================
a = anomalies.loc[choice]
facts = event_facts(df, a["start"], a["end"], sensor)
text = describe(facts)

# 4 key facts
c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Biggest change", f"{facts['peak_change']:+.3g}",
    f"{facts['peak_ratio']:.0f}× normal fluctuation", delta_color="off",
)
c2.metric("Time to biggest change", f"{facts['minutes_to_peak']:.1f} min", text["speed"], delta_color="off")
c3.metric("Fluctuation during", f"{facts['fluctuation']:.1f}×", text["fluctuation"], delta_color="off")
if text["recovered"]:
    c4.metric(
        "Back to normal range", f"{facts['recovered_at']:%H:%M}",
        f"{facts['recovery_min']:.0f} min after end", delta_color="off",
    )
else:
    c4.metric("Back to normal range", "Not within 15 min")

# chart
window = df[df["Time"].between(a["start"] - MARGIN, a["end"] + MARGIN)]
st.plotly_chart(anomaly_chart(window, sensor, a["start"], a["end"], facts, label=f"Anomaly {choice + 1}"))
st.caption(
    "Green band = normal range (mean ± 2 std of the 10 minutes before the anomaly). "
    "Red area = annotated anomaly. Red dot = biggest change."
)

show_comparison([(a["start"], a["end"])], zoom=(a["start"] - MARGIN, a["end"] + MARGIN))
