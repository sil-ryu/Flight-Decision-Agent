# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2021-11-01 00:00  
Test (all numbers below): 2021-11-01 00:00 to 2022-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 21,463 | 0 | 72.5 | 27.0 | 2.0 | 0.5 | 0.06 | 0.8 |
| model-based reflex | 21,463 | 0 | 72.5 | 27.0 | 2.0 | 0.5 | 0.06 | 0.8 |
| goal-based (TAF) | 20,302 | 0 | 78.5 | 21.0 | 2.0 | 0.5 | 0.06 | 6.7 |
| learning (tuned thresholds) | 20,715 | 0 | 75.5 | 24.0 | 2.0 | 0.5 | 0.06 | 2.8 |
| utility-based, Markov durations (ablation) | 8,806 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 4.4 |
| utility-based, calibrated (ablation) | 9,327 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 7.3 |
| utility-based, age-only durations (ablation) | 8,934 | 0 | 77.5 | 22.5 | 0.0 | 0.0 | 0.0 | 4.0 |
| utility-based, airport weather models (ablation) | 8,699 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,699 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 19.5 | 12.5 | 870 |
| learning (tuned thresholds) | 10.5 | 6.5 | 375 |
| model-based reflex | 3.0 | 2.0 | 120 |
| simple reflex | 3.0 | 2.0 | 120 |
| utility-based (full agent) | 13.0 | 7.0 | 420 |
| utility-based, Markov durations (ablation) | 15.0 | 9.0 | 540 |
| utility-based, age-only durations (ablation) | 14.5 | 9.0 | 540 |
| utility-based, airport weather models (ablation) | 13.0 | 7.0 | 420 |
| utility-based, calibrated (ablation) | 20.0 | 14.0 | 1125 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.082 | 0.043 | 0.024 | 0.006 |
| MVFR | 0.121 | 0.162 | 0.125 | 0.095 | 0.069 |
| IFR | 0.129 | 0.168 | 0.131 | 0.103 | 0.076 |
| LIFR | 0.127 | 0.160 | 0.123 | 0.105 | 0.084 |
| BLM | 0.111 | 0.144 | 0.105 | 0.096 | 0.077 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 250 | 0.74 | 0.779 | 0.79 | 1.131 | 1.109 |
| 1 h | 1-2 h | 128 | 0.703 | 0.738 | 0.742 | 1.167 | 1.09 |
| 1 h | >= 2 h | 222 | 0.658 | 0.639 | 0.656 | 1.09 | 1.039 |
| 2 h | < 1 h | 250 | 0.736 | 0.791 | 0.81 | 1.383 | 1.351 |
| 2 h | 1-2 h | 128 | 0.766 | 0.763 | 0.774 | 1.302 | 1.276 |
| 2 h | >= 2 h | 222 | 0.739 | 0.683 | 0.699 | 1.283 | 1.23 |

Overall: semi-markov: log-loss 1.1846, Brier 0.1517; markov: log-loss 1.2263, Brier 0.1541

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 45) | 35,905 | 7 |
| random_restart_hc | (0.55, 0.25, 60) | 35,928 | 33 |
| simulated_annealing | (0.5, 0.3, 45) | 35,905 | 121 |
| local_beam | (0.55, 0.25, 60) | 35,928 | 18 |
| genetic_algorithm | (0.35, 0.35, 60) | 35,905 | 47 |

Selected: **hill_climbing** -> {'approach_min_p': 0.5, 'hold_min_p_improve': 0.3, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
