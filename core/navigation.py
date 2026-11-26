"""Moving between the pages, so the browser's back and forward buttons work.

The explore page keeps its selection in the URL, e.g.
    /explore?op=OP29&sensor=T711&anomaly=2
Every change adds a browser-history entry, so Back undoes one step.

The overview page opens the explore page with open_explore(). Streamlit can't
put query parameters into the URL while switching pages, so the target is handed
over in session state as the "entry" view: what /explore shows without parameters.
"""
import streamlit as st

from .config import DEFAULT_SENSOR, OPERATING_POINTS, SENSOR_LIST

EXPLORE_PAGE = "views/explore.py"
OVERVIEW_PAGE = "views/overview.py"
WHOLE_RUN = -1  # "anomaly" value for the whole-run view


def open_explore(op, sensor, anomaly=WHOLE_RUN):
    """Switch to the explore page showing this operating point / sensor / anomaly."""
    st.session_state.explore_entry = (op, sensor, anomaly)
    st.switch_page(EXPLORE_PAGE)


def explore_selection():
    """(op, sensor, anomaly) to show: from the URL if it has one, else the entry view."""
    params = st.query_params
    op = params.get("op")
    if op in OPERATING_POINTS:
        sensor = params.get("sensor")
        if sensor not in SENSOR_LIST:
            sensor = DEFAULT_SENSOR[op]
        anomaly = params.get("anomaly", "")
        anomaly = int(anomaly) - 1 if anomaly.isdigit() and int(anomaly) > 0 else WHOLE_RUN
        return op, sensor, anomaly

    default_op = OPERATING_POINTS[0]
    return st.session_state.get("explore_entry", (default_op, DEFAULT_SENSOR[default_op], WHOLE_RUN))


def set_explore_url(op, sensor, anomaly):
    """Write the selection into the URL (adds one browser-history entry)."""
    params = {"op": op, "sensor": sensor}
    if anomaly != WHOLE_RUN:
        params["anomaly"] = str(anomaly + 1)  # 1-based, like the labels on the page
    st.query_params.from_dict(params)
