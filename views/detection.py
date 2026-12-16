"""Detection – lower section of the dashboard (see app.py).

Task 2: Which events does each forecasting model detect, and when?

Layout (same idea as the sensor section above)
  left   heatmap: how well the chosen model detects the events, per operating point and sensor
         below: how well both models forecast normal data (all sensors of the selected operating
         point, or one sensor at all operating points when a sensor is selected)
  right  two views, switched at the top:
         One operating point   key facts, sensor line with the alarms highlighted, both models below
         All operating points  key facts, correct and false alarms per operating point (bar chart)

One operating point can be zoomed to a single anomaly, and both models can be compared on the line.
The selection is kept in the URL, e.g. /?det_op=OP18&det_sensor=T709&model=LSTM&det_anomaly=2.
Results come from `python -m model_training.run_op all` (results/<OP>/).
"""
import streamlit as st

from core.charts import alarms_per_op_chart, detection_chart, detection_heatmap, forecast_quality_chart
from core.config import DEFAULT_SENSOR, SENSOR_LIST, SENSORS
from core.data import load_run
from core.detection import (ALL_OPS, ALL_SENSORS, MODELS, apply_sensor, available_ops, compare_delays,
                            detection_metrics, first_detection_table, forecast_table, load_detections, load_events,
                            model_table, relative_mae, score_table)
from core.layout import CHART_CONFIG


