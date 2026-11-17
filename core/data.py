"""Reading the measurements (CSV) and anomaly annotations (YAML)."""
import pandas as pd
import streamlit as st
import yaml

from .config import ANOMALOUS_RUN, DATA_DIR


# =============================================================================
# Measurements
# =============================================================================
@st.cache_data  # read each file only once
def load_run(op):
    """Sensor readings of the anomalous run of an operating point (one row per second)."""
    df = pd.read_csv(DATA_DIR / op / "measurements" / f"{ANOMALOUS_RUN}.csv")
    df["Time"] = pd.to_datetime(df["Time"], format="%H:%M:%S")
    return df


@st.cache_data
def load_normal(op):
    """Normal run(s) of an operating point as {name: DataFrame} (OP31 has two).

    Each DataFrame gets a 'minutes' column = minutes since the start of that run.
    """
    files = sorted((DATA_DIR / op / "measurements").glob("train_normal_*.csv"))
    runs = {}
    for k, f in enumerate(files, start=1):
        df = pd.read_csv(f)
        time = pd.to_datetime(df["Time"], format="%H:%M:%S")
        df["minutes"] = (time - time.iloc[0]).dt.total_seconds() / 60
        runs["Normal run" if len(files) == 1 else f"Normal run {k}"] = df
    return runs


# =============================================================================
# Annotations
# =============================================================================
def short_label(text):
    """Turn the long perturbation description into a short disturbance type."""
    t = text.lower()
    if "nitrogen" in t:
        return "Nitrogen injection"
    if "air ingress" in t:
        return "Air leaking in"
    if "sample" in t:
        return "Sample taken from reflux"
    if "thermostat" in t or "cooling water" in t:
        return "Cooling water off"
    if "heater" in t:
        return "Heating & setpoints lowered"
    return "Disturbance (no description)"


@st.cache_data
def load_anomalies(op):
    """One row per annotated anomaly: start, end, description and short type.

    Only single events are kept. 'Recurrent' and 'permanent' valve leaks are left
    out: they consist of dozens of tiny intervals or cover the whole run, which
    would hide everything else in the charts.
    The YAML repeats an event once per affected part of the plant, so duplicates
    (same start and end) are dropped.
    """
    path = DATA_DIR / op / "annotations" / f"{ANOMALOUS_RUN}.yaml"
    entries = yaml.safe_load(path.read_text())["anomalies"]

    rows = []
    for event in entries:
        if event.get("hasCategory") in ("recurrent", "permanent"):
            continue
        text = " ".join(str(event.get("Perturbation") or "").split())
        rows.append({
            "start": pd.to_datetime(event["hasBeginning"], format="%H:%M:%S"),
            "end": pd.to_datetime(event["hasEnd"], format="%H:%M:%S"),
            "what happened": text,
            "type": short_label(text),
        })

    return pd.DataFrame(rows).drop_duplicates(["start", "end"]).reset_index(drop=True)


def describe_disturbances(anomalies):
    """All perturbation descriptions of an operating point in one line."""
    texts = [t for t in anomalies["what happened"].unique() if t and t != "None"]
    return " / ".join(texts)
