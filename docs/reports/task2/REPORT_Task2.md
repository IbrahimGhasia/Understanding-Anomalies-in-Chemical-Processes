# Task 2: Detecting Anomalies in Chemical Processes

Name: Ibrahim Riyaz Ghasia

Dashboard: Distillation Anomaly Explorer, section "Detecting anomalies" (Streamlit)

## Design

### 1. Which two (or more) forecasting models did you choose, and why? List the hyperparameters for each model and briefly explain how you used the shared pipeline code that was provided.

I chose two very different models, to see if a complex model is really better than a simple one:
- Ridge regression: a simple linear model. It trains in under a second and works well with little data.
- LSTM: a neural network that reads the history step by step, so it can also learn non-linear patterns.

There is little training data (60 to 423 windows per operating point). I also tested Random Forest and a TCN, but neither beat Ridge, so I kept these two.

Both models see the readings relative to the last reading, not the absolute values. The anomalous run often has a different level than the normal run, and this would cause false alarms.

Table 1: Hyperparameters

| Ridge regression | LSTM |
| --- | --- |
| Input: 10 s averages of the history (198 values) | Input: 180 x 11 readings |
| Alpha: tested 0.1 to 100,000. Chosen: 1000 (OP10, OP17), 100 (other OPs) | 1 layer, 64 hidden units, dropout 0.2 |
|  | Adam, learning rate 0.001, weight decay 0.0001, batch size 32 |
|  | Loss: MAE. Early stopping (patience 25, max. 300 epochs): 47 to 84 epochs |

Alpha and the number of epochs were chosen on the last 20 % of the training windows. Then each model was trained again on all training windows.

How I used the shared pipeline:
- Not changed: loading, scaling, windows (180 s history, 30 s forecast, 30 s step), train/test split, scoring and the 99.9 % threshold.
- My part: the two models, the evaluation and the dashboard.
- My addition: an adjusted threshold. Some normal runs are very short (OP17 has only 15 test windows), so their thresholds were too low. I raised thresholds that were below the median of all operating points to this median. It uses only normal runs.

### 2. What other way of showing the results did you consider, and why did you choose your final design?

- First version: a timeline with one row of dots per model. With all operating points it was too cluttered.
- Pie chart: it cannot show 6 operating points and 11 sensors at once.
- Separate detection page: I removed it, so everything is on one page.

![Figure 1: The detection section of the dashboard. Left: F1 heatmap (Ridge). Right: the selected operating point (OP18) with its alarms.](images/fig1_detection_section.png)

My final design is a heatmap with a detail view:
- The heatmap shows the F1 score per operating point and sensor, so good and bad results are visible at one glance.
- A click opens the sensor line. Correct alarms are blue, false alarms are orange and the annotated events are red.
- The alarms of both models are below the line on the same time axis, so they are easy to compare.
- It works like my Task 1 section: overview first, details on click.

### 3. List the metrics you used to evaluate forecast accuracy and detection performance, and briefly explain why you chose them.

Forecast accuracy (normal test windows):
- MAE per sensor: the average error in the unit of the sensor. Easy to understand.
- MAE compared with "nothing changes": the MAE divided by the error of simply repeating the last reading. Below 1 is better. It makes sensors with different units comparable.
- RMSE: punishes large errors more. It is shown in the dashboard table.

Detection performance (anomalous runs, per 30 s segment):
- Precision: how many alarms are correct.
- Recall: how much of the anomaly time is flagged.
- F1: combines precision and recall in one number.
- Events found: how many events have at least one alarm. This matters most in practice.
- First detection: the time from the start of an event to the first alarm.

I did not use accuracy. At OP18 a model that never raises an alarm would already reach 85 %.

## Findings

### 1. Report the forecast accuracy and detection metrics for both models in a table covering all operating points.

Table 2: Forecast error (MAE), Ridge / LSTM. The better value is bold.

