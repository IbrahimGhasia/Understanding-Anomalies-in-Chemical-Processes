"""Train both forecasters on one operating point and write all Task 2 results.

    python -m model_training.run_op OP18            # from the project root
    python -m model_training.run_op OP18 --sensor T711
    python -m model_training.run_op all             # all six operating points (~5 min)

Writes to results/<OP>/:
    mae.csv                 forecast MAE per sensor (original units), per model
    rmse.csv                forecast RMSE per sensor (original units), per model
    thresholds.csv          99.9th-percentile cutoff per sensor, per model
    detections_<model>.csv  one row per scored segment of the anomalous run
    events_<model>.csv      per annotated event: detected?, delay, first sensors
    thresholds_adjusted.csv, metrics_adjusted.json   see thresholds.py (needs all OPs)
    metrics.json            hyperparameters + segment/event metrics per model
    forecasts.npz           scaled forecasts (normal test + anomalous test) per model
    timeline_<sensor>.html  sensor trace + annotation + detections of both models
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from . import evaluate
from .models import LSTMForecaster, Persistence, RidgeForecaster
from .plots import load_run_with_time, timeline_figure
from .thresholds import write_adjusted
from .task2_starter import (SENSORS, fit_thresholds, forecast_mae, make_detections,
                            prepare_operating_point, score_forecasts)

# sensor where the anomalies of each OP are most visible (same as the dashboard's core/config.py)
DEFAULT_SENSOR = {"OP10": "T705", "OP17": "T709", "OP18": "T711",
                  "OP22": "T709", "OP29": "T711", "OP31": "FYI702"}

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "batch_distillation_dataset"
RESULTS_DIR = ROOT / "results"


def run(op, sensor):
    op_folder = DATA_DIR / op
    out = RESULTS_DIR / op
    out.mkdir(parents=True, exist_ok=True)

    data = prepare_operating_point(op_folder)
    print(f"{op}: train {data.train.X.shape}, normal test {data.normal_test.X.shape}, "
          f"anomalous test {data.anomalous_test.X.shape}")

    events = {k: evaluate.load_events(op_folder, include=k) for k in ("transient", "all")}

    mae, rmse, thresholds, metrics, forecasts, labelled = {}, {}, {}, {}, {}, {}
    observed = data.scaler.inverse_transform(data.normal_test.y)
    for model in (Persistence(), RidgeForecaster(relative_inputs=True), LSTMForecaster()):
        t0 = time.time()
        model.fit(data.train.X, data.train.y)
        fit_s = time.time() - t0

        normal_fc = model.predict(data.normal_test.X)
        normal_scores = score_forecasts(data.normal_test, normal_fc, data.scaler)
        mae[model.name] = forecast_mae(normal_scores)
        squared = (observed - data.scaler.inverse_transform(normal_fc)) ** 2
        rmse[model.name] = pd.Series(np.sqrt(squared.mean(axis=(0, 1))), index=SENSORS)
        if isinstance(model, Persistence):   # reference for the MAE table only
            continue

        thresholds[model.name] = fit_thresholds(normal_scores)
        anomalous_fc = model.predict(data.anomalous_test.X)
        scores = score_forecasts(data.anomalous_test, anomalous_fc, data.scaler)
        detections = make_detections(data.anomalous_test, scores, thresholds[model.name])

        lab = evaluate.label_segments(detections, events["transient"])
        lab.to_csv(out / f"detections_{model.name}.csv", index=False)
        evaluate.event_table(lab, events["transient"]).to_csv(out / f"events_{model.name}.csv", index=False)
        labelled[model.name] = lab

        metrics[model.name] = {
            "fit_seconds": round(fit_s, 1),
            "hyperparameters": model.hyperparameters(),
            "transient_events": evaluate.summarise(lab, events["transient"]),
            "all_annotations": evaluate.summarise(
                evaluate.label_segments(detections, events["all"]), events["all"]),
        }
        forecasts[f"{model.name}_normal_test"] = normal_fc
        forecasts[f"{model.name}_anomalous_test"] = anomalous_fc
        if isinstance(model, LSTMForecaster):
            torch.save(model.net.state_dict(), out / "lstm.pt")
        print(f"  {model.name}: fitted in {fit_s:.1f}s")

    mae_table = pd.DataFrame(mae)
    mae_table.index.name = "sensor"
    mae_table.to_csv(out / "mae.csv")
    rmse_table = pd.DataFrame(rmse)
    rmse_table.index.name = "sensor"
    rmse_table.to_csv(out / "rmse.csv")
    thr_table = pd.DataFrame(thresholds)
    thr_table.index.name = "sensor"
    thr_table.to_csv(out / "thresholds.csv")
    np.savez_compressed(out / "forecasts.npz", **forecasts)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))

    anomalous_csv = next((op_folder / "measurements").glob("test_anormal_experiment_*.csv"))
    fig = timeline_figure(load_run_with_time(anomalous_csv), sensor, events["transient"], labelled,
                          title=f"{op}: {sensor} with Ridge and LSTM detections")
    fig.write_html(out / f"timeline_{sensor}.html", include_plotlyjs="cdn")
    try:
        fig.write_image(out / f"timeline_{sensor}.png", width=1400, height=560, scale=2)
    except Exception as err:  # kaleido missing or no Chrome available
        print(f"  (PNG export skipped: {err})")

    report(op, mae_table, thr_table, metrics, labelled, events["transient"])


def report(op, mae_table, thr_table, metrics, labelled, events):
    pd.set_option("display.width", 140)
    print(f"\n=== {op}: forecast MAE on normal test windows (original units) ===")
    print(mae_table.round(4).to_string())
    print("\n=== Detection thresholds (99.9th percentile of normal test scores) ===")
    print(thr_table.round(4).to_string())
    for name, m in metrics.items():
        print(f"\n=== {name} ===  hyperparameters: "
              + json.dumps({k: v for k, v in m['hyperparameters'].items() if k != 'validation_mae_per_alpha'}))
        for scope in ("transient_events", "all_annotations"):
            s = m[scope]
            print(f"  [{scope:16}] precision {s['precision']:.2f}  recall {s['recall']:.2f}  F1 {s['F1']:.2f}"
                  f"  | events {s['events_detected']}/{s['events']}  mean delay {s['mean_delay_s']} s"
                  f"  | TP {s['TP']} FP {s['FP']} FN {s['FN']} TN {s['TN']}")
        print(evaluate.event_table(labelled[name], events).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ops", nargs="*", default=["OP18"], help="operating points, or 'all'")
    parser.add_argument("--sensor", choices=SENSORS,
                        help="sensor of the timeline plot (default: most reactive sensor of the OP)")
    args = parser.parse_args()
    ops = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir()) if args.ops == ["all"] else args.ops
    for op in ops:
        run(op, args.sensor or DEFAULT_SENSOR.get(op, "T709"))
    write_adjusted(RESULTS_DIR, DATA_DIR)
