# Weather transitions conditioned on the current conditions (ordered logit, item 8)

1,044,280 training transitions (15 min) before 2021-11-01 00:00:00. Leave-one-winter-out log-loss of the next category: untilted rows 0.15818, tilted 0.14971; better in 6 of 6 winters -> **adopted**.

## Per held-out winter

| winter | transitions | changes | untilted log-loss | tilted log-loss | better |
|---|---|---|---|---|---|
| 2015-16 | 174969 | 6295 | 0.16068 | 0.15227 | True |
| 2016-17 | 173770 | 6091 | 0.15555 | 0.14714 | True |
| 2017-18 | 173435 | 6405 | 0.16207 | 0.15335 | True |
| 2018-19 | 173735 | 6237 | 0.15738 | 0.14812 | True |
| 2019-20 | 174869 | 6326 | 0.16125 | 0.15227 | True |
| 2020-21 | 173502 | 5882 | 0.15212 | 0.14507 | True |

## Coefficients (all training data)

| feature | beta (per SD) | odds ratio toward worse, per SD |
|---|---|---|
| vis_vs_minimums | -0.3224 | 0.724 |
| ceiling_vs_minimums | -0.6382 | 0.528 |
| vis_trend_1h | -0.0679 | 0.934 |
| ceiling_trend_1h | 0.0383 | 1.039 |
| dewpoint_spread_f | -0.6415 | 0.527 |
| wind_kt | -0.0348 | 0.966 |
| rain | 0.0465 | 1.048 |
| snow | 0.0973 | 1.102 |
| freezing | 0.0267 | 1.027 |
| hour_sin | -0.015 | 0.985 |
| hour_cos | -0.0308 | 0.97 |