| Sensor | OP10 | OP17 | OP18 | OP22 | OP29 | OP31 |
| --- | --- | --- | --- | --- | --- | --- |
| FT703 | **0.010** / 0.011 | 0.031 / **0.028** | 0.023 / 0.023 | **0.031** / 0.044 | 0.005 / 0.005 | 0.004 / 0.004 |
| FT704 | **0.012** / 0.013 | **0.090** / 0.102 | 0.041 / **0.039** | 0.032 / **0.025** | **0.007** / 0.008 | 0.006 / 0.006 |
| FYI702 | **0.408** / 0.413 | 0.280 / **0.275** | 0.344 / **0.335** | 0.403 / **0.389** | 0.389 / **0.361** | 0.347 / 0.347 |
| PDI701 | **0.038** / 0.039 | 0.059 / 0.059 | 0.041 / 0.041 | 0.042 / 0.042 | **0.053** / 0.061 | **0.049** / 0.053 |
| PDI702 | 0.079 / **0.076** | **0.142** / 0.224 | **0.172** / 0.201 | 0.145 / **0.144** | **0.141** / 0.147 | **0.099** / 0.101 |
| PY23 | **0.652** / 0.698 | 0.412 / **0.375** | 1.885 / **1.069** | **0.458** / 0.463 | **0.931** / 0.973 | **0.645** / 0.682 |
| T703 (°C) | **0.049** / 0.057 | 0.020 / 0.020 | **0.021** / 0.022 | **0.017** / 0.018 | **0.033** / 0.042 | **0.025** / 0.032 |
| T705 (°C) | 0.115 / **0.105** | 0.020 / 0.020 | 0.085 / **0.079** | 0.018 / 0.018 | **0.024** / 0.025 | 0.116 / **0.093** |
| T709 (°C) | **0.056** / 0.063 | **0.042** / 0.049 | **0.068** / 0.091 | **0.022** / 0.025 | **0.053** / 0.064 | **0.048** / 0.058 |
| T711 (°C) | 0.097 / **0.087** | **0.011** / 0.012 | 0.052 / **0.050** | 0.016 / 0.016 | **0.082** / 0.097 | **0.066** / 0.067 |
| T712 (°C) | 0.108 / **0.104** | 0.013 / 0.013 | 0.051 / **0.047** | 0.013 / 0.013 | **0.030** / 0.032 | **0.060** / 0.068 |
| Compared with "nothing changes" | 0.94 / 0.94 | 0.93 / 0.99 | 0.95 / 0.91 | 0.88 / 0.90 | 0.80 / 0.87 | 0.88 / 0.92 |

![Figure 2: Forecast error per sensor, mean over all operating points. Left of the dashed line = better than "nothing changes".](images/fig2_forecast_quality.png)

How to read Figure 2: the dashed line is the error of the simple guess "nothing changes". The further left a symbol is, the better the forecast.
- Both models are better than this guess: on average 0.89 for Ridge and 0.92 for the LSTM.
- Ridge has the smaller error for 7 of 11 sensors. The LSTM is better for FT704, FYI702, PY23 and T705.
- T705, T711 and T712 are not better than the guess. Here the models add nothing to simply repeating the last reading.
- The same three sensors also have the lowest F1 scores in the heatmap (Figure 1). So the chart tells the user which sensors help little with detection.
- Ridge is better or equal on average at every operating point except OP18 (last row of Table 2).

Table 3: Detection with the adjusted threshold (default in the dashboard)

| OP | Model | Precision | Recall | F1 | Events found | False alarms | First detection |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OP10 | Ridge | 0.00 | 0.00 | 0.00 | 0 of 1 | 3 | - |
| OP10 | LSTM | 0.00 | 0.00 | 0.00 | 0 of 1 | 6 | - |
| OP17 | Ridge | 0.48 | 0.67 | 0.56 | 4 of 4 | 71 | 22 s |
| OP17 | LSTM | 0.40 | 0.47 | 0.43 | 4 of 4 | 69 | 29 s |
| OP18 | Ridge | 0.40 | 0.14 | 0.21 | 3 of 3 | 9 | 112 s |
| OP18 | LSTM | 0.23 | 0.21 | 0.22 | 3 of 3 | 30 | 72 s |
| OP22 | Ridge | 0.49 | 0.89 | 0.63 | 3 of 3 | 35 | 46 s |
| OP22 | LSTM | 0.34 | 0.65 | 0.44 | 3 of 3 | 47 | 26 s |
| OP29 | Ridge | 0.71 | 0.90 | 0.79 | 6 of 7 | 59 | 21 s |
| OP29 | LSTM | 0.72 | 0.90 | 0.80 | 6 of 7 | 56 | 21 s |
| OP31 | Ridge | 0.69 | 0.68 | 0.68 | 2 of 2 | 17 | 16 s |
| OP31 | LSTM | 0.57 | 0.41 | 0.48 | 2 of 2 | 17 | 16 s |
| **All** | **Ridge** | **0.60** | **0.67** | **0.63** | **18 of 20** | **194** | **40 s** |
| **All** | **LSTM** | **0.52** | **0.57** | **0.55** | **18 of 20** | **225** | **32 s** |

