"""Plotly figures used on the pages."""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .config import (
    ANOMALY_COLOR, CORRECT_COLOR, EVENT_FILL, FALSE_COLOR, HEATMAP_MAX, LINE_COLOR,
    MODEL_COLORS, NORMAL_COLOR, NORMAL_RUN_COLOR, SENSORS,
)


# =============================================================================
# Heatmap: which sensors react at which operating point
# =============================================================================
def heatmap_chart(scores, disturbances, selected=None):
    """scores: rows = operating points, columns = sensors (see analysis.change_score_table).
    disturbances: {operating point: what was done}, shown on hover.
    selected: (operating point, sensor) of the cell to outline.

    Drawn transposed (sensors as rows, operating points as columns), so it fits a narrow column.
    """
    ops, sensors = list(scores.index), list(scores.columns)

    fig = go.Figure(go.Heatmap(
        x=ops,
        y=sensors,
        z=scores.T.values,
        zmin=0,
        zmax=HEATMAP_MAX,
        colorscale="Reds",
        texttemplate="%{z:.0f}",
        textfont=dict(size=12),
        xgap=2, ygap=2,
        showscale=False,
        hoverinfo="skip",  # hover text comes from the invisible markers below
    ))

    # Heatmap cells can't be selected in Plotly, so an invisible square marker sits on
    # every cell: clicking it selects that point, which st.plotly_chart(on_select=...) reports.
    cells = [(op, s) for s in sensors for op in ops]
    fig.add_trace(go.Scatter(
        x=[op for op, _ in cells],
        y=[s for _, s in cells],
        mode="markers",
        marker=dict(symbol="square", size=32, color="rgba(0,0,0,0)"),
        selected=dict(marker=dict(opacity=0)),
        unselected=dict(marker=dict(opacity=0)),
        customdata=[[disturbances[op], SENSORS[s], scores.at[op, s]] for op, s in cells],
        hovertemplate=(
            "<b>%{x}</b> · %{customdata[0]}<br><b>%{y}</b> – %{customdata[1]}<br>"
            "changed %{customdata[2]}× its normal fluctuation<extra></extra>"
        ),
        showlegend=False,
    ))

    # outline the selected cell (category axes accept numeric positions: index ± 0.5)
    if selected is not None and selected[0] in ops and selected[1] in sensors:
        i, j = ops.index(selected[0]), sensors.index(selected[1])
        fig.add_shape(type="rect", x0=i - 0.5, x1=i + 0.5, y0=j - 0.5, y1=j + 0.5,
                      line=dict(color=LINE_COLOR, width=3))

    # fixed ranges at the cell edges, otherwise the markers add padding around the heatmap
    fig.update_xaxes(side="top", tickfont=dict(size=12), range=[-0.5, len(ops) - 0.5],
                     fixedrange=True)
    fig.update_yaxes(
        tickfont=dict(size=12),
        range=[len(sensors) - 0.5, -0.5], fixedrange=True,  # reversed: first sensor on top
    )
    fig.update_layout(height=50 + 36 * len(sensors), margin=dict(l=5, r=5, t=30, b=5))
    return fig


# =============================================================================
# Whole run: one sensor over time, all anomalies shaded
# =============================================================================
def whole_run_chart(df, sensor, anomalies):
    fig = go.Figure(go.Scatter(
        x=df["Time"], y=df[sensor], mode="lines", name=sensor,
        line=dict(color=LINE_COLOR, width=1.2),
    ))
    for i, a in anomalies.iterrows():
        fig.add_vrect(
            x0=a["start"], x1=a["end"],
            fillcolor=ANOMALY_COLOR, opacity=0.2, line_width=0,
            annotation_text=f"{i + 1}", annotation_position="top left",
        )
    fig.update_xaxes(tickformat="%H:%M")
    fig.update_yaxes(title=sensor)
    fig.update_layout(height=430, margin=dict(l=10, r=10, t=30, b=30), hovermode="x unified")
    return fig


