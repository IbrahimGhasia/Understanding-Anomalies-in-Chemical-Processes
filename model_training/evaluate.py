"""Compare model detections with the expert annotations.

Ground truth per 30 s segment (task slides): 1 if the segment's final reading
(`detection_time`) falls inside an annotated event, else 0.

Which annotations count as "events":
    transient  the single disturbances (nitrogen injections, cooling water off, ...).
               Same events as in the Task 1 dashboard. Used for the main metrics.
    all        also the 'recurrent' entries (e.g. OP18's improperly sealed sample
               valve: ~1 min intervals every ~2.5 min over the whole run).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

TIME_FORMAT = "%H:%M:%S"


def load_events(op_folder, include="transient"):
    """One row per annotated interval: start, end, category, description.

    Kept in file order, so anomaly numbers match Task 1 (core/data.py: load_anomalies).
    """
    path = next((Path(op_folder) / "annotations").glob("test_anormal_experiment_*.yaml"))
    rows = []
    for event in yaml.safe_load(path.read_text())["anomalies"]:
        category = event.get("hasCategory")
        if include == "transient" and category in ("recurrent", "permanent"):
            continue
        begins, ends = event["hasBeginning"], event["hasEnd"]
        if not isinstance(begins, list):
            begins, ends = [begins], [ends]
        text = " ".join(str(event.get("Perturbation") or "").split())
        for b, e in zip(begins, ends):
            rows.append({"start": pd.to_datetime(b, format=TIME_FORMAT),
                         "end": pd.to_datetime(e, format=TIME_FORMAT),
                         "category": category, "description": text})
    events = pd.DataFrame(rows).drop_duplicates(["start", "end"])
    return events.reset_index(drop=True)


def label_segments(detections, events):
    """Add `time` (datetime of the final reading) and `in_event` (ground truth)."""
    out = detections.copy()
    out["time"] = pd.to_datetime(out["detection_time"], format=TIME_FORMAT)
    t = out["time"].to_numpy()[:, None]
    inside = (t >= events["start"].to_numpy()) & (t <= events["end"].to_numpy())
    out["in_event"] = inside.any(axis=1)
    out["event_index"] = np.where(inside.any(axis=1), inside.argmax(axis=1), -1)
    return out


def segment_metrics(labelled):
    """Precision, recall and F1 over all scored segments of the anomalous run."""
    pred, truth = labelled["detected"], labelled["in_event"]
    tp = int((pred & truth).sum())
    fp = int((pred & ~truth).sum())
    fn = int((~pred & truth).sum())
    tn = int((~pred & ~truth).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "precision": precision, "recall": recall, "F1": f1,
            "accuracy": (tp + tn) / len(labelled),
            # accuracy of a model that never raises an alarm (class imbalance reference)
            "accuracy_always_normal": (fp + tn) / len(labelled)}


def event_table(labelled, events):
    """Per event: was it detected, how fast, and which sensors fired first.

    Events can overlap (OP29: event 2 lies inside event 1), so a segment counts for
    every event that contains its final reading.
    """
    sensors = [c[:-5] for c in labelled.columns if c.endswith("_flag")]
    rows = []
    for i, ev in events.iterrows():
        inside = labelled["time"].between(ev["start"], ev["end"])
        hits = labelled[inside & labelled["detected"]]
        first = hits.iloc[0] if len(hits) else None
        rows.append({
            "event": i + 1,
            "start": ev["start"].strftime(TIME_FORMAT),
            "end": ev["end"].strftime(TIME_FORMAT),
            "segments_in_event": int(inside.sum()),
            "segments_flagged": len(hits),
            "detected": first is not None,
            "first_detection": first["time"].strftime(TIME_FORMAT) if first is not None else None,
            "delay_s": (first["time"] - ev["start"]).total_seconds() if first is not None else None,
            "first_sensors": ", ".join(s for s in sensors if first is not None and first[f"{s}_flag"]),
        })
    return pd.DataFrame(rows)


def summarise(labelled, events):
    """Segment metrics plus event recall and mean delay, as one flat dict."""
    table = event_table(labelled, events)
    detected = table[table["detected"]]
    return {**segment_metrics(labelled),
            "events": len(table),
            "events_detected": int(table["detected"].sum()),
            "event_recall": float(table["detected"].mean()) if len(table) else 0.0,
            "mean_delay_s": float(detected["delay_s"].mean()) if len(detected) else None}
