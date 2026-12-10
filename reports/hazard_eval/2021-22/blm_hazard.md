# Below-minimums hazard model (Week 11)

Training data before 2021-11-01 00:00:00: 14,227 15-minute intervals from 1,578 below-minimums spells; 11.1% of intervals end the spell. Cross-validation groups: 2015, 2016, 2017, 2018, 2019, 2020.

## Held-out log-loss per 15-minute interval (lower is better)

| model | log-loss |
|---|---|
| markov | 0.34828 |
| age | 0.34485 |
| covariates (airport L2 1) | 0.32993 |
| covariates (airport L2 10) | 0.32986 |
| covariates (airport L2 100) | 0.33027 |
| covariates (airport L2 10000) | 0.33172 |

Covariate model (airport L2 10) better than age only in 6 of 6 held-out groups -> **adopted**.

## P(landable within 30 / 60 / 90 min), held-out

| within | n | observed | markov predicted | markov Brier | age only predicted | age only Brier | covariates predicted | covariates Brier |
|---|---|---|---|---|---|---|---|---|
| 30 min | 14223 | 0.202 | 0.21 | 0.1614 | 0.206 | 0.1599 | 0.205 | 0.1525 |
| 60 min | 14215 | 0.35 | 0.376 | 0.2288 | 0.357 | 0.2257 | 0.352 | 0.215 |
| 90 min | 14207 | 0.464 | 0.507 | 0.2515 | 0.47 | 0.2473 | 0.461 | 0.2391 |

## Reliability of the covariate model's P(landable within 60 min), held-out quintiles

| quintile | n | predicted | observed |
|---|---|---|---|
| 1 | 2843 | 0.154 | 0.216 |
| 2 | 2843 | 0.252 | 0.272 |
| 3 | 2843 | 0.339 | 0.323 |
| 4 | 2843 | 0.423 | 0.403 |
| 5 | 2843 | 0.593 | 0.535 |

## Coefficients (final fit on all training rows)

| term | coef | odds ratio | 15-min hazard at mean conditions |
|---|---|---|---|
| age <1 h (intercept) | -2.11 | - | 0.108 |
| age 1-2 h (intercept) | -2.285 | - | 0.092 |
| age 2-4 h (intercept) | -2.299 | - | 0.091 |
| age >=4 h (intercept) | -2.408 | - | 0.083 |
| vis_vs_minimums (per SD = 0.40) | 0.307 | 1.36 | - |
| ceiling_vs_minimums (per SD = 0.63) | 0.407 | 1.5 | - |
| vis_trend_1h (per SD = 0.86) | 0.1 | 1.1 | - |
| ceiling_trend_1h (per SD = 0.67) | -0.032 | 0.97 | - |
| dewpoint_spread_f (per SD = 1.25) | 0.053 | 1.05 | - |
| wind_kt (per SD = 6.47) | -0.059 | 0.94 | - |
| rain (per SD = 0.39) | 0.102 | 1.11 | - |
| snow (per SD = 0.38) | -0.043 | 0.96 | - |
| freezing (per SD = 0.12) | 0.086 | 1.09 | - |
| hour_sin (per SD = 0.69) | -0.048 | 0.95 | - |
| hour_cos (per SD = 0.70) | 0.061 | 1.06 | - |
| taf_lifts_within_1h (per SD = 0.49) | 0.287 | 1.33 | - |
| taf_missing (per SD = 1.00) | 0.0 | 1.0 | - |

Airport effects (log-odds, shrunk toward 0): KBOS +0.28, KJFK -0.26, KLGA -0.11, KEWR -0.08, KHPN -0.14, KISP +0.10, KBDL -0.18, KPVD +0.12, KORH +0.04, KACK +0.56, KMHT -0.06, KALB -0.28
