"""Core logic of the dashboard, shared by all pages.

config.py    constants: paths, sensor names, time windows, colours
data.py      reading the CSV measurements and YAML annotations
analysis.py  calculations: how much a sensor changes, recovery, summaries
charts.py    Plotly figures used on the pages
detection.py Task 2: loading model results, metrics for the selected OPs/sensors
layout.py    page header with light/dark button, chart config
"""
