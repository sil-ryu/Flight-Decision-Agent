# Weather transitions conditioned on the current conditions (ordered logit, item 8)

870,718 training transitions (15 min) before 2020-11-01 00:00:00. Leave-one-winter-out log-loss of the next category: untilted rows 0.15941, tilted 0.15072; better in 5 of 5 winters -> **adopted**.

## Per held-out winter

| winter | transitions | changes | untilted log-loss | tilted log-loss | better |
|---|---|---|---|---|---|
| 2015-16 | 174969 | 6295 | 0.16068 | 0.15232 | True |
| 2016-17 | 173770 | 6091 | 0.15563 | 0.14727 | True |
| 2017-18 | 173435 | 6405 | 0.16207 | 0.15348 | True |
| 2018-19 | 173735 | 6237 | 0.15737 | 0.14814 | True |
| 2019-20 | 174809 | 6326 | 0.16128 | 0.15235 | True |

## Coefficients (all training data)

| feature | beta (per SD) | odds ratio toward worse, per SD |
|---|---|---|
| vis_vs_minimums | -0.3239 | 0.723 |
| ceiling_vs_minimums | -0.6595 | 0.517 |
| vis_trend_1h | -0.0675 | 0.935 |
| ceiling_trend_1h | 0.0366 | 1.037 |
| dewpoint_spread_f | -0.6508 | 0.522 |
| wind_kt | -0.0372 | 0.963 |
| rain | 0.0435 | 1.044 |
| snow | 0.1009 | 1.106 |
| freezing | 0.0264 | 1.027 |
| hour_sin | -0.0197 | 0.981 |
| hour_cos | -0.0303 | 0.97 |
