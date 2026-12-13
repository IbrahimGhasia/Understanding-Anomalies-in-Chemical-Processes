"""Detection timeline: one sensor trace on top, then annotation + one dot row per model."""
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

EVENT_FILL = "rgba(214, 39, 40, 0.15)"
MODEL_COLOURS = {"Ridge": "#1f77b4", "LSTM": "#ff7f0e"}


def timeline_figure(run, sensor, events, detections, title=None):
    """
    run         DataFrame of the anomalous run with a datetime 'time' column and sensor columns
    sensor      sensor shown in the top panel
    events      output of evaluate.load_events
    detections  {model name: labelled detections (evaluate.label_segments)}
    """
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.62, 0.38],
                        vertical_spacing=0.04)

    fig.add_trace(go.Scatter(x=run["time"], y=run[sensor], mode="lines", name=sensor,
                             line=dict(color="#444", width=1.2)), row=1, col=1)

    rows = ["Expert annotation", *detections]
    for _, ev in events.iterrows():
        for r in (1, 2):
            fig.add_vrect(x0=ev["start"], x1=ev["end"], fillcolor=EVENT_FILL,
                          line_width=0, layer="below", row=r, col=1,
                          exclude_empty_subplots=False)  # else event 1 is skipped in the empty lower panel
        fig.add_trace(go.Scatter(x=[ev["start"], ev["end"]], y=[rows[0]] * 2, mode="lines",
                                 line=dict(color="#d62728", width=10), showlegend=False,
                                 hovertemplate=f"{ev['start']:%H:%M:%S}–{ev['end']:%H:%M:%S}<extra></extra>"),
                      row=2, col=1)

    for name, det in detections.items():
        flagged = det[det["detected"]]
        sensors = flagged.filter(like="_flag").apply(
            lambda r: ", ".join(c[:-5] for c, v in r.items() if v), axis=1)
        colour = MODEL_COLOURS.get(name, "#2ca02c")
        fig.add_trace(go.Scatter(
            x=flagged["time"], y=[name] * len(flagged), mode="markers", name=f"{name} detection",
            marker=dict(size=8, color=colour,
                        symbol=["circle" if t else "x" for t in flagged["in_event"]]),
            customdata=sensors, hovertemplate="%{x|%H:%M:%S}<br>sensors: %{customdata}<extra>" + name + "</extra>"),
            row=2, col=1)

    fig.update_yaxes(title_text=sensor, row=1, col=1)
    fig.update_yaxes(categoryorder="array", categoryarray=rows[::-1], row=2, col=1)
    fig.update_xaxes(tickformat="%H:%M", title_text="Time within the run", row=2, col=1)
    fig.add_annotation(text="● segment ends inside an annotated event   ✕ outside (possible false alarm)",
                       xref="paper", yref="paper", x=1, y=1.08, xanchor="right", showarrow=False,
                       font=dict(size=11, color="#666"))
    fig.update_layout(title=title, height=520, template="plotly_white",
                      legend=dict(orientation="h", y=1.08, x=0),
                      margin=dict(l=70, r=20, t=80, b=50))
    return fig


def load_run_with_time(csv_path):
    run = pd.read_csv(csv_path)
    run["time"] = pd.to_datetime(run["Time"], format="%H:%M:%S")
    return run
