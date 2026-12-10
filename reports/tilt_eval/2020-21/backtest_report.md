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
| utility-based, Markov durations (ablation) | 8,789 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 4.0 |
| utility-based, calibrated (ablation) | 9,081 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 5.6 |
| utility-based, age-only durations (ablation) | 8,815 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 4.1 |
| utility-based, pooled weather model (ablation) | 8,763 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based, unconditioned transitions (ablation) | 8,751 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,763 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.0 | 11.5 | 885 |
| learning (tuned thresholds) | 3.0 | 1.5 | 75 |
| model-based reflex | 2.0 | 1.0 | 60 |
| simple reflex | 2.0 | 1.0 | 60 |
| utility-based (full agent) | 11.5 | 9.5 | 690 |
| utility-based, Markov durations (ablation) | 12.5 | 10.5 | 720 |
| utility-based, age-only durations (ablation) | 12.0 | 10.0 | 750 |
| utility-based, calibrated (ablation) | 17.5 | 15.5 | 1050 |
| utility-based, pooled weather model (ablation) | 11.5 | 9.5 | 690 |
| utility-based, unconditioned transitions (ablation) | 11.5 | 9.5 | 675 |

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
| 1 h | < 1 h | 286 | 0.818 | 0.823 | 0.823 | 1.214 | 1.209 |
| 1 h | 1-2 h | 102 | 0.676 | 0.722 | 0.727 | 1.054 | 1.051 |
| 1 h | >= 2 h | 212 | 0.722 | 0.699 | 0.704 | 0.923 | 0.932 |
| 2 h | < 1 h | 286 | 0.797 | 0.833 | 0.836 | 1.472 | 1.465 |
| 2 h | 1-2 h | 102 | 0.745 | 0.75 | 0.755 | 1.253 | 1.242 |
| 2 h | >= 2 h | 212 | 0.736 | 0.724 | 0.724 | 1.346 | 1.359 |

Overall: semi-markov: log-loss 1.2369, Brier 0.131; markov: log-loss 1.237, Brier 0.1311

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 45) | 11,686 | 7 |
| random_restart_hc | (0.85, 0.9, 15) | 11,653 | 48 |
| simulated_annealing | (0.5, 0.3, 45) | 11,686 | 121 |
| local_beam | (0.55, 0.25, 60) | 11,686 | 18 |
| genetic_algorithm | (0.55, 0.95, 15) | 11,653 | 49 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.85, 'hold_min_p_improve': 0.9, 'max_hold_min': 15}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
