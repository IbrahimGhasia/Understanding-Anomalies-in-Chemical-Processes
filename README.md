# Understanding Anomalies in Chemical Processes

**Sensor Reaction Map**: a Streamlit dashboard for the Visualization & AI master project (VIA group, RPTU).

**Task 1: how do sensor readings change when an anomaly occurs?**
The dashboard plots the 11 project sensors of each anomalous batch-distillation run,
shades the annotated anomaly intervals (from the YAML annotations) and optionally
overlays the normal run of the same operating point.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Task 2: train and evaluate the forecasters

```bash
python -m model_training.run_op OP18              # about 1 min (LSTM on CPU)
python -m model_training.run_op OP18 --sensor T711
```

## Structure

```text
app.py                     Task 1: the one-page dashboard (heatmap left, detail of the clicked cell right)
core/                      code used by the dashboard
  config.py                constants: paths, sensor names, time windows, colours
  data.py                  reading CSV measurements and YAML annotations
  analysis.py              calculations: change scores, before/during/after facts
  charts.py                Plotly figures
model_training/            Task 2: anomaly detection with forecasting models
  task2_starter.py         shared windowing / scoring / threshold pipeline (given)
  models.py                Ridge regression and LSTM forecasters (+ persistence reference)
  evaluate.py              ground truth from annotations, precision/recall/F1, event delays
  plots.py                 detection timeline (sensor + annotation + detections per model)
  task2_OP18.ipynb         step-by-step notebook with all graphs (OP18)
  run_op.py                trains both models on one OP and writes results/<OP>/
  results/<OP>/            MAE, thresholds, detections, metrics.json, timeline plot
data/
  batch_distillation_dataset/   the dataset (see its README)
docs/
  course_material/         task descriptions and lecture PDFs (not tracked in git)
  reports/
    task1/                 Task 1 report (.md, .docx, submitted .pdf) and its figures in images/
```

## Data

`data/batch_distillation_dataset/`: 6 operating points (OP10, OP17, OP18, OP22, OP29, OP31),
each with a normal and an anomalous run (1 Hz) plus annotations. See the dataset README.
