# Weather transitions conditioned on the current conditions (ordered logit, item 8)

1,391,957 training transitions (15 min) before 2023-11-01 00:00:00. Leave-one-winter-out log-loss of the next category: untilted rows 0.15912, tilted 0.15047; better in 8 of 8 winters -> **adopted**.

## Per held-out winter

| winter | transitions | changes | untilted log-loss | tilted log-loss | better |
|---|---|---|---|---|---|
| 2015-16 | 174969 | 6295 | 0.16069 | 0.15233 | True |
| 2016-17 | 173770 | 6091 | 0.15555 | 0.14725 | True |
| 2017-18 | 173435 | 6405 | 0.162 | 0.15346 | True |
| 2018-19 | 173735 | 6237 | 0.15735 | 0.14813 | True |
| 2019-20 | 174869 | 6326 | 0.16125 | 0.15232 | True |
| 2020-21 | 173562 | 5885 | 0.15215 | 0.14523 | True |
| 2021-22 | 173805 | 6459 | 0.16225 | 0.15271 | True |
| 2022-23 | 173812 | 6371 | 0.1617 | 0.15227 | True |

## Coefficients (all training data)

| feature | beta (per SD) | odds ratio toward worse, per SD |
|---|---|---|
| vis_vs_minimums | -0.3168 | 0.728 |
| ceiling_vs_minimums | -0.6552 | 0.519 |
| vis_trend_1h | -0.0667 | 0.936 |
| ceiling_trend_1h | 0.0419 | 1.043 |
| dewpoint_spread_f | -0.6405 | 0.527 |
| wind_kt | -0.0375 | 0.963 |
| rain | 0.0474 | 1.049 |
| snow | 0.0977 | 1.103 |
| freezing | 0.0269 | 1.027 |
| hour_sin | -0.0195 | 0.981 |
| hour_cos | -0.0247 | 0.976 |
