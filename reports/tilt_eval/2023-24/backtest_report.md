# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2023-11-01 00:00  
Test (all numbers below): 2023-11-01 00:00 to 2024-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 8,068 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.01 | 0.2 |
| model-based reflex | 8,068 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.01 | 0.2 |
| goal-based (TAF) | 7,165 | 0 | 83.0 | 17.0 | 0.5 | 0.0 | 0.01 | 4.2 |
| learning (tuned thresholds) | 6,808 | 0 | 84.0 | 16.0 | 0.5 | 0.0 | 0.01 | 4.2 |
| utility-based, Markov durations (ablation) | 6,492 | 0 | 83.5 | 16.5 | 0.0 | 0.0 | 0.0 | 3.1 |
| utility-based, calibrated (ablation) | 6,671 | 0 | 84.0 | 16.0 | 0.0 | 0.0 | 0.0 | 5.2 |
| utility-based, age-only durations (ablation) | 6,738 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.4 |
| utility-based, pooled weather model (ablation) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |
| utility-based, unconditioned transitions (ablation) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |
| utility-based (full agent) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 12.0 | 7.5 | 660 |
| learning (tuned thresholds) | 13.0 | 7.5 | 570 |
| model-based reflex | 0.5 | 0.5 | 30 |
| simple reflex | 0.5 | 0.5 | 30 |
| utility-based (full agent) | 8.5 | 4.5 | 315 |
| utility-based, Markov durations (ablation) | 11.5 | 6.5 | 405 |
| utility-based, age-only durations (ablation) | 8.0 | 4.0 | 300 |
| utility-based, calibrated (ablation) | 17.5 | 12.0 | 795 |
| utility-based, pooled weather model (ablation) | 8.5 | 4.5 | 315 |
| utility-based, unconditioned transitions (ablation) | 8.5 | 4.5 | 315 |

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
| 1 h | < 1 h | 253 | 0.798 | 0.802 | 0.801 | 1.1 | 1.107 |
| 1 h | 1-2 h | 130 | 0.831 | 0.768 | 0.773 | 1.044 | 1.043 |
| 1 h | >= 2 h | 217 | 0.779 | 0.725 | 0.738 | 0.927 | 0.922 |
| 2 h | < 1 h | 253 | 0.81 | 0.803 | 0.808 | 1.427 | 1.431 |
| 2 h | 1-2 h | 130 | 0.808 | 0.779 | 0.785 | 1.278 | 1.273 |
| 2 h | >= 2 h | 217 | 0.802 | 0.738 | 0.749 | 1.291 | 1.29 |

Overall: semi-markov: log-loss 1.1862, Brier 0.1117; markov: log-loss 1.1856, Brier 0.1136

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.35, 45) | 35,679 | 13 |
| random_restart_hc | (0.75, 0.15, 30) | 35,494 | 58 |
| simulated_annealing | (0.5, 0.35, 45) | 35,679 | 121 |
| local_beam | (0.75, 0.15, 60) | 35,287 | 92 |
| genetic_algorithm | (0.7, 0.35, 60) | 35,679 | 42 |

Selected: **local_beam** -> {'approach_min_p': 0.75, 'hold_min_p_improve': 0.15, 'max_hold_min': 60}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
