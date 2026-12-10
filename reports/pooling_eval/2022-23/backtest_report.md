# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2022-11-01 00:00  
Test (all numbers below): 2022-11-01 00:00 to 2023-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 28,533 | 0 | 77.0 | 22.0 | 0.0 | 1.0 | 0.05 | 0.8 |
| model-based reflex | 28,533 | 0 | 77.0 | 22.0 | 0.0 | 1.0 | 0.05 | 0.8 |
| goal-based (TAF) | 28,252 | 0 | 81.5 | 17.5 | 0.5 | 1.0 | 0.05 | 6.7 |
| learning (tuned thresholds) | 28,290 | 0 | 78.0 | 21.0 | 0.0 | 1.0 | 0.05 | 1.4 |
| utility-based, Markov durations (ablation) | 7,482 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 4.6 |
| utility-based, calibrated (ablation) | 7,486 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 4.6 |
| utility-based, age-only durations (ablation) | 7,609 | 0 | 81.0 | 19.0 | 0.0 | 0.0 | 0.0 | 4.4 |
| utility-based, pooled weather model (ablation) | 7,530 | 0 | 81.0 | 19.0 | 0.0 | 0.0 | 0.0 | 3.9 |
| utility-based (full agent) | 7,720 | 0 | 80.5 | 19.5 | 0.0 | 0.0 | 0.0 | 4.0 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.5 | 12.0 | 1035 |
| learning (tuned thresholds) | 5.5 | 3.5 | 180 |
| model-based reflex | 2.5 | 1.5 | 90 |
| simple reflex | 2.5 | 1.5 | 90 |
| utility-based (full agent) | 14.0 | 10.5 | 615 |
| utility-based, Markov durations (ablation) | 15.5 | 11.0 | 705 |
| utility-based, age-only durations (ablation) | 14.5 | 10.5 | 660 |
| utility-based, calibrated (ablation) | 16.0 | 11.5 | 690 |
| utility-based, pooled weather model (ablation) | 14.0 | 10.0 | 570 |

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
| 1 h | < 1 h | 251 | 0.809 | 0.807 | 0.81 | 1.036 | 1.028 |
| 1 h | 1-2 h | 118 | 0.822 | 0.756 | 0.76 | 1.085 | 1.068 |
| 1 h | >= 2 h | 231 | 0.784 | 0.734 | 0.75 | 0.921 | 0.929 |
| 2 h | < 1 h | 251 | 0.837 | 0.817 | 0.824 | 1.23 | 1.221 |
| 2 h | 1-2 h | 118 | 0.839 | 0.774 | 0.781 | 1.211 | 1.208 |
| 2 h | >= 2 h | 231 | 0.792 | 0.751 | 0.765 | 1.202 | 1.183 |

Overall: semi-markov: log-loss 1.1009, Brier 0.1122; markov: log-loss 1.1085, Brier 0.1136

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 45) | 12,367 | 7 |
| random_restart_hc | (0.55, 0.3, 60) | 12,367 | 54 |
| simulated_annealing | (0.75, 0.5, 75) | 12,268 | 121 |
| local_beam | (0.55, 0.3, 60) | 12,367 | 33 |
| genetic_algorithm | (0.3, 0.4, 60) | 12,367 | 47 |

Selected: **simulated_annealing** -> {'approach_min_p': 0.75, 'hold_min_p_improve': 0.5, 'max_hold_min': 75}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000
