# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2023-11-01 00:00  
Test (all numbers below): 2023-11-01 00:00 to 2024-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 8,068 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.01 | 0.2 |
| model-based reflex | 8,068 | 0 | 78.5 | 21.5 | 0.5 | 0.0 | 0.01 | 0.2 |
| goal-based (TAF) | 7,165 | 0 | 83.0 | 17.0 | 0.5 | 0.0 | 0.01 | 4.2 |
| learning (tuned thresholds) | 7,646 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.01 | 0.8 |
| utility-based, Markov durations (ablation) | 6,935 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 3.5 |
| utility-based, calibrated (ablation) | 6,671 | 0 | 84.0 | 16.0 | 0.0 | 0.0 | 0.0 | 5.2 |
| utility-based, age-only durations (ablation) | 7,009 | 0 | 82.0 | 18.0 | 0.0 | 0.0 | 0.0 | 2.9 |
| utility-based, pooled weather model (ablation) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |
| utility-based (full agent) | 6,751 | 0 | 82.5 | 17.5 | 0.0 | 0.0 | 0.0 | 2.5 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 12.0 | 7.5 | 660 |
| learning (tuned thresholds) | 3.5 | 2.0 | 105 |
| model-based reflex | 0.5 | 0.5 | 30 |
| simple reflex | 0.5 | 0.5 | 30 |
| utility-based (full agent) | 8.5 | 4.5 | 315 |
| utility-based, Markov durations (ablation) | 11.5 | 7.5 | 525 |
| utility-based, age-only durations (ablation) | 9.0 | 5.5 | 435 |
| utility-based, calibrated (ablation) | 17.5 | 12.0 | 795 |
| utility-based, pooled weather model (ablation) | 8.5 | 4.5 | 315 |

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
| 1 h | < 1 h | 247 | 0.794 | 0.816 | 0.815 | 1.102 | 1.099 |
| 1 h | 1-2 h | 137 | 0.832 | 0.772 | 0.778 | 1.036 | 1.039 |
| 1 h | >= 2 h | 216 | 0.782 | 0.749 | 0.758 | 0.955 | 0.955 |
| 2 h | < 1 h | 247 | 0.806 | 0.823 | 0.828 | 1.337 | 1.341 |
| 2 h | 1-2 h | 137 | 0.81 | 0.787 | 0.794 | 1.275 | 1.275 |
| 2 h | >= 2 h | 216 | 0.806 | 0.77 | 0.776 | 1.279 | 1.285 |

Overall: semi-markov: log-loss 1.1694, Brier 0.1108; markov: log-loss 1.168, Brier 0.1115

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.35, 45) | 35,712 | 13 |
| random_restart_hc | (0.55, 0.35, 60) | 35,712 | 52 |
| simulated_annealing | (0.45, 0.35, 45) | 35,712 | 121 |
| local_beam | (0.55, 0.35, 60) | 35,712 | 50 |
| genetic_algorithm | (0.75, 0.35, 60) | 35,712 | 53 |

Selected: **hill_climbing** -> {'approach_min_p': 0.5, 'hold_min_p_improve': 0.35, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000
