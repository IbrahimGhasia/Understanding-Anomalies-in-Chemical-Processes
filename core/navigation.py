"""Moving between the pages, so the browser's back and forward buttons work.

The explore page keeps its selection in the URL, e.g.
    /explore?op=OP29&sensor=T711&anomaly=2
Every change adds a browser-history entry, so Back undoes one step.

The overview page opens the explore page with open_explore(). Streamlit 1.50
(the last version for Python 3.9) can't put query parameters into the URL while
switching pages, so the target is handed over in session state and written into
the URL as soon as the explore page opens. That leaves one entry without
parameters in the browser history (the moment of the switch): /explore without
parameters shows the view you arrived with, so Back from there still makes sense.
"""
import streamlit as st

from .config import DEFAULT_SENSOR, OPERATING_POINTS, SENSOR_LIST

EXPLORE_PAGE = "views/explore.py"
OVERVIEW_PAGE = "views/overview.py"
WHOLE_RUN = -1  # "anomaly" value for the whole-run view


def open_explore(op, sensor, anomaly=WHOLE_RUN):
    """Switch to the explore page showing this operating point / sensor / anomaly."""
    st.session_state.explore_goto = (op, sensor, anomaly)
    st.switch_page(EXPLORE_PAGE)


def _from_url():
    """(op, sensor, anomaly) from the URL, or None if it has no valid operating point."""
    params = st.query_params
    op = params.get("op")
    if op not in OPERATING_POINTS:
        return None
    sensor = params.get("sensor")
    if sensor not in SENSOR_LIST:
        sensor = DEFAULT_SENSOR[op]
    anomaly = params.get("anomaly", "")
    anomaly = int(anomaly) - 1 if anomaly.isdigit() and int(anomaly) > 0 else WHOLE_RUN
    return op, sensor, anomaly


def explore_selection():
    """(op, sensor, anomaly) the explore page should show.

    1. just opened from the overview -> that target, written into the URL
    2. URL has a selection            -> that one (refresh, shared link, Back/Forward)
    3. URL without parameters         -> the view we last arrived with
       (first visit in this session: first operating point, whole run, written into the URL)
    """
    ss = st.session_state
    goto = ss.pop("explore_goto", None)
    if goto is None:
        goto = _from_url()
        if goto is not None:
            return goto
        if "explore_entry" in ss:
            # Back to the history entry from the page switch: don't write the URL here,
            # that would add a new entry and the Back button could never get past it
            return ss.explore_entry
        goto = (OPERATING_POINTS[0], DEFAULT_SENSOR[OPERATING_POINTS[0]], WHOLE_RUN)

    ss.explore_entry = goto
    set_explore_url(*goto)
    return goto


def set_explore_url(op, sensor, anomaly):
    """Write the selection into the URL (adds one browser-history entry)."""
    params = {"op": op, "sensor": sensor}
    if anomaly != WHOLE_RUN:
        params["anomaly"] = str(anomaly + 1)  # 1-based, like the labels on the page
    st.query_params.from_dict(params)
