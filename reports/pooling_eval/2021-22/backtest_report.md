# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2021-11-01 00:00  
Test (all numbers below): 2021-11-01 00:00 to 2022-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 21,463 | 0 | 72.5 | 27.0 | 2.0 | 0.5 | 0.06 | 0.8 |
| model-based reflex | 21,463 | 0 | 72.5 | 27.0 | 2.0 | 0.5 | 0.06 | 0.8 |
| goal-based (TAF) | 20,302 | 0 | 78.5 | 21.0 | 2.0 | 0.5 | 0.06 | 6.7 |
| learning (tuned thresholds) | 20,042 | 0 | 77.5 | 22.0 | 2.0 | 0.5 | 0.06 | 3.2 |
| utility-based, Markov durations (ablation) | 9,038 | 0 | 77.0 | 23.0 | 0.0 | 0.0 | 0.0 | 3.6 |
| utility-based, calibrated (ablation) | 9,288 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 7.0 |
| utility-based, age-only durations (ablation) | 8,960 | 0 | 77.5 | 22.5 | 0.0 | 0.0 | 0.0 | 4.1 |
| utility-based, pooled weather model (ablation) | 8,699 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,699 | 0 | 78.0 | 22.0 | 0.0 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 19.5 | 12.5 | 870 |
| learning (tuned thresholds) | 11.5 | 5.5 | 315 |
| model-based reflex | 3.0 | 2.0 | 120 |
| simple reflex | 3.0 | 2.0 | 120 |
| utility-based (full agent) | 13.0 | 7.0 | 420 |
| utility-based, Markov durations (ablation) | 14.0 | 9.0 | 495 |
| utility-based, age-only durations (ablation) | 15.0 | 9.5 | 570 |
| utility-based, calibrated (ablation) | 19.5 | 13.5 | 1080 |
| utility-based, pooled weather model (ablation) | 13.0 | 7.0 | 420 |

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
| 1 h | < 1 h | 250 | 0.748 | 0.783 | 0.793 | 1.154 | 1.116 |
| 1 h | 1-2 h | 129 | 0.713 | 0.738 | 0.742 | 1.077 | 1.016 |
| 1 h | >= 2 h | 221 | 0.643 | 0.644 | 0.658 | 1.092 | 1.041 |
| 2 h | < 1 h | 250 | 0.74 | 0.795 | 0.812 | 1.409 | 1.363 |
| 2 h | 1-2 h | 129 | 0.775 | 0.764 | 0.773 | 1.225 | 1.225 |
| 2 h | >= 2 h | 221 | 0.729 | 0.692 | 0.703 | 1.263 | 1.217 |

Overall: semi-markov: log-loss 1.1734, Brier 0.1504; markov: log-loss 1.2151, Brier 0.1529

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 60) | 35,905 | 13 |
| random_restart_hc | (0.55, 0.3, 60) | 35,905 | 39 |
| simulated_annealing | (0.4, 0.3, 60) | 35,905 | 121 |
| local_beam | (0.55, 0.3, 60) | 35,905 | 31 |
| genetic_algorithm | (0.3, 0.3, 60) | 35,905 | 49 |

Selected: **hill_climbing** -> {'approach_min_p': 0.5, 'hold_min_p_improve': 0.3, 'max_hold_min': 60}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000
