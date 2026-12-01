"""Plotly figures used on the pages."""
import plotly.graph_objects as go

from .config import (
    ANOMALY_COLOR, HEATMAP_MAX, LINE_COLOR, NORMAL_COLOR, NORMAL_RUN_COLOR,
    SENSORS,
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
