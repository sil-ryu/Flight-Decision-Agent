# Below-minimums hazard model (Week 11)

Training data before 2024-11-01 00:00:00: 21,593 15-minute intervals from 2,433 below-minimums spells; 11.2% of intervals end the spell. Cross-validation groups: 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023.

## Held-out log-loss per 15-minute interval (lower is better)

| model | log-loss |
|---|---|
| markov | 0.35171 |
| age | 0.34804 |
| covariates (airport L2 1) | 0.33282 |
| covariates (airport L2 10) | 0.33274 |
| covariates (airport L2 100) | 0.33284 |
| covariates (airport L2 10000) | 0.33488 |

Covariate model (airport L2 10) better than age only in 9 of 9 held-out groups -> **adopted**.

## P(landable within 30 / 60 / 90 min), held-out

| within | n | observed | markov predicted | markov Brier | age only predicted | age only Brier | covariates predicted | covariates Brier |
|---|---|---|---|---|---|---|---|---|
| 30 min | 21587 | 0.204 | 0.213 | 0.1629 | 0.209 | 0.1612 | 0.208 | 0.1539 |
| 60 min | 21575 | 0.354 | 0.38 | 0.2298 | 0.361 | 0.2263 | 0.355 | 0.2157 |
| 90 min | 21565 | 0.469 | 0.512 | 0.2513 | 0.474 | 0.2466 | 0.464 | 0.2383 |

## Reliability of the covariate model's P(landable within 60 min), held-out quintiles

| quintile | n | predicted | observed |
|---|---|---|---|
| 1 | 4315 | 0.158 | 0.212 |
| 2 | 4315 | 0.255 | 0.277 |
| 3 | 4315 | 0.342 | 0.333 |
| 4 | 4315 | 0.423 | 0.404 |
| 5 | 4315 | 0.598 | 0.546 |

## Coefficients (final fit on all training rows)

| term | coef | odds ratio | 15-min hazard at mean conditions |
|---|---|---|---|
| age <1 h (intercept) | -2.067 | - | 0.112 |
| age 1-2 h (intercept) | -2.255 | - | 0.095 |
| age 2-4 h (intercept) | -2.343 | - | 0.088 |
| age >=4 h (intercept) | -2.414 | - | 0.082 |
| vis_vs_minimums (per SD = 0.39) | 0.313 | 1.37 | - |
| ceiling_vs_minimums (per SD = 0.62) | 0.401 | 1.49 | - |
| vis_trend_1h (per SD = 0.87) | 0.12 | 1.13 | - |
| ceiling_trend_1h (per SD = 0.68) | -0.037 | 0.96 | - |
| dewpoint_spread_f (per SD = 1.22) | 0.048 | 1.05 | - |
| wind_kt (per SD = 6.15) | -0.022 | 0.98 | - |
| rain (per SD = 0.40) | 0.101 | 1.11 | - |
| snow (per SD = 0.35) | -0.048 | 0.95 | - |
| freezing (per SD = 0.12) | 0.059 | 1.06 | - |
| hour_sin (per SD = 0.70) | -0.018 | 0.98 | - |
| hour_cos (per SD = 0.70) | 0.035 | 1.04 | - |
| taf_lifts_within_1h (per SD = 0.48) | 0.275 | 1.32 | - |
| taf_missing (per SD = 1.00) | 0.0 | 1.0 | - |

Airport effects (log-odds, shrunk toward 0): KBOS +0.13, KJFK -0.29, KLGA -0.17, KEWR -0.05, KHPN -0.15, KISP +0.12, KBDL -0.25, KPVD +0.09, KORH +0.07, KACK +0.66, KMHT -0.01, KALB -0.15
