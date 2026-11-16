"""Cmd to run this script: streamlit run app.py

Task 1: How do sensor readings change when an anomaly occurs?
"""
# Imports
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yaml
from plotly.subplots import make_subplots


## Page setup
st.set_page_config(page_title="Anomalies in Batch Distillation", layout="wide")
st.title("Anomalies in Batch Distillation")
st.caption("Task 1 · How do sensor readings change when an anomaly occurs?")

DATA_DIR = Path(__file__).with_name("batch_distillation_dataset")

# The 11 sensors used in this project (from the dataset README)
SENSORS = {
    "FT703": "Top product flow",
    "FT704": "Reflux flow",
    "FYI702": "Cooling-water flow",
    "PDI701": "Pressure difference along column",
    "PDI702": "Pressure difference at buffer vessel V002",
    "PY23": "Pressure in top vessel G001",
    "T703": "Reboiler liquid temperature",
    "T705": "Temperature top of C003",
    "T709": "Temperature below C001",
    "T711": "Temperature between C001 and C002",
    "T712": "Temperature between C002 and C003",
}

# consistent colours: anomalous run, normal run, anomaly band
COLOR_ANOMALOUS = "#0072B2"
COLOR_NORMAL = "#9E9E9E"
COLOR_BAND = "red"


## Data loading
def to_seconds(hhmmss):
    """'HH:MM:SS' -> seconds since midnight."""
    h, m, s = (int(x) for x in str(hhmmss).split(":"))
    return h * 3600 + m * 60 + s


@st.cache_data  # cache so files are only read once
def load_run(op, file_name):
    df = pd.read_csv(DATA_DIR / op / "measurements" / file_name)
    df = df[["Time", *SENSORS]]
    clock = df["Time"].map(to_seconds)
    # elapsed minutes since the run started -> runs with different start times can be overlaid
    df["minutes"] = (clock - clock.iloc[0]) / 60
    return df


def find_sensor_ids(node):
    """Recursively collect every Sensor id mentioned in a YAML annotation entry."""
    ids = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "Sensor" and isinstance(value, dict) and "id" in value:
                ids.append(value["id"])
            else:
                ids += find_sensor_ids(value)
    elif isinstance(node, list):
        for item in node:
            ids += find_sensor_ids(item)
    return ids


@st.cache_data
def load_annotations(op, run_start):
    """One row per annotated event, times as minutes since the start of the anomalous run.

    The YAML can list the same event several times (one entry per perturbation),
    so entries are grouped by id + interval and their sensors are merged.
    Recurrent events store lists of beginnings/ends -> one row per interval.
    """
    path = DATA_DIR / op / "annotations" / "test_anormal_experiment_001.yaml"
    entries = yaml.safe_load(path.read_text())["anomalies"]

    def as_list(value):
        return value if isinstance(value, list) else [value]

    events = {}
    for entry in entries:
        for begin, end in zip(as_list(entry["hasBeginning"]), as_list(entry["hasEnd"])):
            if to_seconds(end) < to_seconds(begin):  # skip broken intervals in the annotations
                continue
            key = (entry["id"], begin, end)
            if key not in events:
                events[key] = {
                    "id": entry["id"],
                    "start": begin,
                    "end": end,
                    "category": entry.get("hasCategory") or "",
                    "perturbation": " ".join(str(entry.get("Perturbation", "")).split()),
                    "sensors": [],
                }
            for sensor in find_sensor_ids(entry):
                if sensor not in events[key]["sensors"]:
                    events[key]["sensors"].append(sensor)

    table = pd.DataFrame(events.values())
    table["start_min"] = (table["start"].map(to_seconds) - run_start) / 60
    table["end_min"] = (table["end"].map(to_seconds) - run_start) / 60
    table["duration_min"] = table["end_min"] - table["start_min"]
    table["sensors"] = table["sensors"].map(", ".join)
    return table.sort_values("start_min").reset_index(drop=True)


## Input widgets (on sidebar)
operating_points = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())
op = st.sidebar.selectbox("Operating point", operating_points)

anomalous = load_run(op, "test_anormal_experiment_001.csv")
events = load_annotations(op, to_seconds(anomalous["Time"].iloc[0]))

# default sensors: the ones named in this OP's annotations (if they are among the 11)
annotated = [s for s in SENSORS if s in ", ".join(events["sensors"]).split(", ")]
selected_sensors = st.sidebar.multiselect(
    "Sensors",
    list(SENSORS),
    default=annotated or ["T712", "FT704"],
    format_func=lambda s: f"{s} – {SENSORS[s]}",
)

