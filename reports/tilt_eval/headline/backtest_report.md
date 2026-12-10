# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2026-02-01 00:00  
Test (all numbers below): 2026-02-01 00:00 to 2026-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 11,467 | 0 | 71.7 | 28.3 | 1.7 | 0.0 | 0.05 | 0.8 |
| model-based reflex | 11,467 | 0 | 71.7 | 28.3 | 1.7 | 0.0 | 0.05 | 0.8 |
| goal-based (TAF) | 11,836 | 0 | 74.2 | 25.8 | 1.7 | 0.0 | 0.07 | 7.8 |
| learning (tuned thresholds) | 11,720 | 0 | 72.5 | 27.5 | 1.7 | 0.0 | 0.05 | 4.0 |
| utility-based, Markov durations (ablation) | 11,670 | 0 | 72.5 | 27.5 | 1.7 | 0.0 | 0.02 | 3.9 |
| utility-based, calibrated (ablation) | 11,150 | 0 | 74.2 | 25.8 | 0.8 | 0.0 | 0.02 | 7.1 |
| utility-based, age-only durations (ablation) | 11,670 | 0 | 72.5 | 27.5 | 1.7 | 0.0 | 0.02 | 3.9 |
| utility-based, pooled weather model (ablation) | 10,648 | 0 | 74.2 | 25.8 | 0.8 | 0.0 | 0.02 | 4.2 |
| utility-based, unconditioned transitions (ablation) | 10,147 | 0 | 74.2 | 25.8 | 0.0 | 0.0 | 0.02 | 4.2 |
| utility-based (full agent) | 10,648 | 0 | 74.2 | 25.8 | 0.8 | 0.0 | 0.02 | 4.2 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.5 | 15.0 | 765 |
| learning (tuned thresholds) | 15.0 | 14.2 | 450 |
| model-based reflex | 2.5 | 2.5 | 90 |
| simple reflex | 2.5 | 2.5 | 90 |
| utility-based (full agent) | 10.8 | 8.3 | 375 |
| utility-based, Markov durations (ablation) | 10.0 | 9.2 | 450 |
| utility-based, age-only durations (ablation) | 10.0 | 9.2 | 450 |
| utility-based, calibrated (ablation) | 16.7 | 14.2 | 720 |
| utility-based, pooled weather model (ablation) | 10.8 | 8.3 | 375 |
| utility-based, unconditioned transitions (ablation) | 10.8 | 8.3 | 375 |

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
| 1 h | < 1 h | 265 | 0.8 | 0.797 | 0.796 | 1.149 | 1.146 |
| 1 h | 1-2 h | 120 | 0.742 | 0.739 | 0.74 | 0.974 | 0.966 |
| 1 h | >= 2 h | 215 | 0.684 | 0.665 | 0.666 | 1.0 | 1.012 |
| 2 h | < 1 h | 264 | 0.822 | 0.806 | 0.808 | 1.324 | 1.316 |
| 2 h | 1-2 h | 119 | 0.714 | 0.757 | 0.758 | 1.291 | 1.286 |
| 2 h | >= 2 h | 214 | 0.72 | 0.697 | 0.694 | 1.246 | 1.256 |

Overall: semi-markov: log-loss 1.175, Brier 0.1329; markov: log-loss 1.1745, Brier 0.1348

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 30) | 9,161 | 13 |
| random_restart_hc | (0.75, 0.15, 30) | 8,620 | 58 |
| simulated_annealing | (0.7, 0.7, 75) | 8,897 | 121 |
| local_beam | (0.75, 0.15, 30) | 8,620 | 60 |
| genetic_algorithm | (0.35, 0.1, 30) | 8,685 | 50 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.75, 'hold_min_p_improve': 0.15, 'max_hold_min': 30}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
