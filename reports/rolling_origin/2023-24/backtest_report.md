# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2023-11-01 00:00  
Test (all numbers below): 2023-11-01 00:00 to 2024-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 8,068 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.01 | 0.2 |
| model-based reflex | 7,205 | 0 | 81.5 | 18.5 | 0.5 | 0.0 | 0.01 | 1.4 |
| goal-based (TAF) | 7,165 | 0 | 83.0 | 17.0 | 0.5 | 0.0 | 0.01 | 4.2 |
| learning (tuned thresholds) | 7,344 | 0 | 82.0 | 18.0 | 0.5 | 0.0 | 0.01 | 3.2 |
| utility-based, Markov durations (ablation) | 6,869 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 3.2 |
| utility-based, calibrated (ablation) | 6,671 | 0 | 84.0 | 16.0 | 0.0 | 0.0 | 0.0 | 5.2 |
| utility-based, age-only durations (ablation) | 6,930 | 0 | 82.0 | 18.0 | 0.0 | 0.0 | 0.0 | 2.5 |
| utility-based, airport weather models (ablation) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |
| utility-based (full agent) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 12.0 | 7.5 | 660 |
| learning (tuned thresholds) | 9.5 | 6.0 | 495 |
| model-based reflex | 6.0 | 3.0 | 150 |
| simple reflex | 0.5 | 0.5 | 30 |
| utility-based (full agent) | 8.5 | 4.5 | 315 |
| utility-based, Markov durations (ablation) | 10.0 | 6.0 | 450 |
| utility-based, age-only durations (ablation) | 8.5 | 5.0 | 345 |
| utility-based, airport weather models (ablation) | 8.5 | 4.5 | 315 |
| utility-based, calibrated (ablation) | 17.5 | 12.0 | 795 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.084 | 0.045 | 0.025 | 0.006 |
| MVFR | 0.124 | 0.164 | 0.126 | 0.097 | 0.071 |
| IFR | 0.130 | 0.171 | 0.128 | 0.102 | 0.077 |
| LIFR | 0.128 | 0.159 | 0.124 | 0.104 | 0.088 |
| BLM | 0.113 | 0.149 | 0.107 | 0.093 | 0.079 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 245 | 0.792 | 0.821 | 0.82 | 1.103 | 1.109 |
| 1 h | 1-2 h | 131 | 0.824 | 0.769 | 0.773 | 1.061 | 1.063 |
| 1 h | >= 2 h | 224 | 0.79 | 0.755 | 0.762 | 0.96 | 0.962 |
| 2 h | < 1 h | 245 | 0.8 | 0.828 | 0.833 | 1.34 | 1.343 |
| 2 h | 1-2 h | 131 | 0.809 | 0.788 | 0.793 | 1.308 | 1.319 |
| 2 h | >= 2 h | 224 | 0.812 | 0.774 | 0.779 | 1.286 | 1.288 |

Overall: semi-markov: log-loss 1.1805, Brier 0.1123; markov: log-loss 1.1765, Brier 0.1129

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | [0.5, 0.3, 45] | 35,856 | 7 |
| random_restart_hc | [0.55, 0.2, 60] | 35,649 | 52 |
| simulated_annealing | [0.5, 0.3, 45] | 35,856 | 121 |
| local_beam | [0.55, 0.2, 60] | 35,649 | 35 |
| genetic_algorithm | [0.55, 0.2, 60] | 35,649 | 45 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.55, 'hold_min_p_improve': 0.2, 'max_hold_min': 60}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
