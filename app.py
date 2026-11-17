"""Entry point.  Run with:  streamlit run app.py

Task 1: How do sensor readings change when an anomaly occurs?

Pages (chosen in the sidebar):
  views/overview.py  all anomalies at a glance
  views/explore.py   one operating point / sensor / anomaly in detail
The shared logic lives in core/ (config, data, analysis, charts).
"""
import sys
from pathlib import Path

import streamlit as st

# make the core/ package importable from the pages in views/
sys.path.insert(0, str(Path(__file__).parent))

st.set_page_config(page_title="Anomalies in Batch Distillation", page_icon="⚗️", layout="wide")

st.html("""
<style>
[data-testid="stMainBlockContainer"] {
    padding-top: 2rem !important;
}
</style>
""")

page = st.navigation([
    st.Page("views/overview.py", title="Overview", icon="🏠", default=True),
    st.Page("views/explore.py", title="Explore an anomaly", icon="🔍"),
    st.Page("views/guide.py", title="How to read the charts", icon="📖"),
])
page.run()
