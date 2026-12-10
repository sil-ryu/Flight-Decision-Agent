# Below-minimums hazard model (Week 11)

Training data before 2026-02-01 00:00:00: 25,147 15-minute intervals from 2,785 below-minimums spells; 11.0% of intervals end the spell. Cross-validation groups: 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025.

## Held-out log-loss per 15-minute interval (lower is better)

| model | log-loss |
|---|---|
| markov | 0.34734 |
| age | 0.34351 |
| covariates (airport L2 1) | 0.32859 |
| covariates (airport L2 10) | 0.32853 |
| covariates (airport L2 100) | 0.32868 |
| covariates (airport L2 10000) | 0.33104 |

Covariate model (airport L2 10) better than age only in 11 of 11 held-out groups -> **adopted**.

## P(landable within 30 / 60 / 90 min), held-out

| within | n | observed | markov predicted | markov Brier | age only predicted | age only Brier | covariates predicted | covariates Brier |
|---|---|---|---|---|---|---|---|---|
| 30 min | 25136 | 0.201 | 0.209 | 0.1608 | 0.205 | 0.1591 | 0.204 | 0.1519 |
| 60 min | 25114 | 0.349 | 0.374 | 0.228 | 0.354 | 0.2243 | 0.35 | 0.2139 |
| 90 min | 25094 | 0.462 | 0.505 | 0.2507 | 0.466 | 0.2457 | 0.457 | 0.2374 |

## Reliability of the covariate model's P(landable within 60 min), held-out quintiles

| quintile | n | predicted | observed |
|---|---|---|---|
| 1 | 5022 | 0.156 | 0.204 |
| 2 | 5024 | 0.249 | 0.28 |
| 3 | 5022 | 0.335 | 0.324 |
| 4 | 5023 | 0.417 | 0.396 |
| 5 | 5023 | 0.59 | 0.539 |

## Venn-Abers intervals on P(landable within ...), leave one group out (W12)

Raw = the hazard model's held-out probability; Venn-Abers = the merged probability p1 / (1 - p0 + p1). Width = p1 - p0, the model's own uncertainty about the number.

| within | n | brier_raw | brier_venn_abers | log_loss_raw | log_loss_venn_abers | mean_width | max_width | quintiles_inside_interval |
|---|---|---|---|---|---|---|---|---|
| 30 min | 25136 | 0.1519 | 0.1517 | 0.4766 | 0.4754 | 0.0015 | 0.3966 | 5 of 5 |
| 60 min | 25114 | 0.2139 | 0.213 | 0.6198 | 0.6155 | 0.0018 | 0.2283 | 5 of 5 |
| 90 min | 25094 | 0.2374 | 0.2347 | 0.6711 | 0.6617 | 0.0018 | 0.2353 | 5 of 5 |

## Coefficients (final fit on all training rows)

| term | coef | odds ratio | 15-min hazard at mean conditions |
|---|---|---|---|
| age <1 h (intercept) | -2.072 | - | 0.112 |
| age 1-2 h (intercept) | -2.277 | - | 0.093 |
| age 2-4 h (intercept) | -2.316 | - | 0.09 |
| age >=4 h (intercept) | -2.442 | - | 0.08 |
| vis_vs_minimums (per SD = 0.39) | 0.312 | 1.37 | - |
| ceiling_vs_minimums (per SD = 0.61) | 0.402 | 1.49 | - |
| vis_trend_1h (per SD = 0.86) | 0.105 | 1.11 | - |
| ceiling_trend_1h (per SD = 0.66) | -0.04 | 0.96 | - |
| dewpoint_spread_f (per SD = 1.24) | 0.024 | 1.02 | - |
| wind_kt (per SD = 5.98) | -0.009 | 0.99 | - |
| rain (per SD = 0.40) | 0.109 | 1.12 | - |
| snow (per SD = 0.35) | -0.05 | 0.95 | - |
| freezing (per SD = 0.12) | 0.058 | 1.06 | - |
| hour_sin (per SD = 0.70) | -0.013 | 0.99 | - |
| hour_cos (per SD = 0.70) | 0.024 | 1.02 | - |
| taf_lifts_within_1h (per SD = 0.48) | 0.267 | 1.31 | - |
| taf_missing (per SD = 1.00) | 0.0 | 1.0 | - |

Airport effects (log-odds, shrunk toward 0): KBOS +0.14, KJFK -0.33, KLGA -0.18, KEWR -0.01, KHPN -0.14, KISP +0.11, KBDL -0.29, KPVD +0.12, KORH +0.05, KACK +0.69, KMHT -0.00, KALB -0.15
