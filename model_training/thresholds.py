"""Second step after training: raise thresholds that are unrealistically low.

The slide rule (99.9th percentile of the normal test scores of ONE operating point) fails
when that normal run is short or unusually calm: OP17 has only 15 normal test windows and
T711/T712 barely move (std 0.018), so ordinary fluctuation already raises an alarm.

Adjusted rule, per model and sensor:
    threshold = max(slide-rule threshold of this OP, median of the slide-rule thresholds of all OPs)

It uses normal runs only, never the annotations or the anomalous runs. Thresholds that are
already above the median stay as they are.
"""
import json

import pandas as pd

from . import evaluate
from .task2_starter import SENSORS


def adjusted_thresholds(tables):
    """tables: {op: slide-rule thresholds, rows = sensors, columns = models} -> same structure."""
    floor = pd.concat(tables).groupby(level=1).median()
    return {op: t.clip(lower=floor.loc[t.index, t.columns]) for op, t in tables.items()}


def apply_thresholds(detections, thresholds):
    """Recompute flags of a detections table. thresholds: Series indexed by sensor."""
    out = detections.copy()
    for s in SENSORS:
        out[f"{s}_threshold"] = thresholds[s]
        out[f"{s}_flag"] = out[f"{s}_score"] > thresholds[s]
    out["detected"] = out[[f"{s}_flag" for s in SENSORS]].any(axis=1)
    return out


def write_adjusted(results_dir, data_dir):
    """Write thresholds_adjusted.csv and metrics_adjusted.json for every OP with results."""
    tables = {p.parent.name: pd.read_csv(p, index_col="sensor")
              for p in sorted(results_dir.glob("*/thresholds.csv"))}
    for op, table in adjusted_thresholds(tables).items():
        out = results_dir / op
        table.to_csv(out / "thresholds_adjusted.csv")
        events = evaluate.load_events(data_dir / op)
        metrics = {}
        for model in table.columns:
            det = apply_thresholds(pd.read_csv(out / f"detections_{model}.csv"), table[model])
            metrics[model] = evaluate.summarise(evaluate.label_segments(det, events), events)
        (out / "metrics_adjusted.json").write_text(json.dumps(metrics, indent=2, default=float))
