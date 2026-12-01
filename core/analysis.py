"""Calculations: how does a sensor change during an anomaly?

Idea: the 10 minutes before an anomaly are taken as "normal". Every change is
measured against that normal level and its normal fluctuation (std).
"""
import pandas as pd
import streamlit as st

from .config import AFTER, BEFORE, FLUCTUATION_RATIO, SENSOR_LIST, SUDDEN_MINUTES
from .data import load_anomalies, load_normal, load_run


# =============================================================================
# Which sensors react? (used by the heatmap)
# =============================================================================
def shift_scores(df, start, end):
    """Per sensor: shift of the mean during the anomaly, in units of the
    normal fluctuation (std) of the 10 minutes before it."""
    before = df[df["Time"].between(start - BEFORE, start)][SENSOR_LIST]
    during = df[df["Time"].between(start, end)][SENSOR_LIST]
    std = before.std()
    return (during.mean() - before.mean()).abs() / std.where(std > 0)


@st.cache_data
def change_score(op):
    """shift_scores averaged over all anomalies of one operating point."""
    df = load_run(op)
    scores = [shift_scores(df, a["start"], a["end"]) for _, a in load_anomalies(op).iterrows()]
    return pd.concat(scores, axis=1).mean(axis=1)


@st.cache_data
def change_score_table(ops):
    """Rows = operating points, columns = sensors, values = change_score."""
    return pd.DataFrame({op: change_score(op) for op in ops}).T.round(1)


# =============================================================================
# How does one sensor behave around one anomaly?
# =============================================================================
def event_facts(df, start, end, sensor):
    """Key facts about one sensor before, during and after one anomaly."""
    before = df[df["Time"].between(start - BEFORE, start)][sensor]
    during = df[df["Time"].between(start, end)]
    after = df[df["Time"].between(end, end + AFTER)]

    # normal level and range (mean ± 2 std) before the anomaly
    mean, std = before.mean(), before.std()
    low, high = mean - 2 * std, mean + 2 * std

    # biggest deviation from the normal level during the anomaly
    peak_idx = (during[sensor] - mean).abs().idxmax()
    peak_value = df.at[peak_idx, sensor]
    peak_time = df.at[peak_idx, "Time"]

    # recovery: first moment after the end where the 1-minute average is back in range
    smooth = after.set_index("Time")[sensor].rolling("60s").mean()
    back = smooth[smooth.between(low, high)]
    recovered_at = None if back.empty else back.index[0]

    return {
        "mean": mean,
        "std": std,
        "low": low,
        "high": high,
        "peak_value": peak_value,
        "peak_time": peak_time,
        "peak_change": peak_value - mean,
        "peak_ratio": abs(peak_value - mean) / std,
        "minutes_to_peak": (peak_time - start).total_seconds() / 60,
        "fluctuation": during[sensor].std() / std,
        "recovered_at": recovered_at,
        "recovery_min": None if recovered_at is None else (recovered_at - end).total_seconds() / 60,
    }


def describe(facts):
    """Short text labels for the facts."""
    recovered = facts["recovered_at"] is not None and not pd.isna(facts["recovered_at"])
    return {
        "direction": "▲" if facts["peak_change"] > 0 else "▼",
        "speed": "sudden" if facts["minutes_to_peak"] < SUDDEN_MINUTES else "gradual",
        "fluctuation": (
            "stronger than before" if facts["fluctuation"] > FLUCTUATION_RATIO else "similar to before"
        ),
        "recovered": recovered,
        "recovery": (
            f"back to normal {facts['recovery_min']:.0f} min after end"
            if recovered else "not back within 15 min"
        ),
    }


# =============================================================================
# How the key facts are calculated (hover text next to them)
# =============================================================================
def explain(facts, sensor, start, end):
    """Hover text per key fact: the method in general, then the numbers for this anomaly."""
    ref = f"{start - BEFORE:%H:%M}–{start:%H:%M}"  # reference window before the anomaly
    f = facts
    n = lambda x: f"{x:.4g}"
    return {
        "peak": (
            f"**Normal level** = average of {sensor} in the {BEFORE.seconds // 60} minutes before "
            f"the anomaly ({ref}): **{n(f['mean'])}**.\n\n"
            f"**Biggest change** = the reading during the anomaly that is farthest from that level: "
            f"{n(f['peak_value'])} at {f['peak_time']:%H:%M:%S}, so "
            f"{n(f['peak_value'])} − {n(f['mean'])} = **{f['peak_change']:+.3g}**.\n\n"
            f"**× normal fluctuation** = that change divided by the standard deviation of the "
            f"same {BEFORE.seconds // 60} minutes ({n(f['std'])}): "
            f"{abs(f['peak_change']):.3g} ÷ {n(f['std'])} ≈ **{f['peak_ratio']:.0f}×**."
        ),
        "time": (
            f"Time from the **start of the anomaly** ({start:%H:%M:%S}) to the **biggest change** "
            f"({f['peak_time']:%H:%M:%S}) = **{f['minutes_to_peak']:.1f} min**.\n\n"
            f"Under {SUDDEN_MINUTES} min counts as **sudden**, otherwise **gradual**."
        ),
        "fluctuation": (
            f"How much {sensor} wiggles **during** the anomaly compared with **before** it: "
            f"standard deviation during ({start:%H:%M}–{end:%H:%M}) ÷ standard deviation in "
            f"the {BEFORE.seconds // 60} minutes before ({ref}) = **{f['fluctuation']:.1f}×**.\n\n"
            f"Above {FLUCTUATION_RATIO}× counts as **stronger than before**."
        ),
        "recovery": (
            f"**Normal range** = normal level ± 2 standard deviations of the "
            f"{BEFORE.seconds // 60} minutes before: {n(f['low'])} to {n(f['high'])} "
            f"(the green band in the chart).\n\n"
            f"After the anomaly ends ({end:%H:%M}), the readings are smoothed with a 1-minute "
            f"moving average. The first moment that average is inside the normal range counts as "
            f"**back to normal**. Only the {AFTER.seconds // 60} minutes after the end are checked.\n\n"
            + (
                f"Here: **{f['recovered_at']:%H:%M:%S}**, {f['recovery_min']:.0f} min after the end."
                if describe(f)["recovered"] else
                "Here: the average did not return to the normal range within that time."
            )
        ),
    }


# =============================================================================
# Compare with normal operation
# =============================================================================
def minutes_since_start(df, time):
    """Convert a time of day into minutes since the start of the anomalous run."""
    return (time - df["Time"].iloc[0]).total_seconds() / 60


def runs_for_comparison(op):
    """Anomalous run + normal run(s), all with a 'minutes' column so they can be overlaid.

    Runs start at different clock times, so they are aligned by minutes since start.
    """
    df = load_run(op).copy()
    df["minutes"] = (df["Time"] - df["Time"].iloc[0]).dt.total_seconds() / 60
    return {**load_normal(op), "Anomalous run": df}
