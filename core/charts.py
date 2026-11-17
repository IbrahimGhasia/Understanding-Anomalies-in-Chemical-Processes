"""Plotly figures used on the pages."""
import plotly.graph_objects as go

from .config import (
    ANOMALY_COLOR, HEATMAP_MAX, LINE_COLOR, NORMAL_COLOR, NORMAL_RUN_COLOR,
    SENSOR_LIST, SENSORS, SHORT_NAMES,
)


def two_lines(text):
    """Split a label at the middle space so it fits under a narrow column."""
    words = text.split()
    half = (len(words) + 1) // 2
    return " ".join(words[:half]) + "<br>" + " ".join(words[half:])


# =============================================================================
# Heatmap: which sensors react at which operating point
# =============================================================================
def heatmap_chart(scores, row_labels):
    """scores: rows = operating points, columns = sensors (see analysis.change_score_table)."""
    sensors = list(scores.columns)
    # full description per cell, shown on hover
    full_names = [[SENSORS[s] for s in sensors] for _ in row_labels]

    fig = go.Figure(go.Heatmap(
        x=sensors,
        y=row_labels,
        z=scores.values,
        zmin=0,
        zmax=HEATMAP_MAX,
        colorscale="Reds",
        texttemplate="%{z}",
        customdata=full_names,
        colorbar=dict(title="Change<br>(× normal)"),
        hovertemplate=(
            "%{y}<br><b>%{x}</b> – %{customdata}<br>"
            "changed %{z}× its normal fluctuation<extra></extra>"
        ),
    ))
    # x-axis: sensor ID in bold + everyday name underneath
    fig.update_xaxes(
        tickmode="array",
        tickvals=sensors,
        ticktext=[f"<b>{s}</b><br>{two_lines(SHORT_NAMES[s])}" for s in sensors],
        side="bottom",
    )
    fig.update_yaxes(autorange="reversed")  # first operating point on top
    fig.update_layout(height=100 + 45 * len(row_labels), margin=dict(l=10, r=10, t=10, b=10))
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
            annotation_text=f"Anomaly {i + 1}", annotation_position="top left",
        )
    fig.update_xaxes(tickformat="%H:%M", title="Time of day")
    fig.update_yaxes(title=sensor)
    fig.update_layout(height=450, margin=dict(l=10, r=10, t=30, b=40), hovermode="x unified")
    return fig


# =============================================================================
# One anomaly: before -> during -> after, with normal range
# =============================================================================
def anomaly_chart(window, sensor, start, end, facts, label=None, compact=False):
    """window: rows of the run to show. facts: result of analysis.event_facts.

    compact=True gives the small version used on the overview cards
    (no labels, smaller height).
    """
    fig = go.Figure()

    # green band = normal range (mean ± 2 std of the 10 minutes before)
    fig.add_hrect(
        y0=facts["low"], y1=facts["high"],
        fillcolor=NORMAL_COLOR, opacity=0.12, line_width=0,
        annotation_text=None if compact else "normal range (before)",
        annotation_position="bottom left",
    )
    if not compact:
        fig.add_hline(y=facts["mean"], line_dash="dash", line_color=NORMAL_COLOR, line_width=1)

    # red area = annotated anomaly
    fig.add_vrect(
        x0=start, x1=end,
        fillcolor=ANOMALY_COLOR, opacity=0.15, line_width=0,
        annotation_text=None if compact else label, annotation_position="top left",
    )

    # sensor reading
    fig.add_trace(go.Scatter(
        x=window["Time"], y=window[sensor], mode="lines", name=sensor,
        line=dict(color=LINE_COLOR, width=1.3 if compact else 1.5),
    ))

    # red dot = biggest change
    fig.add_trace(go.Scatter(
        x=[facts["peak_time"]], y=[facts["peak_value"]],
        mode="markers" if compact else "markers+text",
        text=[f"{facts['peak_change']:+.3g}"], textposition="bottom center",
        marker=dict(color=ANOMALY_COLOR, size=8 if compact else 10),
        name="biggest change",
    ))

    fig.update_xaxes(tickformat="%H:%M", title=None if compact else "Time of day")
    fig.update_yaxes(title=None if compact else sensor)
    fig.update_layout(
        height=210 if compact else 450,
        margin=dict(l=5, r=5, t=5, b=5) if compact else dict(l=10, r=10, t=30, b=40),
        showlegend=False,
        hovermode="x unified",
    )
    return fig


# =============================================================================
# Compare with normal operation: normal run(s) and anomalous run overlaid
# =============================================================================
def comparison_chart(runs, sensor, intervals, x_range=None):
    """runs: {name: DataFrame with 'minutes'} (see analysis.runs_for_comparison).
    intervals: anomalies as (start, end) in minutes since start.
    x_range: optional (from, to) in minutes to zoom in.
    """
    fig = go.Figure()
    for name, df in runs.items():
        if x_range is not None:  # cut to the window so the y-axis fits the zoomed part
            df = df[df["minutes"].between(*x_range)]
        is_normal = name.startswith("Normal")
        fig.add_trace(go.Scatter(
            x=df["minutes"], y=df[sensor], mode="lines", name=name,
            line=dict(color=NORMAL_RUN_COLOR if is_normal else LINE_COLOR, width=1.3),
            opacity=0.8 if is_normal else 1,
        ))
    for start, end in intervals:
        fig.add_vrect(x0=start, x1=end, fillcolor=ANOMALY_COLOR, opacity=0.15, line_width=0)

    if x_range is not None:
        fig.update_xaxes(range=list(x_range))
    fig.update_xaxes(title="Minutes since start of run")
    fig.update_yaxes(title=sensor)
    fig.update_layout(
        height=400, margin=dict(l=10, r=10, t=30, b=40), hovermode="x unified",
        legend=dict(orientation="h", y=1.08, x=0),
    )
    return fig
