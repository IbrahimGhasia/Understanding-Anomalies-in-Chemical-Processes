"""Constants used across the dashboard."""
from pathlib import Path

import pandas as pd


# =============================================================================
# Paths
# =============================================================================
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "batch_distillation_dataset"
RESULTS_DIR = ROOT / "results"  # written by model_training/run_op.py
ANOMALOUS_RUN = "test_anormal_experiment_001"  # file stem of the anomalous run in every OP

OPERATING_POINTS = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())


# =============================================================================
# Sensors (the 11 sensors used in this project, see dataset README)
# =============================================================================
SENSORS = {
    "FT703": "Top product flow",
    "FT704": "Reflux flow",
    "FYI702": "Cooling-water flow",
    "PDI701": "Pressure difference along column",
    "PDI702": "Pressure difference at buffer vessel",
    "PY23": "Pressure in top vessel",
    "T703": "Reboiler temperature",
    "T705": "Temperature top of column",
    "T709": "Temperature below section C001",
    "T711": "Temperature between C001 and C002",
    "T712": "Temperature between C002 and C003",
}
SENSOR_LIST = list(SENSORS)

# Sensor where the anomalies are most clearly visible for each operating point
DEFAULT_SENSOR = {
    "OP10": "T705",
    "OP17": "T709",
    "OP18": "T711",
    "OP22": "T709",
    "OP29": "T711",
    "OP31": "FYI702",
}


# =============================================================================
# Time windows
# =============================================================================
BEFORE = pd.Timedelta(minutes=10)  # reference window before an anomaly = "normal"
AFTER = pd.Timedelta(minutes=15)   # how long after an anomaly we look for recovery
MARGIN = pd.Timedelta(minutes=15)  # padding around an anomaly in the detail chart


# =============================================================================
# Thresholds for the text labels
# =============================================================================
SUDDEN_MINUTES = 2      # biggest change within 2 min of the start -> "sudden"
FLUCTUATION_RATIO = 1.5  # std during > 1.5x std before -> "stronger fluctuation"
HEATMAP_MAX = 10        # colour scale cap: 10x normal fluctuation = "very strong"


# =============================================================================
# Colours
# =============================================================================
LINE_COLOR = "#0072B2"   # sensor reading
ANOMALY_COLOR = "red"    # annotated anomaly interval
NORMAL_COLOR = "green"   # normal range before the anomaly

# normal run in the "compare with normal operation" chart
NORMAL_RUN_COLOR = "#9E9E9E"  # grey

# Task 2 detection view (blue/orange stay distinguishable for colour-blind readers)
CORRECT_COLOR = "#2a78d6"  # alarm inside an annotated event
FALSE_COLOR = "#eb6834"    # alarm outside every annotated event
# the two models (not blue/orange: those mean correct/false alarm)
MODEL_COLORS = {"Ridge": "#199e70", "LSTM": "#9085e9"}
EVENT_FILL = "rgba(214, 39, 40, 0.15)"  # annotated event, shaded behind the charts
