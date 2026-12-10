# Below-minimums hazard model (Week 11)

Training data before 2020-11-01 00:00:00: 12,207 15-minute intervals from 1,338 below-minimums spells; 10.9% of intervals end the spell. Cross-validation groups: 2015, 2016, 2017, 2018, 2019.

## Held-out log-loss per 15-minute interval (lower is better)

| model | log-loss |
|---|---|
| markov | 0.34559 |
| age | 0.34206 |
| covariates (airport L2 1) | 0.32778 |
| covariates (airport L2 10) | 0.32769 |
| covariates (airport L2 100) | 0.32813 |
| covariates (airport L2 10000) | 0.32942 |

Covariate model (airport L2 10) better than age only in 5 of 5 held-out groups -> **adopted**.

## P(landable within 30 / 60 / 90 min), held-out

| within | n | observed | markov predicted | markov Brier | age only predicted | age only Brier | covariates predicted | covariates Brier |
|---|---|---|---|---|---|---|---|---|
| 30 min | 12203 | 0.199 | 0.208 | 0.1599 | 0.204 | 0.1584 | 0.204 | 0.1511 |
| 60 min | 12195 | 0.346 | 0.373 | 0.2278 | 0.354 | 0.2246 | 0.351 | 0.2141 |
| 90 min | 12187 | 0.459 | 0.503 | 0.2515 | 0.466 | 0.247 | 0.461 | 0.2388 |

## Reliability of the covariate model's P(landable within 60 min), held-out quintiles

| quintile | n | predicted | observed |
|---|---|---|---|
| 1 | 2439 | 0.151 | 0.204 |
| 2 | 2439 | 0.252 | 0.282 |
| 3 | 2439 | 0.34 | 0.321 |
| 4 | 2439 | 0.424 | 0.396 |
| 5 | 2439 | 0.588 | 0.525 |

## Coefficients (final fit on all training rows)

| term | coef | odds ratio | 15-min hazard at mean conditions |
|---|---|---|---|
| age <1 h (intercept) | -2.149 | - | 0.104 |
| age 1-2 h (intercept) | -2.286 | - | 0.092 |
| age 2-4 h (intercept) | -2.289 | - | 0.092 |
| age >=4 h (intercept) | -2.417 | - | 0.082 |
| vis_vs_minimums (per SD = 0.40) | 0.333 | 1.4 | - |
| ceiling_vs_minimums (per SD = 0.61) | 0.413 | 1.51 | - |
| vis_trend_1h (per SD = 0.86) | 0.063 | 1.07 | - |
| ceiling_trend_1h (per SD = 0.65) | -0.027 | 0.97 | - |
| dewpoint_spread_f (per SD = 1.25) | 0.024 | 1.02 | - |
| wind_kt (per SD = 6.49) | -0.059 | 0.94 | - |
| rain (per SD = 0.40) | 0.12 | 1.13 | - |
| snow (per SD = 0.37) | -0.043 | 0.96 | - |
| freezing (per SD = 0.13) | 0.095 | 1.1 | - |
| hour_sin (per SD = 0.70) | -0.01 | 0.99 | - |
| hour_cos (per SD = 0.70) | 0.091 | 1.1 | - |
| taf_lifts_within_1h (per SD = 0.49) | 0.26 | 1.3 | - |
| taf_missing (per SD = 1.00) | 0.0 | 1.0 | - |

Airport effects (log-odds, shrunk toward 0): KBOS +0.32, KJFK -0.26, KLGA -0.10, KEWR -0.10, KHPN -0.12, KISP +0.09, KBDL -0.18, KPVD +0.10, KORH +0.01, KACK +0.54, KMHT -0.09, KALB -0.22
