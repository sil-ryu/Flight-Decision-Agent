# Weather transitions conditioned on the current conditions (ordered logit, item 8)

1,566,903 training transitions (15 min) before 2024-11-01 00:00:00. Leave-one-winter-out log-loss of the next category: untilted rows 0.16040, tilted 0.15163; better in 9 of 9 winters -> **adopted**.

## Per held-out winter

| winter | transitions | changes | untilted log-loss | tilted log-loss | better |
|---|---|---|---|---|---|
| 2015-16 | 174969 | 6295 | 0.16068 | 0.15227 | True |
| 2016-17 | 173770 | 6091 | 0.15555 | 0.1472 | True |
| 2017-18 | 173435 | 6405 | 0.16202 | 0.15345 | True |
| 2018-19 | 173735 | 6237 | 0.15734 | 0.14809 | True |
| 2019-20 | 174869 | 6326 | 0.16121 | 0.15222 | True |
| 2020-21 | 173562 | 5885 | 0.15214 | 0.14519 | True |
| 2021-22 | 173805 | 6459 | 0.16228 | 0.1527 | True |
| 2022-23 | 173872 | 6374 | 0.16168 | 0.15219 | True |
| 2023-24 | 174886 | 6717 | 0.17065 | 0.16125 | True |

## Coefficients (all training data)

| feature | beta (per SD) | odds ratio toward worse, per SD |
|---|---|---|
| vis_vs_minimums | -0.3182 | 0.727 |
| ceiling_vs_minimums | -0.668 | 0.513 |
| vis_trend_1h | -0.0674 | 0.935 |
| ceiling_trend_1h | 0.0474 | 1.049 |
| dewpoint_spread_f | -0.6421 | 0.526 |
| wind_kt | -0.043 | 0.958 |
| rain | 0.0455 | 1.047 |
| snow | 0.094 | 1.099 |
| freezing | 0.0257 | 1.026 |
| hour_sin | -0.0216 | 0.979 |
| hour_cos | -0.0243 | 0.976 |