# =============================================================================
# One anomaly: before -> during -> after, with normal range
# =============================================================================
def anomaly_chart(window, sensor, start, end, facts):
    """window: rows of the run to show. facts: result of analysis.event_facts."""
    fig = go.Figure()

    # green band = normal range (mean ± 2 std of the 10 minutes before)
    fig.add_hrect(y0=facts["low"], y1=facts["high"],
                  fillcolor=NORMAL_COLOR, opacity=0.12, line_width=0)
    fig.add_hline(y=facts["mean"], line_dash="dash", line_color=NORMAL_COLOR, line_width=1)

    # red area = annotated anomaly
    fig.add_vrect(x0=start, x1=end, fillcolor=ANOMALY_COLOR, opacity=0.15, line_width=0)

    # sensor reading
    fig.add_trace(go.Scatter(
        x=window["Time"], y=window[sensor], mode="lines", name=sensor,
        line=dict(color=LINE_COLOR, width=1.5),
    ))

    # red dot = biggest change
    fig.add_trace(go.Scatter(
        x=[facts["peak_time"]], y=[facts["peak_value"]], mode="markers",
        marker=dict(color=ANOMALY_COLOR, size=10), name="biggest change",
    ))

    fig.update_xaxes(tickformat="%H:%M")
    fig.update_yaxes(title=sensor)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=30),
                      showlegend=False, hovermode="x unified")
    return fig


# =============================================================================
# Compare with normal operation: normal run(s) and anomalous run overlaid
# =============================================================================
def comparison_chart(runs, sensor, intervals, highlight=None):
    """runs: {name: DataFrame with 'minutes'} (see analysis.runs_for_comparison).
    intervals: anomalies as (start, end) in minutes since start.
    highlight: optional index into intervals; that anomaly is drawn darker and labelled,
    the others lighter, so the whole run stays visible for context.
    """
    fig = go.Figure()
    for name, df in runs.items():
        is_normal = name.startswith("Normal")
        fig.add_trace(go.Scatter(
            x=df["minutes"], y=df[sensor], mode="lines", name=name,
            line=dict(color=NORMAL_RUN_COLOR if is_normal else LINE_COLOR, width=1.3),
            opacity=0.8 if is_normal else 1,
        ))
    for i, (start, end) in enumerate(intervals):
        selected = highlight is None or i == highlight
        label = dict(annotation_text=f"Anomaly {i + 1}", annotation_position="top left")
        fig.add_vrect(
            x0=start, x1=end, fillcolor=ANOMALY_COLOR, line_width=0,
            opacity=0.2 if selected else 0.07,
            **(label if i == highlight else {}),
        )

    fig.update_xaxes(title="Minutes since start of run")
    fig.update_yaxes(title=sensor)
    fig.update_layout(
        height=430, margin=dict(l=10, r=10, t=30, b=40), hovermode="x unified",
        legend=dict(orientation="h", y=1.08, x=0),
    )
    return fig


# =============================================================================
# Task 2, overview: how well does a model detect the events (F1), per OP and sensor
# =============================================================================
def detection_heatmap(scores, selected, dark=False):
    """scores: rows = "All sensors" + sensors, columns = "All OPs" + operating points; each
    cell a dict with F1, events, events_detected, FP. selected: (column, row) to outline."""
    rows, cols = list(scores.index), list(scores.columns)
    f1 = scores.map(lambda m: m["F1"])
    scale = [[0, "#1b222c"], [1, "#3987e5"]] if dark else [[0, "#f0f4fa"], [1, "#6aa5ec"]]

    fig = go.Figure(go.Heatmap(
        x=cols, y=rows, z=f1.values, zmin=0, zmax=0.8, colorscale=scale,
        text=f1.map(lambda v: f"{v:.2f}" if v else "0").values, texttemplate="%{text}",
        textfont=dict(size=12), xgap=2, ygap=2, showscale=False, hoverinfo="skip",
    ))
    # invisible markers make the cells clickable (see heatmap_chart)
    cells = [(c, r) for r in rows for c in cols]
    fig.add_trace(go.Scatter(
        x=[c for c, _ in cells], y=[r for _, r in cells], mode="markers", showlegend=False,
        marker=dict(symbol="square", size=32, color="rgba(0,0,0,0)"),
        selected=dict(marker=dict(opacity=0)), unselected=dict(marker=dict(opacity=0)),
        customdata=[[m["F1"], m["events_detected"], m["events"], m["FP"]]
                    for m in (scores.at[r, c] for c, r in cells)],
        hovertemplate="<b>%{x} · %{y}</b><br>F1 score %{customdata[0]:.2f}<br>"
                      "%{customdata[1]} of %{customdata[2]} events found<br>"
                      "%{customdata[3]} false alarms<extra></extra>",
    ))
    i, j = cols.index(selected[0]), rows.index(selected[1])
    fig.add_shape(type="rect", x0=i - 0.5, x1=i + 0.5, y0=j - 0.5, y1=j + 0.5,
                  line=dict(color=FALSE_COLOR, width=3))
    fig.update_xaxes(side="top", tickfont=dict(size=12), range=[-0.5, len(cols) - 0.5],
                     fixedrange=True, showgrid=False)
    fig.update_yaxes(tickfont=dict(size=12), range=[len(rows) - 0.5, -0.5], fixedrange=True,
                     showgrid=False)
    fig.update_layout(height=50 + 36 * len(rows), margin=dict(l=5, r=5, t=30, b=5))
    return fig


