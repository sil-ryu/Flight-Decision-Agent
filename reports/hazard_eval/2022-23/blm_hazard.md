# Below-minimums hazard model (Week 11)

Training data before 2022-11-01 00:00:00: 17,332 15-minute intervals from 1,931 below-minimums spells; 11.1% of intervals end the spell. Cross-validation groups: 2015, 2016, 2017, 2018, 2019, 2020, 2021.

## Held-out log-loss per 15-minute interval (lower is better)

| model | log-loss |
|---|---|
| markov | 0.34903 |
| age | 0.3454 |
| covariates (airport L2 1) | 0.32985 |
| covariates (airport L2 10) | 0.32975 |
| covariates (airport L2 100) | 0.32988 |
| covariates (airport L2 10000) | 0.33142 |

Covariate model (airport L2 10) better than age only in 7 of 7 held-out groups -> **adopted**.

## P(landable within 30 / 60 / 90 min), held-out

| within | n | observed | markov predicted | markov Brier | age only predicted | age only Brier | covariates predicted | covariates Brier |
|---|---|---|---|---|---|---|---|---|
| 30 min | 17326 | 0.202 | 0.211 | 0.1615 | 0.206 | 0.16 | 0.206 | 0.1522 |
| 60 min | 17314 | 0.35 | 0.377 | 0.2287 | 0.357 | 0.2255 | 0.351 | 0.2142 |
| 90 min | 17304 | 0.464 | 0.508 | 0.2512 | 0.469 | 0.2469 | 0.458 | 0.2378 |

## Reliability of the covariate model's P(landable within 60 min), held-out quintiles

| quintile | n | predicted | observed |
|---|---|---|---|
| 1 | 3463 | 0.152 | 0.212 |
| 2 | 3463 | 0.251 | 0.271 |
| 3 | 3462 | 0.34 | 0.327 |
| 4 | 3463 | 0.42 | 0.401 |
| 5 | 3463 | 0.592 | 0.541 |

## Coefficients (final fit on all training rows)

| term | coef | odds ratio | 15-min hazard at mean conditions |
|---|---|---|---|
| age <1 h (intercept) | -2.083 | - | 0.111 |
| age 1-2 h (intercept) | -2.314 | - | 0.09 |
| age 2-4 h (intercept) | -2.328 | - | 0.089 |
| age >=4 h (intercept) | -2.438 | - | 0.08 |
| vis_vs_minimums (per SD = 0.39) | 0.325 | 1.38 | - |
| ceiling_vs_minimums (per SD = 0.63) | 0.427 | 1.53 | - |
| vis_trend_1h (per SD = 0.86) | 0.127 | 1.14 | - |
| ceiling_trend_1h (per SD = 0.67) | -0.039 | 0.96 | - |
| dewpoint_spread_f (per SD = 1.27) | 0.051 | 1.05 | - |
| wind_kt (per SD = 6.46) | -0.058 | 0.94 | - |
| rain (per SD = 0.40) | 0.088 | 1.09 | - |
| snow (per SD = 0.37) | -0.07 | 0.93 | - |
| freezing (per SD = 0.12) | 0.083 | 1.09 | - |
| hour_sin (per SD = 0.70) | -0.04 | 0.96 | - |
| hour_cos (per SD = 0.70) | 0.03 | 1.03 | - |
| taf_lifts_within_1h (per SD = 0.48) | 0.286 | 1.33 | - |
| taf_missing (per SD = 1.00) | 0.0 | 1.0 | - |

Airport effects (log-odds, shrunk toward 0): KBOS +0.05, KJFK -0.24, KLGA -0.12, KEWR -0.02, KHPN -0.15, KISP +0.14, KBDL -0.10, KPVD +0.07, KORH +0.05, KACK +0.60, KMHT -0.05, KALB -0.23