Table 4: Detection with the original 99.9 % threshold

| OP | Ridge F1 | Ridge events | Ridge false alarms | LSTM F1 | LSTM events | LSTM false alarms |
| --- | --- | --- | --- | --- | --- | --- |
| OP10 | 0.00 | 0 of 1 | 9 | 0.05 | 1 of 1 | 7 |
| OP17 | 0.44 | 4 of 4 | 242 | 0.45 | 4 of 4 | 238 |
| OP18 | 0.21 | 3 of 3 | 9 | 0.22 | 3 of 3 | 30 |
| OP22 | 0.29 | 3 of 3 | 161 | 0.28 | 3 of 3 | 178 |
| OP29 | 0.79 | 6 of 7 | 63 | 0.80 | 6 of 7 | 62 |
| OP31 | 0.57 | 2 of 2 | 39 | 0.36 | 2 of 2 | 61 |
| **All** | **0.50** | **18 of 20** | **523** | **0.48** | **19 of 20** | **576** |

![Figure 3: Correct and false alarms of Ridge at every operating point.](images/fig3_alarms_all_ops.png)

- Ridge is better overall: F1 0.63 against 0.55, and fewer false alarms (194 against 225).
- Both models find 18 of 20 events. They miss the same two: the event at OP10 and a 10 s event at OP29, which is too short for the 30 s segments.
- The LSTM is a little faster on average (32 s against 40 s).
- The adjusted threshold reduces false alarms by more than 60 %. The price is a lower recall, and the LSTM misses one more event.
- Many false alarms have a reason. At OP29, over 85 % come within 15 minutes after an event, probably because the process is still recovering. At OP22, all of them fall into a valve leak that I did not count as an event.
- I chose the adjusted threshold after seeing the many false alarms, so it should be confirmed on new data.

### 2. Choose one or two operating points, and use your metrics and a dashboard chart to show which events each model detected or missed. Report whether detections were early or late, or falsely detected.

I chose OP18, where all events are found, and OP10, where the event is missed. All events are nitrogen injections.

OP18: all 3 events detected by both models

![Figure 4: OP18, whole run. Red = annotated events, blue = correct alarm, orange = false alarm. R and L mark the first alarm of Ridge and LSTM.](images/fig4_op18_both_models.png)

Table 5: First alarm after the start of each event at OP18

| Event | Ridge | LSTM | Result |
| --- | --- | --- | --- |
| 1 (11:28 to 11:36, 50 NL/h) | 44 s, by T709 | 44 s, by T709 | Early, same time |
| 2 (12:05 to 12:12, 30 NL/h) | 254 s, by T709 | 134 s, by PY23 | Late, LSTM 120 s earlier |
| 3 (12:24 to 12:30, 30 NL/h) | 38 s, by T709 | 38 s, by T709 | Early, same time |

- Early or late: events 1 and 3 are found in under 45 s. Event 2 is found late, Ridge needs more than half of the event.
- Same times: both models check the same 30 s segments. An equal time means that both flagged the same segment.
- Low recall (0.14 and 0.21): the models react to changes. When the temperature stays low, the forecast is correct again and the alarm stops.
- False alarms: Ridge 9, LSTM 30. Most LSTM false alarms come from PY23 (17) and FT704 (10).
- All 9 false alarms of Ridge are inside a second annotation, a leaking sample valve. I did not count it as an event, so these alarms may be real disturbances.

![Figure 5: OP18, event 2. The LSTM raises its first alarm 120 s earlier than Ridge.](images/fig5_op18_anomaly2.png)

OP10: the only event is missed by both models

![Figure 6: OP10, whole run. Both models miss the only event. The coloured parts of the line are the false alarms of the LSTM.](images/fig6_op10_missed.png)

- Event: nitrogen injection from 16:20 to 16:38.
- Both models raise no alarm during the event. Ridge has 3 false alarms, the LSTM 6, all outside the event.
- Reason 1: the injection is very weak (5 NL/h, compared with 30 to 50 NL/h at OP18), so the sensors change very little. T705 and T712 fall by only about 0.25 °C.
- Reason 2: the thresholds are high, because the normal run itself has large temperature changes. Example T712 with Ridge: the largest error in the event is 0.17 °C, the threshold is 1.44 °C.
- With the original threshold, the LSTM raises one alarm after 26 s (PY23). This is only 1 of 34 segments, so it could also be by chance.

Conclusion: both models find strong and sudden events, usually in under a minute. Weak events are missed. Ridge gives fewer false alarms, the LSTM is sometimes faster.