# =============================================================================
# Task 2, detail of one operating point: sensor line with the alarms highlighted
# =============================================================================
ALARMS = {True: ("Correct alarm", CORRECT_COLOR), False: ("False alarm", FALSE_COLOR)}


def alarm_periods(detections):
    """Merge neighbouring flagged 30 s segments into periods: start, end, correct, sensors."""
    flagged = detections["detected"]
    new = (flagged != flagged.shift()) | (detections["in_event"] != detections["in_event"].shift())
    flag_cols = [c for c in detections if c.endswith("_flag")]
    return [{"start": g["time"].iloc[0] - pd.Timedelta(seconds=29), "end": g["time"].iloc[-1],
             "correct": bool(g["in_event"].iloc[0]),
             "sensors": ", ".join(c[:-5] for c in flag_cols if g[c].any())}
            for _, g in detections[flagged].groupby(new.cumsum()[flagged])]


def first_alarms(detections, events):
    """{event index: (time of the first alarm inside the event, seconds after its start)}"""
    alarms = detections.loc[detections["detected"], "time"]
    first = {}
    for i, ev in events.iterrows():
        inside = alarms[alarms.between(ev["start"], ev["end"])]
        if len(inside):
            first[i] = (inside.iloc[0], (inside.iloc[0] - ev["start"]).total_seconds())
    return first


