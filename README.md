# Understanding Anomalies in Chemical Processes

**Distillation Anomaly Explorer**: a Streamlit dashboard for the Visualization & AI master project (VIA group, RPTU).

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
app.py               entry point: page setup + sidebar navigation
core/
  config.py          constants: paths, sensor names, time windows, colours
  data.py            reading CSV measurements and YAML annotations
  analysis.py        calculations: change scores, before/during/after facts
  charts.py          Plotly figures
  navigation.py      moving between pages (selection in the URL, back button)
views/
  overview.py        page 1: key numbers, heatmap, one small chart per anomaly
  explore.py         page 2: one operating point / sensor / anomaly in detail
```

## Data

`batch_distillation_dataset/`: 6 operating points (OP10, OP17, OP18, OP22, OP29, OP31),
each with a normal and an anomalous run (1 Hz) plus annotations. See the dataset README.
