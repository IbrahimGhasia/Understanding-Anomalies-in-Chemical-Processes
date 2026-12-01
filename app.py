"""Sensor Reaction Map – one-page dashboard.  Run with:  streamlit run app.py

Task 1: How do sensor readings change when an anomaly occurs?

Layout (one page, no sidebar)
  left   heatmap: which sensor reacts how strongly at which operating point
  right  the clicked cell in detail: whole run with all anomalies shaded,
         or one anomaly (before -> during -> after) with 4 key facts

The selection (operating point, sensor, anomaly) is kept in the URL,
e.g. /?op=OP29&sensor=T711&anomaly=2, so a view can be refreshed or shared.
The shared logic lives in core/ (config, data, analysis, charts).
"""
import streamlit as st
import streamlit.components.v1 as components

from core.analysis import change_score_table, describe, event_facts, explain, minutes_since_start, runs_for_comparison
from core.charts import anomaly_chart, comparison_chart, heatmap_chart, whole_run_chart
from core.config import DEFAULT_SENSOR, MARGIN, OPERATING_POINTS, SENSOR_LIST, SENSORS
from core.data import load_anomalies, load_run

WHOLE_RUN = -1  # "anomaly" value for the whole-run view
# no toolbar and no zooming with the mouse wheel (scrolling over a chart scrolls the page)
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False}

st.set_page_config(
    page_title="Sensor Reaction Map", page_icon="⚗️",
    layout="wide", initial_sidebar_state="collapsed",
)
st.html("""
<style>
[data-testid="stMainBlockContainer"] { padding-top: 1.5rem !important; padding-bottom: 0 !important; }
[data-testid="stHeader"] { display: none; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none; }
/* hand cursor over the heatmap cells, so they look clickable */
.st-key-heatmap .nsewdrag { cursor: pointer !important; }
/* smaller metric values, so 4 facts fit next to each other in the right column */
[data-testid="stMetricValue"] { font-size: 1.6rem; }
/* theme button in the top right corner */
.st-key-theme_button { display: flex; justify-content: flex-end; }
</style>
""")


# =============================================================================
# Selection (kept in the URL)
# =============================================================================
ss = st.session_state
params = st.query_params

op = params.get("op")
if op not in OPERATING_POINTS:
    op = OPERATING_POINTS[0]
sensor = params.get("sensor")
if sensor not in SENSOR_LIST:
    sensor = DEFAULT_SENSOR[op]
anomalies = load_anomalies(op)
nr = params.get("anomaly", "")
anomaly = int(nr) - 1 if nr.isdigit() and 0 < int(nr) <= len(anomalies) else WHOLE_RUN


def disturbance_types(anomalies):
    """What was done in an experiment, e.g. 'Nitrogen injection, Air leaking in'."""
    types = [t for t in anomalies["type"].unique() if not t.startswith("Disturbance")]
    return ", ".join(types) or "Disturbance"


def set_url(op, sensor, anomaly=WHOLE_RUN):
    new = {"op": op, "sensor": sensor}
    if anomaly != WHOLE_RUN:
        new["anomaly"] = str(anomaly + 1)  # 1-based, like the labels on the page
    st.query_params.from_dict(new)


def on_cell_click():
    points = ss.heatmap.selection.points
    if points:  # clicking empty space clears the selection: keep the current view then
        set_url(points[0]["x"], points[0]["y"])


def on_view_change():
    view = ss.w_view
    set_url(op, sensor, WHOLE_RUN if view is None else view)


# =============================================================================
# Header
# =============================================================================
def toggle_theme():
    """Switch between light and dark mode.

    Streamlit has no public API for this, so the theme option is changed directly and the
    page is reloaded, which makes the browser pick up the new theme. The charts
    (theme="streamlit") follow automatically. Note: the option is shared by everyone
    using this Streamlit server, which is fine for a dashboard run locally.
    """
    dark = st._config.get_option("theme.base") == "dark"
    st._config.set_option("theme.base", "light" if dark else "dark")
    ss.reload_page = True