def detection_chart(run, sensor, events, detections, model=None, anomaly=None):
    """Top: sensor line. Bottom: alarms of every model. Annotated events are shaded red in both.

    detections  {model: labelled detections}
    model       its alarms are highlighted on the line. None = compare the models: the first
                alarm of every model is marked and named on the line instead
    anomaly     index in `events` to zoom in on. None = whole run
    """
    all_detections = detections
    readings = run.drop_duplicates("Time").set_index("Time")[sensor]
    start, end = run["Time"].iloc[0], run["Time"].iloc[-1]
    if anomaly is not None:
        a = events.loc[anomaly]
        margin = min(max((a["end"] - a["start"]) * 0.2, pd.Timedelta(minutes=2)), pd.Timedelta(minutes=8))
        start, end = max(start, a["start"] - margin), min(end, a["end"] + margin)
        run = run[run["Time"].between(start, end)]
        events = events[(events["end"] >= start) & (events["start"] <= end)]
        detections = {name: det[det["time"].between(start, end)] for name, det in detections.items()}

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.8, 0.2],
                        vertical_spacing=0.05)
    fig.add_trace(go.Scatter(x=run["Time"], y=run[sensor], mode="lines", showlegend=False,
                             line=dict(color="#8a8f98", width=1.3),
                             hovertemplate="%{x|%H:%M:%S}<br>" + sensor + " %{y:.2f}<extra></extra>"),
                  row=1, col=1)

    periods = {name: alarm_periods(det) for name, det in detections.items()}
    for correct, (label, colour) in ALARMS.items():
        # on the line: the alarm period as a thick stretch, a dot where it starts
        mine = [p for p in periods.get(model, []) if p["correct"] == correct]
        x, y = [], []
        for p in mine:
            part = readings.loc[max(p["start"], start):p["end"]]
            x += [*part.index, None]
            y += [*part, None]
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color=colour, width=3.5),
                                 showlegend=False, hoverinfo="skip"), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=[max(p["start"], start) for p in mine],
            y=[readings.asof(max(p["start"], start)) for p in mine],
            mode="markers", name=label, showlegend=False,
            marker=dict(color=colour, size=5),
            customdata=[[f"{p['start']:%H:%M:%S}", f"{p['end']:%H:%M:%S}", p["sensors"]] for p in mine],
            hovertemplate="<b>" + label + "</b><br>%{customdata[0]}–%{customdata[1]}<br>"
                          "raised by %{customdata[2]}<extra></extra>"), row=1, col=1)
        # below: one lane per model
        for name in detections:
            lane = [p for p in periods[name] if p["correct"] == correct]
            fig.add_trace(go.Scatter(
                x=[t for p in lane for t in (p["start"], p["end"], None)],
                y=[v for _ in lane for v in (name, name, None)],
                mode="lines", line=dict(color=colour, width=14), showlegend=False,
                hovertemplate=f"{name}: {label.lower()}<br>%{{x|%H:%M:%S}}<extra></extra>"),
                row=2, col=1)
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=label,
                                 marker=dict(color=colour, size=9)), row=1, col=1)

    # the first alarm inside each event, drawn larger; models that detect it at the same time share a marker
    shown = events if anomaly is None else events.loc[[anomaly]]
    first = {}  # (event index, time): (seconds after the start, [models])
    for name in [model] if model else detections:
        for i, (t, seconds) in first_alarms(all_detections[name], shown).items():
            first.setdefault((i, t), (seconds, []))[1].append(name)
    fig.add_trace(go.Scatter(
        x=[t for _, t in first], y=[readings.asof(t) for _, t in first],
        mode="markers", name="First detection",
        marker=dict(color=CORRECT_COLOR, size=13, line=dict(color="white", width=2)),
        customdata=[[i + 1, seconds, " and ".join(names)] for (i, _), (seconds, names) in first.items()],
        hovertemplate="<b>%{customdata[2]}: anomaly %{customdata[0]} detected</b><br>%{x|%H:%M:%S}, "
                      "%{customdata[1]:.0f} s after its start<extra></extra>"), row=1, col=1)
    if model is None:
        for (_, t), (seconds, names) in first.items():
            below = names == [list(detections)[-1]]  # the second model's own label goes below the line
            fig.add_annotation(
                x=t, y=readings.asof(t), row=1, col=1, arrowhead=0, arrowwidth=1.5, arrowcolor="#8a8f98",
                ax=0, ay=40 if below else -40, standoff=7,
                bgcolor="#4a4f59", borderpad=3, font=dict(size=12, color="white"),  # readable on the line
                text="+".join(n[0] for n in names) if anomaly is None
                else f"<b>{' + '.join(names)}</b> after {seconds:.0f} s")
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name="Annotated event",
                             marker=dict(color=EVENT_FILL, size=13, symbol="square")), row=1, col=1)

    # events that start together (OP29) share one label
    labels = {}
    for i, ev in events.iterrows():
        for r in (1, 2):
            fig.add_vrect(x0=ev["start"], x1=ev["end"], fillcolor=EVENT_FILL, line_width=0,
                          layer="below", row=r, col=1, exclude_empty_subplots=False)
        near = next((t for t in labels if abs((t - ev["start"]).total_seconds()) < 60), ev["start"])
        labels.setdefault(near, []).append(str(i + 1))
    for t, numbers in labels.items():
        fig.add_annotation(x=max(t, start), y=1, yref="y domain", text=", ".join(numbers), showarrow=False,
                           xanchor="left", yanchor="bottom", font=dict(size=12), row=1, col=1)

    names = list(detections)
    # y is fixed, so dragging over the chart zooms into a time span
    fig.update_yaxes(title_text=sensor + (" (°C)" if sensor.startswith("T") else ""), fixedrange=True,
                     row=1, col=1)
    fig.update_yaxes(categoryorder="array", categoryarray=names[::-1], range=[-0.6, len(names) - 0.4],
                     fixedrange=True, showgrid=False, row=2, col=1)
    fig.update_xaxes(tickformat="%H:%M:%S" if end - start < pd.Timedelta(minutes=8) else "%H:%M",
                     range=[start, end], showgrid=False)
    fig.update_layout(height=430, margin=dict(l=10, r=10, t=50, b=25),
                      legend=dict(orientation="h", y=1.08, yanchor="bottom", x=0))
    return fig


