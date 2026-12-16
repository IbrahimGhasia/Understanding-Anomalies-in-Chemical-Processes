"""Task 2: load the model results of model_training/run_op.py and compute the metrics
for the operating point(s) and sensor(s) selected on the Detection page.

Detection rule (task slides): a 30 s segment is flagged when a sensor's score (mean
absolute forecast residual) exceeds that sensor's threshold. With "all sensors" a
segment is flagged if ANY of the 11 sensors exceeds its threshold; with one sensor
only that sensor's flag counts.

Threshold rules (see model_training/thresholds.py):
    adjusted  slide rule, but never below the sensor's median threshold over all OPs
    slide     99.9th percentile of the OP's own normal test scores

Ground truth: 1 if the segment's final reading falls inside an annotated transient event.
"""
import numpy as np
import pandas as pd
import streamlit as st

from model_training import evaluate
from model_training.thresholds import apply_thresholds

from .config import DATA_DIR, OPERATING_POINTS, RESULTS_DIR, SENSOR_LIST

MODELS = ("Ridge", "LSTM")
THRESHOLD_FILES = {"adjusted": "thresholds_adjusted", "slide": "thresholds"}
REFERENCE = "Persistence"  # "sensor keeps its last value", for MAE comparison only


# =============================================================================
# Loading
# =============================================================================
def available_ops():
    """Operating points for which run_op.py has written results."""
    return [op for op in OPERATING_POINTS if (RESULTS_DIR / op / "metrics_adjusted.json").exists()]


@st.cache_data
def load_detections(op, model, rule):
    """One row per scored segment of the anomalous run (see evaluate.label_segments)."""
    det = pd.read_csv(RESULTS_DIR / op / f"detections_{model}.csv")
    det["time"] = pd.to_datetime(det["time"])
    return apply_thresholds(det, load_table(op, THRESHOLD_FILES[rule])[model])


@st.cache_data
def load_events(op):
    """Annotated transient events of the anomalous run: start, end, category, description."""
    return evaluate.load_events(DATA_DIR / op, include="transient")


@st.cache_data
def load_table(op, name):
    """mae.csv, rmse.csv, thresholds.csv or thresholds_adjusted.csv: rows = sensors, columns = models."""
    return pd.read_csv(RESULTS_DIR / op / f"{name}.csv", index_col="sensor")


# =============================================================================
# Filtering and metrics
# =============================================================================
def apply_sensor(detections, sensor=None):
    """Detections where only `sensor` may raise an alarm (None = any sensor, the default rule)."""
    if sensor is None:
        return detections
    out = detections.copy()
    out["detected"] = out[f"{sensor}_flag"]
    return out


def detection_metrics(ops, sensor, model, rule):
    """Segment precision / recall / F1 pooled over the segments of all selected OPs,
    plus event recall and mean time to first detection."""
    segments, events, detected, delays = [], 0, 0, []
    for op in ops:
        lab = apply_sensor(load_detections(op, model, rule), sensor)
        table = evaluate.event_table(lab, load_events(op))
        segments.append(lab)
        events += len(table)
        detected += int(table["detected"].sum())
        delays += table.loc[table["detected"], "delay_s"].tolist()
    m = evaluate.segment_metrics(pd.concat(segments, ignore_index=True))
    return {**m, "events": events, "events_detected": detected,
            "mean_delay_s": float(np.mean(delays)) if delays else None}


def first_detection_table(op, sensor, rule):
    """Seconds from the start of each anomaly to the first alarm of each model (NaN = not detected).
    With "all sensors" also which sensor(s) raised that first alarm."""
    tables = {m: evaluate.event_table(apply_sensor(load_detections(op, m, rule), sensor), load_events(op))
              .set_index("event") for m in MODELS}
    rows = []
    for event, t in tables[MODELS[0]].iterrows():
        delay = {m: pd.to_numeric(tables[m].at[event, "delay_s"]) for m in MODELS}
        row = {"Anomaly": event, "Start": t["start"]}
        for m in MODELS:
            row[f"{m} (s)"] = delay[m]
            if sensor is None:
                row[f"{m} raised by"] = tables[m].at[event, "first_sensors"] or "—"
        rows.append({**row, "Earlier": compare_delays(delay)})
    return pd.DataFrame(rows)