def render():
    """Draw the section (called by app.py)."""
    st.title("Detecting anomalies")
    st.caption("Which events does each forecasting model detect, and when?")

    OPS = available_ops()
    if not OPS:
        st.info("No model results yet. Run `python -m model_training.run_op all` first.")
        return


    # =============================================================================
    # Selection (kept in the URL)
    # =============================================================================
    ss = st.session_state


    def from_url(key, allowed, default):
        value = st.query_params.get(key)
        return value if value in allowed else default


    op = from_url("det_op", [ALL_OPS, *OPS], "OP18" if "OP18" in OPS else OPS[0])
    row = from_url("det_sensor", [ALL_SENSORS, *SENSOR_LIST], ALL_SENSORS)
    model = from_url("model", MODELS, MODELS[0])
    events = None if op == ALL_OPS else load_events(op)
    numbers = [] if events is None else [str(i + 1) for i in events.index]
    anomaly = from_url("det_anomaly", numbers, None)  # None = whole run


    def set_url(new_op, row, model, anomaly=anomaly):
        # update, so the selection of the sensor section is kept
        st.query_params.update({"det_op": new_op, "det_sensor": row, "model": model})
        if anomaly and new_op == op:
            st.query_params["det_anomaly"] = anomaly
        elif "det_anomaly" in st.query_params:
            del st.query_params["det_anomaly"]


    def on_anomaly_change():
        choice = ss.w_det_anomaly or anomaly  # clicking the active button keeps it
        set_url(op, row, model, None if choice == WHOLE else choice)


    def on_cell_click():
        points = ss.det_heatmap.selection.points
        if points:  # clicking empty space clears the selection: keep the current view then
            set_url(points[0]["x"], points[0]["y"], model)


    def on_model_change():
        set_url(op, row, ss.w_model or model)


    WHOLE = "Whole run"
    ONE, ALL = "One operating point", "All operating points"
    if op != ALL_OPS:
        ss.last_op = op  # where "One operating point" returns to


    def on_view_change():
        view = ss.w_det_view or (ALL if op == ALL_OPS else ONE)  # clicking the active view keeps it
        set_url(ALL_OPS if view == ALL else ss.get("last_op", "OP18" if "OP18" in OPS else OPS[0]), row, model)


    def on_bar_click():
        points = ss.alarm_bars.selection.points
        if points:
            set_url(points[0]["y"], row, model)


    left, right = st.columns([5, 7], gap="large")


    # =============================================================================
    # Left: overview heatmap
    # =============================================================================
    with left:
        st.subheader("How well are the events detected?")
        ss.w_model = model
        c_model, c_rule = st.columns(2, vertical_alignment="bottom")
        c_model.segmented_control("Model", MODELS, key="w_model", on_change=on_model_change)
        rule = c_rule.selectbox(
            "Alarm threshold", ["adjusted", "slide"],
            format_func={"adjusted": "Adjusted", "slide": "Slide rule (99.9 %)"}.get,
            help="Slide rule: 99.9th percentile of the sensor's forecast errors in the normal run of the same "
                 "operating point. Adjusted: the same, but limits that are unusually low are raised to the "
                 "sensor's median limit over all operating points.",
        )
        st.plotly_chart(
            detection_heatmap(score_table(OPS, model, rule), selected=(op, row),
                              dark=st.context.theme.type == "dark"),
            on_select=on_cell_click, selection_mode="points", key="det_heatmap", config=CHART_CONFIG,
        )
        st.caption("F1 score: 1 = every event segment found without false alarms, 0 = no correct alarm. "
                   "Click a cell to see the details.")

        st.subheader("How well is normal operation forecast?")
        if row == ALL_SENSORS:  # the sensors of the selected operating point(s)
            quality, highlight = relative_mae(OPS if op == ALL_OPS else [op], SENSOR_LIST), None
            shown = "All sensors, mean over all operating points" if op == ALL_OPS else f"All sensors at {op}"
            hint = "Click a sensor in the heatmap to compare the operating points."
        else:  # the selected sensor at every operating point
            quality, highlight = relative_mae(OPS, [row]), op
            shown = f"{row} at every operating point"
            hint = f"Click a cell in the row '{ALL_SENSORS}' to compare the sensors."
        st.caption(f"**{shown}.** Left of the dashed line = smaller error than assuming that nothing changes.")
        st.plotly_chart(forecast_quality_chart(quality, highlight), key="forecast_quality", config=CHART_CONFIG)
        st.caption(hint)


    # =============================================================================
    # Right: detail of the selected cell
    # =============================================================================
    ops = OPS if op == ALL_OPS else [op]
    sensor = None if row == ALL_SENSORS else row  # None = alarm if any sensor exceeds its threshold

    with right:
        ss.w_det_view = ALL if op == ALL_OPS else ONE
        st.segmented_control("View", [ONE, ALL], key="w_det_view", on_change=on_view_change,
                             label_visibility="collapsed")
        st.subheader(f"{'All operating points' if op == ALL_OPS else op} · {SENSORS.get(sensor, ALL_SENSORS)}")

        if op != ALL_OPS:
            ss.w_det_anomaly = anomaly or WHOLE
            st.segmented_control("Zoom", [WHOLE, *numbers], key="w_det_anomaly", on_change=on_anomaly_change,
                                 format_func=lambda a: a if a == WHOLE else f"Anomaly {a}",
                                 label_visibility="collapsed")

        if anomaly:  # how fast did each model detect this one?
            c1, c2, c3, c4 = st.columns(4)
            found = first_detection_table(op, sensor, rule).set_index("Anomaly").loc[int(anomaly)]
            delay = {name: found[f"{name} (s)"] for name in MODELS}
            for c, name in zip((c1, c2), MODELS):
                c.metric(f"{name} detects after", "—" if delay[name] != delay[name] else f"{delay[name]:.0f} s",
                         help="Time from the start of the anomaly to the model's first alarm. The models check "
                              "every 30 s, so differences come in steps of 30 s.")
            c3.metric("Earlier", compare_delays(delay).split(",")[0])  # without "by ... s"
            event = events.loc[int(anomaly) - 1]
            seconds = (event["end"] - event["start"]).total_seconds()
            c4.metric("Anomaly lasts", f"{seconds / 60:.0f} min" if seconds >= 60 else f"{seconds:.0f} s")
            if sensor is None and found["Earlier"] != "Not detected":
                st.caption("First alarm raised by: "
                           + " · ".join(f"**{name}** {found[f'{name} raised by']}" for name in MODELS))
        else:
            m = detection_metrics(ops, sensor, model, rule)
            c1, c2, c3, c4, c5 = st.columns([103, 151, 120, 108, 75], gap="small")  # as wide as their text
            c1.metric("Events found", f"{m['events_detected']} of {m['events']}",
                      help="Annotated events with at least one alarm inside them.")
            c2.metric("Anomaly time flagged", f"{m['recall']:.0%}",
                      help=f"Share of the 30 s segments inside annotated events that raise an alarm (recall): "
                           f"{m['TP']} of {m['TP'] + m['FN']}. Low = only short parts of the events are noticed.")
            c3.metric("False alarms", f"{m['FP']} of {m['TP'] + m['FP']}",
                      help="Alarmed 30 s segments that end outside every annotated event, out of all alarmed "
                           "segments.")
            c4.metric("First detection", "—" if m["mean_delay_s"] is None else f"{m['mean_delay_s']:.0f} s",
                      help="Mean time from the start of an event to its first alarm (found events only).")
            c5.metric("F1 score", f"{m['F1']:.2f}",
                      help="Combines precision (how many alarms are correct) and recall (how many event "
                           "segments are found).")

        if op == ALL_OPS:
            st.plotly_chart(alarms_per_op_chart({o: detection_metrics([o], sensor, model, rule) for o in ops}),
                            on_select=on_bar_click, selection_mode="points", key="alarm_bars", config=CHART_CONFIG)
            st.caption(f"Alarms raised by {model}. Click a bar to see when they occur.")
        else:
            trace = sensor or DEFAULT_SENSOR[op]
            detections = {name: apply_sensor(load_detections(op, name, rule), sensor) for name in MODELS}
            both = st.toggle("Show first detection of both models", key="w_det_both")
            st.plotly_chart(detection_chart(load_run(op), trace, events, detections, None if both else model,
                                            int(anomaly) - 1 if anomaly else None),
                            config=CHART_CONFIG)
            if both:
                text = f"The line shows {trace}; circles mark the first alarm of each model in an anomaly" + (
                    "." if anomaly else " (R = Ridge, L = LSTM, R+L = same time).")
            else:
                text = (f"The line shows {trace}; coloured parts are alarms raised by {model}"
                        + ("." if sensor else " through any of the 11 sensors."))
            st.caption(text + " Below: the alarms of both models. Drag over the chart to zoom in, "
                              "double-click to reset.")
            with st.expander("First detection per anomaly"):
                st.dataframe(first_detection_table(op, sensor, rule), hide_index=True, column_config={
                    f"{name} (s)": st.column_config.NumberColumn(
                        format="%.0f", help="Seconds from the start of the anomaly to the first alarm.")
                    for name in MODELS})

        with st.expander("Compare both models"):
            table = model_table(ops, sensor, rule)
            st.dataframe(table, hide_index=True, column_config={
                **{c: st.column_config.NumberColumn(format="%.2f") for c in ("F1", "Precision", "Recall")},
                "First detection (s)": st.column_config.NumberColumn(format="%.0f"),
                table.columns[-1]: st.column_config.NumberColumn(
                    format="%.3f", help="Forecast error on normal data. 'vs. persistence': below 1 = better than "
                                        "assuming that the sensor keeps its last value."),
            })
        with st.expander("Forecast errors and thresholds per sensor"):
            table = forecast_table(ops, SENSOR_LIST if sensor is None else [sensor], rule)
            st.dataframe(table, hide_index=True, column_config={
                c: st.column_config.NumberColumn(format="%.3f")
                for c in table.columns if c not in ("Operating point", "Sensor")
            })
            st.caption("In the sensor's original units, measured on the normal test windows.")
