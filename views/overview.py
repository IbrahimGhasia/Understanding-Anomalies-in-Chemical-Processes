"""Page 1 – Overview: every anomaly at a glance.

Layout
  sidebar   filters (operating points, sensors)
  1. key numbers
  2. heatmap: which sensors react at which operating point
  3. one small chart per anomaly, with an "Open details" button
"""
import streamlit as st

from core.analysis import all_events, change_score_table, describe
from core.charts import anomaly_chart, heatmap_chart
from core.config import AFTER, BEFORE, OPERATING_POINTS, SENSOR_LIST, SENSORS, SHORT_NAMES
from core.data import load_run
from core.navigation import open_explore

st.title("Anomalies in Batch Distillation")
st.caption("Task 1 · How do sensor readings change when an anomaly occurs?")


# =============================================================================
# Sidebar: filters
# =============================================================================
# Streamlit forgets widget values when you leave a page, so the filters are kept
# in keep_* and copied back into the widgets (keys f_*) on every run. That way
# they are still set when you come back from the explore page.
ss = st.session_state
ss.setdefault("keep_ops", OPERATING_POINTS)
ss.setdefault("keep_sensors", SENSOR_LIST)
ss.f_ops, ss.f_sensors = ss.keep_ops, ss.keep_sensors

selected_ops = st.sidebar.multiselect(
    "Operating points", OPERATING_POINTS, key="f_ops",
    on_change=lambda: ss.update(keep_ops=ss.f_ops),
)
selected_sensors = st.sidebar.multiselect(
    "Sensors", SENSOR_LIST, key="f_sensors",
    on_change=lambda: ss.update(keep_sensors=ss.f_sensors),
    format_func=lambda s: f"{s} – {SHORT_NAMES[s]}",
)
if not selected_ops or not selected_sensors:
    st.warning("Select at least one operating point and one sensor.")
    st.stop()

# every anomaly, shown with the selected sensor that reacts most to it
events = all_events(tuple(selected_sensors))
shown = events[events["op"].isin(selected_ops)]

ops = [op for op in OPERATING_POINTS if op in shown["op"].values]


# =============================================================================
# 1. Key numbers
# =============================================================================
c1, c2, c3, c4 = st.columns(4)
c1.metric("Operating points", len(ops))
c2.metric("Anomalies", len(shown))
c3.metric("Sensors", len(selected_sensors))
c4.metric("Recovered within 15 min", f"{shown['recovered_at'].notna().sum()} / {len(shown)}")


# =============================================================================
# 2. Heatmap: which sensors react?
# =============================================================================
st.header("Which sensors react?")
st.caption(
    "Darker cell = the sensor changed more during the anomalies. White = no reaction. "
    "Click a cell to open that sensor's chart."
)

# hand cursor over the cells, so they look clickable (Plotly shows a "move" cursor by default)
st.html("<style>.st-key-heatmap .nsewdrag { cursor: pointer !important; }</style>")

disturbances = {op: ", ".join(events.loc[events["op"] == op, "type"].unique()) for op in ops}
clicked = st.plotly_chart(
    heatmap_chart(change_score_table(ops)[selected_sensors], disturbances),
    on_select="rerun", selection_mode="points", key="heatmap",
)
if clicked.selection.points:
    cell = clicked.selection.points[0]
    open_explore(cell["y"], cell["x"])  # whole run, all anomalies shaded


# =============================================================================
# 3. Every anomaly at a glance (small multiples)
# =============================================================================
st.header("Every anomaly at a glance")
st.caption(
    "Each chart shows the selected sensor that reacts most to that anomaly, 10 minutes before until "
    "15 minutes after. Red = anomaly, green = normal range before it."
)


def anomaly_card(e):
    """One bordered card: title, small chart, one-line summary, button to the detail page."""
    text = describe(e)
    df = load_run(e["op"])
    window = df[df["Time"].between(e["start"] - BEFORE, e["end"] + AFTER)]

    st.markdown(f"**Anomaly {e['nr'] + 1} · {e['type']}**")
    st.caption(f"{e['start']:%H:%M}–{e['end']:%H:%M} · {e['sensor']} – {SENSORS[e['sensor']]}")
    st.plotly_chart(
        anomaly_chart(window, e["sensor"], e["start"], e["end"], e, compact=True),
        config={"displayModeBar": False},
        key=f"mini_{e['op']}_{e['nr']}",
    )
    st.caption(
        f"{text['direction']} {e['peak_change']:+.3g} ({e['peak_ratio']:.0f}× normal) · "
        f"{text['speed']} · {text['recovery']}"
    )

    if st.button("Open details →", key=f"open_{e['op']}_{e['nr']}"):
        open_explore(e["op"], e["sensor"], int(e["nr"]))


for op in ops:
    st.subheader(op)
    columns = st.columns(3)
    for k, (_, e) in enumerate(shown[shown["op"] == op].iterrows()):
        with columns[k % 3].container(border=True):
            anomaly_card(e)
