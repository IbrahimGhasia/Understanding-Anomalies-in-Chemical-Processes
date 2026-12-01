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

## Structure

```text
app.py               the one-page dashboard: heatmap (left) + detail of the clicked cell (right)
core/
  config.py          constants: paths, sensor names, time windows, colours
  data.py            reading CSV measurements and YAML annotations
  analysis.py        calculations: change scores, before/during/after facts
  charts.py          Plotly figures
```

## Data

`batch_distillation_dataset/`: 6 operating points (OP10, OP17, OP18, OP22, OP29, OP31),
each with a normal and an anomalous run (1 Hz) plus annotations. See the dataset README.
