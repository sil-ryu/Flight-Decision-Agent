# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2020-11-01 00:00  
Test (all numbers below): 2020-11-01 00:00 to 2021-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 18,610 | 0 | 77.5 | 22.0 | 0.5 | 0.5 | 0.04 | 0.5 |
| model-based reflex | 18,610 | 0 | 77.5 | 22.0 | 0.5 | 0.5 | 0.04 | 0.5 |
| goal-based (TAF) | 17,955 | 0 | 82.0 | 17.5 | 0.5 | 0.5 | 0.04 | 6.1 |
| learning (tuned thresholds) | 18,455 | 0 | 78.0 | 21.5 | 0.5 | 0.5 | 0.04 | 0.7 |
| utility-based, Markov durations (ablation) | 8,925 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 4.7 |
| utility-based, calibrated (ablation) | 9,082 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 5.6 |
| utility-based, age-only durations (ablation) | 8,898 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 4.6 |
| utility-based, pooled weather model (ablation) | 8,763 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,751 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.0 | 11.5 | 885 |
| learning (tuned thresholds) | 3.0 | 1.5 | 75 |
| model-based reflex | 2.0 | 1.0 | 60 |
| simple reflex | 2.0 | 1.0 | 60 |
| utility-based (full agent) | 11.5 | 9.5 | 675 |
| utility-based, Markov durations (ablation) | 14.0 | 12.0 | 870 |
| utility-based, age-only durations (ablation) | 13.0 | 11.0 | 840 |
| utility-based, calibrated (ablation) | 17.5 | 15.5 | 1050 |
| utility-based, pooled weather model (ablation) | 11.5 | 9.5 | 690 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.081 | 0.043 | 0.024 | 0.006 |
| MVFR | 0.123 | 0.162 | 0.125 | 0.097 | 0.072 |
| IFR | 0.129 | 0.168 | 0.130 | 0.102 | 0.075 |
| LIFR | 0.125 | 0.156 | 0.123 | 0.105 | 0.083 |
| BLM | 0.110 | 0.143 | 0.105 | 0.096 | 0.074 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 280 | 0.818 | 0.811 | 0.81 | 1.247 | 1.225 |
| 1 h | 1-2 h | 103 | 0.689 | 0.717 | 0.722 | 1.023 | 1.022 |
| 1 h | >= 2 h | 217 | 0.719 | 0.707 | 0.71 | 0.95 | 0.967 |
| 2 h | < 1 h | 280 | 0.8 | 0.821 | 0.826 | 1.433 | 1.421 |
| 2 h | 1-2 h | 103 | 0.767 | 0.746 | 0.751 | 1.2 | 1.196 |
| 2 h | >= 2 h | 217 | 0.724 | 0.741 | 0.737 | 1.345 | 1.368 |

Overall: semi-markov: log-loss 1.23, Brier 0.1312; markov: log-loss 1.2312, Brier 0.1313

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 45) | 11,686 | 7 |
| random_restart_hc | (0.85, 0.9, 15) | 11,653 | 43 |
| simulated_annealing | (0.5, 0.3, 45) | 11,686 | 121 |
| local_beam | (0.55, 0.25, 60) | 11,686 | 18 |
| genetic_algorithm | (0.55, 0.95, 15) | 11,653 | 48 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.85, 'hold_min_p_improve': 0.9, 'max_hold_min': 15}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000
