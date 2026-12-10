# Below-minimums hazard model (Week 11)

Training data before 2023-11-01 00:00:00: 18,969 15-minute intervals from 2,145 below-minimums spells; 11.3% of intervals end the spell. Cross-validation groups: 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022.

## Held-out log-loss per 15-minute interval (lower is better)

| model | log-loss |
|---|---|
| markov | 0.35253 |
| age | 0.34866 |
| covariates (airport L2 1) | 0.33344 |
| covariates (airport L2 10) | 0.33334 |
| covariates (airport L2 100) | 0.33349 |
| covariates (airport L2 10000) | 0.33546 |

Covariate model (airport L2 10) better than age only in 8 of 8 held-out groups -> **adopted**.

## P(landable within 30 / 60 / 90 min), held-out

| within | n | observed | markov predicted | markov Brier | age only predicted | age only Brier | covariates predicted | covariates Brier |
|---|---|---|---|---|---|---|---|---|
| 30 min | 18963 | 0.205 | 0.214 | 0.163 | 0.209 | 0.1613 | 0.209 | 0.1538 |
| 60 min | 18951 | 0.354 | 0.382 | 0.2299 | 0.361 | 0.2264 | 0.355 | 0.2157 |
| 90 min | 18941 | 0.468 | 0.514 | 0.2516 | 0.473 | 0.2469 | 0.463 | 0.2386 |

## Reliability of the covariate model's P(landable within 60 min), held-out quintiles

| quintile | n | predicted | observed |
|---|---|---|---|
| 1 | 3790 | 0.155 | 0.212 |
| 2 | 3790 | 0.256 | 0.282 |
| 3 | 3791 | 0.344 | 0.329 |
| 4 | 3789 | 0.425 | 0.398 |
| 5 | 3791 | 0.595 | 0.548 |

## Coefficients (final fit on all training rows)

| term | coef | odds ratio | 15-min hazard at mean conditions |
|---|---|---|---|
| age <1 h (intercept) | -2.053 | - | 0.114 |
| age 1-2 h (intercept) | -2.284 | - | 0.092 |
| age 2-4 h (intercept) | -2.346 | - | 0.087 |
| age >=4 h (intercept) | -2.422 | - | 0.081 |
| vis_vs_minimums (per SD = 0.39) | 0.32 | 1.38 | - |
| ceiling_vs_minimums (per SD = 0.62) | 0.41 | 1.51 | - |
| vis_trend_1h (per SD = 0.87) | 0.12 | 1.13 | - |
| ceiling_trend_1h (per SD = 0.67) | -0.031 | 0.97 | - |
| dewpoint_spread_f (per SD = 1.24) | 0.054 | 1.06 | - |
| wind_kt (per SD = 6.32) | -0.046 | 0.95 | - |
| rain (per SD = 0.40) | 0.094 | 1.1 | - |
| snow (per SD = 0.36) | -0.058 | 0.94 | - |
| freezing (per SD = 0.12) | 0.067 | 1.07 | - |
| hour_sin (per SD = 0.70) | -0.028 | 0.97 | - |
| hour_cos (per SD = 0.70) | 0.044 | 1.04 | - |
| taf_lifts_within_1h (per SD = 0.48) | 0.276 | 1.32 | - |
| taf_missing (per SD = 1.00) | 0.0 | 1.0 | - |

Airport effects (log-odds, shrunk toward 0): KBOS +0.05, KJFK -0.30, KLGA -0.14, KEWR -0.07, KHPN -0.17, KISP +0.18, KBDL -0.16, KPVD +0.11, KORH +0.09, KACK +0.64, KMHT -0.05, KALB -0.18