def compare_delays(delay):
    """delay: {model: seconds or None/NaN}. Which model raised its first alarm earlier?"""
    found = {m: s for m, s in delay.items() if pd.notna(s)}
    if not found:
        return "Not detected"
    if len(found) == 1:
        return f"Only {next(iter(found))}"
    if len(set(found.values())) == 1:
        return "Same time"
    first = min(found, key=found.get)
    return f"{first}, by {max(found.values()) - found[first]:.0f} s"


def forecast_error(ops, sensors, model):
    """Forecast error on the normal test windows.

    One OP and one sensor: ("MAE", value in the sensor's units).
    Otherwise sensors have different units, so the MAE is shown relative to the
    persistence forecast: ("MAE vs. persistence", mean of model MAE / persistence MAE).
    Below 1 = better than "the sensor keeps its last value".
    """
    if len(ops) == 1 and len(sensors) == 1:
        return "MAE", float(load_table(ops[0], "mae").at[sensors[0], model])
    ratios = [load_table(op, "mae").loc[sensors, model] / load_table(op, "mae").loc[sensors, REFERENCE]
              for op in ops]
    return "MAE vs. persistence", float(pd.concat(ratios).mean())


def relative_mae(ops, sensors):
    """MAE of each model / MAE of the persistence forecast, averaged over the selected OPs.
    Rows = sensors, or operating points when one sensor is shown for several OPs."""
    ratios = {}
    for op in ops:
        mae = load_table(op, "mae").loc[sensors]
        ratios[op] = mae[list(MODELS)].div(mae[REFERENCE], axis=0)
    level = 0 if len(sensors) == 1 else 1
    return pd.concat(ratios).groupby(level=level, sort=False).mean()


def forecast_table(ops, sensors, rule):
    """MAE, RMSE and threshold per OP and sensor for both models (and persistence MAE)."""
    rows = []
    for op in ops:
        mae, rmse, thr = (load_table(op, n) for n in ("mae", "rmse", THRESHOLD_FILES[rule]))
        for s in sensors:
            row = {"Operating point": op, "Sensor": s}
            for m in MODELS:
                row[f"MAE {m}"] = mae.at[s, m]
            row[f"MAE {REFERENCE}"] = mae.at[s, REFERENCE]
            for m in MODELS:
                row[f"RMSE {m}"] = rmse.at[s, m]
            for m in MODELS:
                row[f"Threshold {m}"] = thr.at[s, m]
            rows.append(row)
    table = pd.DataFrame(rows)
    return table.drop(columns="Operating point") if len(ops) == 1 else table


ALL_OPS, ALL_SENSORS = "All OPs", "All sensors"  # first column / row of the overview heatmap


@st.cache_data(show_spinner="Computing detection scores…")
def score_table(ops, model, rule):
    """Detection metrics for every heatmap cell: rows = sensors, columns = operating points."""
    return pd.DataFrame({
        col: {row: detection_metrics(ops if col == ALL_OPS else [col],
                                     None if row == ALL_SENSORS else row, model, rule)
              for row in (ALL_SENSORS, *SENSOR_LIST)}
        for col in (ALL_OPS, *ops)
    })


def model_table(ops, sensor, rule):
    """All metrics of both models next to each other, for the current selection."""
    rows = []
    for m in MODELS:
        r = detection_metrics(ops, sensor, m, rule)
        label, err = forecast_error(ops, SENSOR_LIST if sensor is None else [sensor], m)
        rows.append({"Model": m, "F1": r["F1"], "Precision": r["precision"], "Recall": r["recall"],
                     "Events found": f"{r['events_detected']} / {r['events']}",
                     "False alarms": r["FP"], "First detection (s)": r["mean_delay_s"], label: err})
    return pd.DataFrame(rows)