title_col, theme_col = st.columns([12, 1], vertical_alignment="center")
with title_col:
    st.title("Sensor Reaction Map")
    st.caption("How do sensor readings change when an anomaly occurs?")
with theme_col:
    is_dark = st._config.get_option("theme.base") == "dark"
    st.button(
        "", icon=":material/light_mode:" if is_dark else ":material/dark_mode:",
        help="Switch to light mode" if is_dark else "Switch to dark mode",
        on_click=toggle_theme, key="theme_button",
    )
if ss.pop("reload_page", False):
    components.html("<script>window.parent.location.reload()</script>", height=0)

left, right = st.columns([5, 7], gap="large")


# =============================================================================
# Left: heatmap
# =============================================================================
with left:
    st.subheader("Which sensors react?")
    st.caption("Change during the anomalies, in multiples of the normal fluctuation. Click a cell.")
    disturbances = {o: disturbance_types(load_anomalies(o)) for o in OPERATING_POINTS}
    st.plotly_chart(
        heatmap_chart(change_score_table(OPERATING_POINTS), disturbances, selected=(op, sensor)),
        on_select=on_cell_click, selection_mode="points", key="heatmap",
        config=CHART_CONFIG,
    )


# =============================================================================
# Right: detail of the selected cell
# =============================================================================
with right:
    df = load_run(op)
    st.subheader(f"{op} · {SENSORS[sensor]}")
    st.caption(f"{sensor} · {disturbance_types(anomalies)}")

    views = [WHOLE_RUN, *anomalies.index]
    ss.w_view = anomaly
    view = st.segmented_control(
        "View", views, key="w_view", on_change=on_view_change, label_visibility="collapsed",
        format_func=lambda i: "Whole run" if i == WHOLE_RUN else f"Anomaly {i + 1}",
    )
    view = WHOLE_RUN if view is None else view

    if view == WHOLE_RUN:
        if st.toggle("Compare with the normal run"):
            to_min = lambda t: minutes_since_start(df, t)
            chart = comparison_chart(
                runs_for_comparison(op), sensor,
                [(to_min(s), to_min(e)) for s, e in zip(anomalies["start"], anomalies["end"])],
            )
            caption = ("Grey = normal run, blue = anomalous run, red = anomaly. "
                       "Runs aligned by minutes since their start.")
        else:
            chart = whole_run_chart(df, sensor, anomalies)
            caption = "Red = annotated anomaly. Pick an anomaly above to zoom in."
        st.plotly_chart(chart, config=CHART_CONFIG)
        st.caption(caption)
    else:
        a = anomalies.loc[view]
        facts = event_facts(df, a["start"], a["end"], sensor)
        text = describe(facts)
        help_text = explain(facts, sensor, a["start"], a["end"])

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Biggest change", f"{facts['peak_change']:+.3g}",
                  f"{facts['peak_ratio']:.0f}× normal", delta_color="off", help=help_text["peak"])
        c2.metric("Time to peak", f"{facts['minutes_to_peak']:.1f} min", text["speed"],
                  delta_color="off", help=help_text["time"])
        c3.metric("Fluctuation", f"{facts['fluctuation']:.1f}×", text["fluctuation"],
                  delta_color="off", help=help_text["fluctuation"])
        if text["recovered"]:
            c4.metric("Back to normal", f"{facts['recovered_at']:%H:%M}",
                      f"{facts['recovery_min']:.0f} min after end", delta_color="off",
                      help=help_text["recovery"])
        else:
            c4.metric("Back to normal", "—", "not within 15 min", delta_color="off",
                      help=help_text["recovery"])

        window = df[df["Time"].between(a["start"] - MARGIN, a["end"] + MARGIN)]
        st.plotly_chart(anomaly_chart(window, sensor, a["start"], a["end"], facts),
                        config=CHART_CONFIG)
        st.caption(f"{a['type']} · {a['start']:%H:%M}–{a['end']:%H:%M}. "
                   "Green = normal range before the anomaly, red = anomaly, dot = biggest change.")
