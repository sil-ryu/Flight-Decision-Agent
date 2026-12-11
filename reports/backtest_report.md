# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2026-02-01 00:00  
Test (all numbers below): 2026-02-01 00:00 to 2026-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 11,467 | 0 | 71.7 | 28.3 | 1.7 | 0.0 | 0.05 | 0.8 |
| model-based reflex | 11,679 | 0 | 72.5 | 27.5 | 1.7 | 0.0 | 0.07 | 3.6 |
| goal-based (TAF) | 11,836 | 0 | 74.2 | 25.8 | 1.7 | 0.0 | 0.07 | 7.8 |
| learning (tuned thresholds) | 11,899 | 0 | 73.3 | 26.7 | 1.7 | 0.0 | 0.05 | 6.6 |
| utility-based, Markov durations (ablation) | 10,635 | 0 | 73.3 | 26.7 | 0.0 | 0.0 | 0.02 | 5.2 |
| utility-based, calibrated (ablation) | 10,627 | 0 | 74.2 | 25.8 | 0.0 | 0.0 | 0.02 | 7.0 |
| utility-based, age-only durations (ablation) | 10,578 | 0 | 73.3 | 26.7 | 0.0 | 0.0 | 0.02 | 5.0 |
| utility-based, airport weather models (ablation) | 10,147 | 0 | 74.2 | 25.8 | 0.0 | 0.0 | 0.02 | 4.2 |
| utility-based (full agent) | 10,151 | 0 | 74.2 | 25.8 | 0.0 | 0.0 | 0.02 | 4.2 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.5 | 15.0 | 765 |
| learning (tuned thresholds) | 17.5 | 15.8 | 705 |
| model-based reflex | 9.2 | 8.3 | 420 |
| simple reflex | 2.5 | 2.5 | 90 |
| utility-based (full agent) | 10.8 | 8.3 | 375 |
| utility-based, Markov durations (ablation) | 12.5 | 10.8 | 510 |
| utility-based, age-only durations (ablation) | 11.7 | 10.0 | 480 |
| utility-based, airport weather models (ablation) | 10.8 | 8.3 | 375 |
| utility-based, calibrated (ablation) | 15.8 | 13.3 | 705 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.084 | 0.044 | 0.025 | 0.006 |
| MVFR | 0.125 | 0.165 | 0.128 | 0.099 | 0.070 |
| IFR | 0.130 | 0.170 | 0.127 | 0.102 | 0.078 |
| LIFR | 0.126 | 0.159 | 0.122 | 0.100 | 0.086 |
| BLM | 0.111 | 0.145 | 0.106 | 0.093 | 0.075 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 253 | 0.798 | 0.793 | 0.792 | 1.155 | 1.146 |
| 1 h | 1-2 h | 122 | 0.746 | 0.736 | 0.74 | 1.005 | 1.014 |
| 1 h | >= 2 h | 225 | 0.689 | 0.683 | 0.681 | 1.003 | 1.02 |
| 2 h | < 1 h | 252 | 0.821 | 0.803 | 0.808 | 1.312 | 1.302 |
| 2 h | 1-2 h | 121 | 0.736 | 0.764 | 0.768 | 1.251 | 1.265 |
| 2 h | >= 2 h | 224 | 0.714 | 0.725 | 0.715 | 1.254 | 1.271 |

Overall: semi-markov: log-loss 1.177, Brier 0.1346; markov: log-loss 1.1724, Brier 0.1337

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | [0.5, 0.3, 45] | 8,779 | 7 |
| random_restart_hc | [0.55, 0.15, 45] | 8,468 | 51 |
| simulated_annealing | [0.5, 0.3, 45] | 8,779 | 121 |
| local_beam | [0.55, 0.15, 45] | 8,468 | 62 |
| genetic_algorithm | [0.3, 0.1, 15] | 8,714 | 46 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.55, 'hold_min_p_improve': 0.15, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
