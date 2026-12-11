# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2022-11-01 00:00  
Test (all numbers below): 2022-11-01 00:00 to 2023-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 28,533 | 0 | 77.0 | 22.0 | 0.0 | 1.0 | 0.05 | 0.8 |
| model-based reflex | 28,677 | 0 | 77.0 | 22.0 | 0.0 | 1.0 | 0.05 | 1.6 |
| goal-based (TAF) | 28,252 | 0 | 81.5 | 17.5 | 0.5 | 1.0 | 0.05 | 6.7 |
| learning (tuned thresholds) | 28,101 | 0 | 79.0 | 20.0 | 0.0 | 1.0 | 0.05 | 2.4 |
| utility-based, Markov durations (ablation) | 7,782 | 0 | 81.5 | 18.5 | 0.5 | 0.0 | 0.0 | 4.6 |
| utility-based, calibrated (ablation) | 7,526 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 4.9 |
| utility-based, age-only durations (ablation) | 7,469 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 4.6 |
| utility-based, airport weather models (ablation) | 7,720 | 0 | 80.5 | 19.5 | 0.0 | 0.0 | 0.0 | 4.0 |
| utility-based (full agent) | 7,530 | 0 | 81.0 | 19.0 | 0.0 | 0.0 | 0.0 | 3.9 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.5 | 12.0 | 1035 |
| learning (tuned thresholds) | 9.0 | 6.0 | 315 |
| model-based reflex | 5.5 | 4.5 | 255 |
| simple reflex | 2.5 | 1.5 | 90 |
| utility-based (full agent) | 14.0 | 10.0 | 570 |
| utility-based, Markov durations (ablation) | 15.5 | 11.0 | 705 |
| utility-based, age-only durations (ablation) | 15.0 | 10.5 | 690 |
| utility-based, airport weather models (ablation) | 14.0 | 10.5 | 615 |
| utility-based, calibrated (ablation) | 16.5 | 12.0 | 750 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.082 | 0.044 | 0.025 | 0.006 |
| MVFR | 0.124 | 0.164 | 0.126 | 0.098 | 0.071 |
| IFR | 0.132 | 0.171 | 0.130 | 0.104 | 0.078 |
| LIFR | 0.128 | 0.160 | 0.124 | 0.105 | 0.087 |
| BLM | 0.111 | 0.146 | 0.105 | 0.094 | 0.078 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 252 | 0.81 | 0.813 | 0.816 | 1.048 | 1.04 |
| 1 h | 1-2 h | 112 | 0.821 | 0.768 | 0.771 | 1.115 | 1.095 |
| 1 h | >= 2 h | 236 | 0.784 | 0.744 | 0.751 | 0.929 | 0.937 |
| 2 h | < 1 h | 252 | 0.837 | 0.823 | 0.83 | 1.27 | 1.257 |
| 2 h | 1-2 h | 112 | 0.839 | 0.789 | 0.793 | 1.263 | 1.247 |
| 2 h | >= 2 h | 236 | 0.792 | 0.767 | 0.77 | 1.178 | 1.162 |

Overall: semi-markov: log-loss 1.1137, Brier 0.1131; markov: log-loss 1.123, Brier 0.1144

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | [0.5, 0.3, 45] | 12,367 | 7 |
| random_restart_hc | [0.55, 0.3, 60] | 12,367 | 49 |
| simulated_annealing | [0.5, 0.3, 45] | 12,367 | 121 |
| local_beam | [0.55, 0.3, 60] | 12,367 | 33 |
| genetic_algorithm | [0.7, 0.7, 15] | 12,556 | 45 |

Selected: **hill_climbing** -> {'approach_min_p': 0.5, 'hold_min_p_improve': 0.3, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
