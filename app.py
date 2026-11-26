"""Entry point.  Run with:  streamlit run app.py

Task 1: How do sensor readings change when an anomaly occurs?

Pages:
  views/overview.py  all anomalies at a glance
  views/explore.py   one operating point / sensor / anomaly in detail
                     (opened from the overview)
The shared logic lives in core/ (config, data, analysis, charts).
"""
import sys
from pathlib import Path

import streamlit as st

# make the core/ package importable from the pages in views/
sys.path.insert(0, str(Path(__file__).parent))

st.set_page_config(page_title="Distillation Anomaly Explorer", page_icon="⚗️", layout="wide")

st.html("""
<style>
[data-testid="stMainBlockContainer"] {
    padding-top: 2rem !important;
}
</style>
""")

# No page menu: the explore page is a detail page, opened by clicking a heatmap cell
# or an anomaly card on the overview, and it has its own "Back to overview" link.
page = st.navigation([
    st.Page("views/overview.py", title="Overview", icon="🏠", default=True),
    st.Page("views/explore.py", title="Explore an anomaly", icon="🔍"),
], position="hidden")
page.run()
