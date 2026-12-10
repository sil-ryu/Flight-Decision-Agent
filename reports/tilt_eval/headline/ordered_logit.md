# Weather transitions conditioned on the current conditions (ordered logit, item 8)

1,845,937 training transitions (15 min) before 2026-02-01 00:00:00. Leave-one-winter-out log-loss of the next category: untilted rows 0.15743, tilted 0.14879; better in 11 of 11 winters -> **adopted**.

## Per held-out winter

| winter | transitions | changes | untilted log-loss | tilted log-loss | better |
|---|---|---|---|---|---|
| 2015-16 | 174969 | 6295 | 0.1607 | 0.15233 | True |
| 2016-17 | 173770 | 6091 | 0.15551 | 0.1472 | True |
| 2017-18 | 173435 | 6405 | 0.162 | 0.15344 | True |
| 2018-19 | 173735 | 6237 | 0.15732 | 0.1481 | True |
| 2019-20 | 174869 | 6326 | 0.16124 | 0.15228 | True |
| 2020-21 | 173562 | 5885 | 0.15215 | 0.14521 | True |
| 2021-22 | 173805 | 6459 | 0.16222 | 0.15266 | True |
| 2022-23 | 173872 | 6374 | 0.16173 | 0.15225 | True |
| 2023-24 | 174946 | 6717 | 0.17065 | 0.16127 | True |
| 2024-25 | 173659 | 5396 | 0.13792 | 0.12988 | True |
| 2025-26 | 105315 | 3481 | 0.14541 | 0.13738 | True |

## Coefficients (all training data)

| feature | beta (per SD) | odds ratio toward worse, per SD |
|---|---|---|
| vis_vs_minimums | -0.3101 | 0.733 |
| ceiling_vs_minimums | -0.665 | 0.514 |
| vis_trend_1h | -0.0694 | 0.933 |
| ceiling_trend_1h | 0.0458 | 1.047 |
| dewpoint_spread_f | -0.6424 | 0.526 |
| wind_kt | -0.0476 | 0.954 |
| rain | 0.0484 | 1.05 |
| snow | 0.0979 | 1.103 |
| freezing | 0.0275 | 1.028 |
| hour_sin | -0.0274 | 0.973 |
| hour_cos | -0.027 | 0.973 |
