# Task 1: Understanding Anomalies in Chemical Processes

Name: Ibrahim Riyaz Ghasia

Dashboard: Sensor Reaction Map (Streamlit)

## Design

### 1. How did you approach/start Task 1? What did you need to understand about the data, and how did that guide your choice of charts and dashboard features?

I first read the dataset README and the YAML annotations. Each operating point (OP) has one anomalous run with several annotated events and one normal run. The 11 sensors have very different units (temperature, pressure, flow), and the runs start at different times.

Because of this I used:
- a line chart over time, with the anomaly interval shaded in red, to see before, during and after the event
- a heatmap of OP vs. sensor, where each value is the change of a sensor during the anomalies divided by its normal fluctuation before them, so sensors with different units can be compared
- an overlay of the normal run of the same OP, aligned by minutes since start

![Figure 1: The dashboard. Heatmap on the left, the selected sensor (OP18, T705) over the whole run on the right.](images/fig1_dashboard_overview.png)

### 2. What did your dashboard make easy to see or compare?

The heatmap shows which sensors react at which OP. For example, at OP18 the column temperatures react strongly while flows and pressures barely change. Clicking a cell shows that sensor over time, with its normal range and the time it needs to recover. The normal run can be shown on the same chart for comparison.

### 3. What alternative chart/dashboard design did you try or consider, and why did you choose your final design?

At the beginning I only created line charts of the sensors. Looking at them, I noticed that only certain sensors at certain operating points react to the anomalies, while many other sensors hardly change. Finding these by scrolling through all the line charts was slow, so I added a heatmap of operating point vs. sensor. It shows at one glance which sensors react and how strongly.

In my first dashboard version, the heatmap was at the top and below it there was an overview of all the charts. Clicking one of the charts opened it in detail on a separate explore page. There was also a sidebar for selecting the operating point, sensor and other settings. This worked, but it was too much on one screen and switching between pages made it hard to keep the overview.

After the feedback from the review, I removed the multi-page layout, the sidebar and the chart overview, and made the heatmap itself interactive. The final design is one simple page: the heatmap on the left, and clicking a cell opens the chart for that operating point and sensor on the right. There the normal run can also be shown for comparison.

I chose this final design because:
- it is simple and easy to read, with everything on one screen
- the heatmap first shows where something happens, and the line chart then shows how it happens (overview first, details on click)
- there is no need to switch pages or change settings in a sidebar, so the overview is never lost

## Findings

### 1. Which event did you investigate using your dashboard? Give the operating point and corresponding event. Use your chart(s) to describe how the selected sensor readings changed before, during, and after the event.

- Operating point: OP18
- Event: nitrogen injection (30 NL/h) below column section C001, 12:05 to 12:12
- Sensor: T711 (temperature in the column)

![Figure 2: OP18, T711 during anomaly 2. Red = anomaly, green = normal range before it, dot = biggest change.](images/fig2_op18_t711_anomaly2.png)

- Before: T711 is stable at about 58.05 °C.
- During: it drops suddenly by about 1.6 °C within one minute. T705, T709 and T712 drop in the same way.
- After: it is back in its normal range about one minute after the event ends.

The nitrogen dilutes the vapour in the column, so the temperatures drop and recover when the injection stops.

### 2. How did the readings compare with a normal run at the same operating point? What does this comparison suggest about whether the readings returned to normal after the event?

![Figure 3: OP18, T711 of the anomalous run (blue) compared with the normal run (grey).](images/fig3_op18_t711_vs_normal.png)

| T711 (mean) | Before | During | After |
| --- | --- | --- | --- |
| Normal run | 58.32 °C | 58.30 °C | 58.33 °C |
| Anomalous run | 58.05 °C | 57.21 °C | 58.03 °C |

The normal run stays flat at the same time, so the drop is caused by the event. The anomalous run is about 0.3 °C lower than the normal run both before and after the event, which is just a difference between the two runs. This suggests the readings returned to normal after the event.

The large dip of the normal run in Figure 3 (about minute 13 to 60) is not related to the anomaly. Between minute 13 and 52 the values fall in a perfectly straight line, which looks like missing data that was filled in rather than a real process change. The normal run is stable again at about 58.3 °C well before anomaly 2.
