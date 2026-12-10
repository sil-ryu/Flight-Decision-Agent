# Weather transitions conditioned on the current conditions (ordered logit, item 8)

1,218,085 training transitions (15 min) before 2022-11-01 00:00:00. Leave-one-winter-out log-loss of the next category: untilted rows 0.15875, tilted 0.15024; better in 7 of 7 winters -> **adopted**.

## Per held-out winter

| winter | transitions | changes | untilted log-loss | tilted log-loss | better |
|---|---|---|---|---|---|
| 2015-16 | 174969 | 6295 | 0.1607 | 0.15239 | True |
| 2016-17 | 173770 | 6091 | 0.15554 | 0.14723 | True |
| 2017-18 | 173435 | 6405 | 0.162 | 0.15346 | True |
| 2018-19 | 173735 | 6237 | 0.15737 | 0.14823 | True |
| 2019-20 | 174869 | 6326 | 0.16132 | 0.15245 | True |
| 2020-21 | 173562 | 5885 | 0.15215 | 0.14524 | True |
| 2021-22 | 173745 | 6456 | 0.16214 | 0.15262 | True |

## Coefficients (all training data)

| feature | beta (per SD) | odds ratio toward worse, per SD |
|---|---|---|
| vis_vs_minimums | -0.3243 | 0.723 |
| ceiling_vs_minimums | -0.6455 | 0.524 |
| vis_trend_1h | -0.0682 | 0.934 |
| ceiling_trend_1h | 0.0391 | 1.04 |
| dewpoint_spread_f | -0.6404 | 0.527 |
| wind_kt | -0.0376 | 0.963 |
| rain | 0.0424 | 1.043 |
| snow | 0.0973 | 1.102 |
| freezing | 0.0261 | 1.026 |
| hour_sin | -0.013 | 0.987 |
| hour_cos | -0.0251 | 0.975 |