# =============================================================================
# Task 2, detail of all operating points: correct and false alarms per OP
# =============================================================================
def alarms_per_op_chart(metrics):
    """metrics: {op: result of detection.detection_metrics}."""
    ops = list(metrics)
    fig = go.Figure()
    for key, correct in (("TP", True), ("FP", False)):
        label, colour = ALARMS[correct]
        values = [metrics[op][key] for op in ops]
        fig.add_trace(go.Bar(y=ops, x=values, name=label + "s", orientation="h", width=0.55,
                             marker=dict(color=colour), text=values, textposition="outside",
                             cliponaxis=False, hovertemplate="%{y}: %{x} " + label.lower() + "s<extra></extra>"))
    fig.update_traces(width=0.36)
    fig.update_yaxes(autorange="reversed", fixedrange=True)
    fig.update_xaxes(title_text="Number of alarmed 30 s segments", fixedrange=True)
    fig.update_layout(height=430, barmode="group", margin=dict(l=10, r=30, t=50, b=40),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal"))
    return fig


# =============================================================================
# Task 2: forecast quality compared with "the sensor keeps its last value"
# =============================================================================
def forecast_quality_chart(ratios, highlight=None):
    """ratios: rows = sensors (or operating points), columns = models (see detection.relative_mae).
    One dot per model; left of the line at 1 = better than assuming that nothing changes.
    highlight: row label to print in bold (the selected operating point)."""
    rows = list(ratios.index)
    fig = go.Figure()
    for r in rows:  # thin line between the two models, so each row reads as one comparison
        fig.add_trace(go.Scatter(x=list(ratios.loc[r]), y=[r] * ratios.shape[1], mode="lines",
                                 line=dict(color="rgba(138, 143, 152, 0.5)", width=2),
                                 showlegend=False, hoverinfo="skip"))
    # the second marker is smaller, so the first stays visible when both models are equal
    for model, symbol, size in zip(ratios.columns, ("circle", "diamond"), (14, 9)):
        fig.add_trace(go.Scatter(
            x=ratios[model], y=rows, mode="markers", name=model,
            marker=dict(color=MODEL_COLORS[model], size=size, symbol=symbol),
            customdata=[f"{abs(1 - v):.0%} {'smaller' if v < 1 else 'larger'}" for v in ratios[model]],
            hovertemplate="<b>%{y} · " + model + "</b><br>error %{customdata} than<br>"
                          "'nothing changes'<extra></extra>"))
    fig.add_vline(x=1, line=dict(color="#8a8f98", width=1.5, dash="dash"))
    for anchor, text in (("right", "← better "), ("left", " worse →")):
        fig.add_annotation(x=1, y=1, yref="paper", text=text, showarrow=False, xanchor=anchor,
                           yanchor="bottom", font=dict(size=12))
    fig.update_yaxes(autorange="reversed", type="category", fixedrange=True, tickvals=rows,
                     ticktext=[f"<b>{r}</b>" if r == highlight else r for r in rows])
    # same range for every selection, so the charts stay comparable
    values = ratios.to_numpy()
    fig.update_xaxes(title_text="Forecast error relative to 'nothing changes' (= 1)", fixedrange=True,
                     range=[min(0.55, values.min() - 0.05), max(1.45, values.max() + 0.05)])
    fig.update_layout(height=85 + 26 * len(rows), margin=dict(l=10, r=10, t=30, b=40),
                      legend=dict(orientation="h", y=1, yanchor="bottom", x=0, traceorder="normal"))
    return fig
