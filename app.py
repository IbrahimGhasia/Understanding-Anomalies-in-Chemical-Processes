"""Understanding anomalies in chemical processes – dashboard.  Run with:  streamlit run app.py

One page with two sections:
  Sensor Reaction Map  (Task 1)  views/reaction_map.py   how do sensors change during an anomaly?
  Detecting anomalies  (Task 2)  views/detection.py      which events do the forecasting models detect, and when?
"""
import streamlit as st

from views import detection, reaction_map

st.set_page_config(
    page_title="Distillation Anomaly Explorer", page_icon="⚗️",
    layout="wide", initial_sidebar_state="collapsed",
)
st.html("""
<style>
[data-testid="stMainBlockContainer"] { padding-top: 1.5rem !important; padding-bottom: 1rem !important; }
[data-testid="stHeader"] { display: none; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none; }
/* hand cursor over the heatmap cells, so they look clickable */
.st-key-heatmap .nsewdrag, .st-key-det_heatmap .nsewdrag, .st-key-alarm_bars .nsewdrag { cursor: pointer !important; }
/* smaller metric values, so several facts fit next to each other */
[data-testid="stMetricValue"] { font-size: 1.6rem; }
/* theme button in the top right corner */
.st-key-theme_button { display: flex; justify-content: flex-end; }
</style>
""")

reaction_map.render()
st.divider()
detection.render()
