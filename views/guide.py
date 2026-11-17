"""Page 3 – How to read the charts: short explanation of the heatmap and anomaly charts."""
import streamlit as st

st.title("How to read the charts")


# =============================================================================
# Heatmap
# =============================================================================
st.header("Heatmap: which sensors react?")
st.markdown(
    """
- **Row** = one experiment (operating point + disturbance), **column** = one sensor.
- **Number** = how much the sensor moved during the anomaly, compared with how much it
  normally wiggles in the 10 minutes before.
  *Example: OP31 · FYI702 = 7.1 → the cooling-water flow moved 7× more than usual.*

| Value | Meaning |
|---|---|
| below 1 | no change |
| 2 – 5 | noticeable change |
| 10+ | strong reaction |

The number is relative: a very steady sensor can score high from a small change.
Check the actual size in the anomaly charts.
"""
)


# =============================================================================
# Anomaly charts
# =============================================================================
st.header("Anomaly charts")
st.markdown(
    """
- 🟥 **Red area**: the annotated anomaly.
- 🟩 **Green band**: the normal range, from the 10 minutes before the anomaly.
- 🔴 **Red dot**: the biggest change.

If the line leaves the green band, the sensor reacts. If it comes back, it has recovered.
"""
)


# =============================================================================
# Comparison with normal operation
# =============================================================================
st.header("Compared with normal operation")
st.markdown(
    """
The ⬜ **normal run** (grey) and the 🟦 **anomalous run** (blue) drawn on top of each other,
with the 🟥 **anomalies** in red. Where the blue line does something the grey line never
does (a drop, a jump, strong wiggles), the sensor reacts to the anomaly.

The normal run was recorded separately and can sit at a different level even without an
anomaly (e.g. OP17 · T709: 54 °C normal vs 59 °C in the anomalous run).
"""
)


# =============================================================================
# Key findings
# =============================================================================
st.header("What we see")
st.markdown(
    """
- **Each disturbance affects different sensors**: nitrogen affects the column temperatures,
  reflux sampling affects T709, and cooling water off affects FYI702.
- **Temperatures react most**, because nothing holds them constant.
- **Flows and pressures stay flat**, because controllers keep them constant.
"""
)