show_normal = st.sidebar.checkbox("Overlay normal run", value=True)
normal = None
if show_normal:
    normal_files = sorted(
        f.name for f in (DATA_DIR / op / "measurements").glob("train_normal_*.csv")
    )
    normal_file = st.sidebar.selectbox("Normal run", normal_files)
    normal = load_run(op, normal_file)

if not selected_sensors:
    st.warning("Select at least one sensor.")
    st.stop()


## Overview
st.header(f"Overview · {op}")
n_events, total, length, sensors = st.columns(4)
n_events.metric("Annotated events", len(events))
# count each second once, even where annotated intervals overlap
inside_any = pd.Series(False, index=anomalous.index)
for _, ev in events.iterrows():
    inside_any |= anomalous["minutes"].between(ev["start_min"], ev["end_min"])
total.metric("Total anomalous time", f"{inside_any.sum() / 60:.1f} min")
length.metric("Run length", f"{anomalous['minutes'].iloc[-1]:.0f} min")
sensors.metric("Sensors named in annotations", len(annotated))

st.dataframe(
    events[["id", "start", "end", "duration_min", "category", "sensors", "perturbation"]],
    hide_index=True,
    width="stretch",
    column_config={"duration_min": st.column_config.NumberColumn("duration (min)", format="%.1f")},
)


## Charts
def sensor_chart(window=None):
    """One stacked line chart per selected sensor with red anomaly bands."""
    fig = make_subplots(
        rows=len(selected_sensors),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.02,
        subplot_titles=[f"{s} – {SENSORS[s]}" for s in selected_sensors],
    )
    runs = [("Anomalous run", anomalous, COLOR_ANOMALOUS)]
    if normal is not None:
        runs.insert(0, ("Normal run", normal, COLOR_NORMAL))

    for row, sensor in enumerate(selected_sensors, start=1):
        for name, df, color in runs:
            if window is not None:
                df = df[df["minutes"].between(*window)]
            fig.add_trace(
                go.Scattergl(
                    x=df["minutes"],
                    y=df[sensor],
                    name=name,
                    line=dict(color=color, width=1.2),
                    legendgroup=name,
                    showlegend=row == 1,
                ),
                row=row,
                col=1,
            )

    for _, event in events.iterrows():
        fig.add_vrect(
            x0=event["start_min"],
            x1=event["end_min"],
            fillcolor=COLOR_BAND,
            opacity=0.15,
            line_width=0,
            row="all",
            col=1,
        )

    if window is not None:
        fig.update_xaxes(range=list(window))
    fig.update_xaxes(title_text="Minutes since start of run", row=len(selected_sensors), col=1)
    fig.update_layout(
        height=max(300, 180 * len(selected_sensors)),
        margin=dict(l=10, r=10, t=60, b=40),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
        hovermode="x unified",
    )
    return fig


st.header("Sensor readings over the whole run")
st.caption("Red bands = annotated anomaly intervals. Grey = normal run at the same operating point (aligned by elapsed time).")
st.plotly_chart(sensor_chart(), width="stretch")


## Event zoom: before / during / after
st.header("Zoom into one event")
left, right = st.columns(2)
event_idx = left.selectbox(
    "Event",
    events.index,
    format_func=lambda i: f"{events.at[i, 'id']}  ({events.at[i, 'start']} – {events.at[i, 'end']})",
)
margin = right.slider("Minutes before / after the event", 1, 30, 10)

event = events.loc[event_idx]
start, end = event["start_min"], event["end_min"]
st.caption(f"**Perturbation:** {event['perturbation']}")
st.plotly_chart(sensor_chart(window=(start - margin, end + margin)), width="stretch")

# simple numbers: mean of each sensor before, during and after the event
t = anomalous["minutes"]
phases = {
    "before": anomalous[t.between(start - margin, start, inclusive="left")],
    "during": anomalous[t.between(start, end)],
    "after": anomalous[t.between(end, end + margin, inclusive="right")],
}
summary = pd.DataFrame({name: part[selected_sensors].mean() for name, part in phases.items()})
summary["change during (%)"] = (summary["during"] - summary["before"]) / summary["before"].abs() * 100
summary["after vs before (%)"] = (summary["after"] - summary["before"]) / summary["before"].abs() * 100
summary["std before"] = phases["before"][selected_sensors].std()
summary["std during"] = phases["during"][selected_sensors].std()

st.subheader("Mean before / during / after")
st.caption("Large 'change during' = sensor reacts; 'after vs before' near 0 = sensor recovered; higher std during = stronger fluctuations.")
st.dataframe(summary.round(3), width="stretch")
