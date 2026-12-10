# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2024-11-01 00:00  
Test (all numbers below): 2024-11-01 00:00 to 2025-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 19,654 | 0 | 78.0 | 21.5 | 2.5 | 0.5 | 0.05 | 0.8 |
| model-based reflex | 19,654 | 0 | 78.0 | 21.5 | 2.5 | 0.5 | 0.05 | 0.8 |
| goal-based (TAF) | 18,970 | 0 | 82.0 | 17.5 | 2.0 | 0.5 | 0.05 | 6.8 |
| learning (tuned thresholds) | 18,997 | 0 | 80.5 | 19.0 | 2.0 | 0.5 | 0.05 | 3.8 |
| utility-based, Markov durations (ablation) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based, calibrated (ablation) | 8,271 | 0 | 80.0 | 20.0 | 0.0 | 0.0 | 0.0 | 5.6 |
| utility-based, age-only durations (ablation) | 8,212 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.6 |
| utility-based, pooled weather model (ablation) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.0 | 12.5 | 1050 |
| learning (tuned thresholds) | 10.5 | 7.5 | 600 |
| model-based reflex | 2.5 | 2.0 | 120 |
| simple reflex | 2.5 | 2.0 | 120 |
| utility-based (full agent) | 10.5 | 8.5 | 585 |
| utility-based, Markov durations (ablation) | 10.5 | 8.5 | 585 |
| utility-based, age-only durations (ablation) | 10.0 | 8.0 | 555 |
| utility-based, calibrated (ablation) | 16.5 | 14.5 | 960 |
| utility-based, pooled weather model (ablation) | 10.5 | 8.5 | 585 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.085 | 0.045 | 0.025 | 0.006 |
| MVFR | 0.123 | 0.163 | 0.126 | 0.097 | 0.070 |
| IFR | 0.128 | 0.169 | 0.126 | 0.102 | 0.076 |
| LIFR | 0.128 | 0.160 | 0.125 | 0.102 | 0.088 |
| BLM | 0.113 | 0.147 | 0.110 | 0.093 | 0.079 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 231 | 0.81 | 0.821 | 0.828 | 1.211 | 1.127 |
| 1 h | 1-2 h | 101 | 0.832 | 0.792 | 0.799 | 1.059 | 0.981 |
| 1 h | >= 2 h | 268 | 0.772 | 0.728 | 0.754 | 0.834 | 0.808 |
| 2 h | < 1 h | 230 | 0.83 | 0.826 | 0.84 | 1.277 | 1.253 |
| 2 h | 1-2 h | 101 | 0.842 | 0.799 | 0.813 | 1.232 | 1.194 |
| 2 h | >= 2 h | 267 | 0.798 | 0.737 | 0.768 | 1.134 | 1.127 |

Overall: semi-markov: log-loss 1.0731, Brier 0.1113; markov: log-loss 1.1112, Brier 0.1128

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.4, 45) | 58,182 | 19 |
| random_restart_hc | (0.55, 0.25, 60) | 58,129 | 32 |
| simulated_annealing | (0.55, 0.3, 75) | 58,129 | 121 |
| local_beam | (0.55, 0.25, 60) | 58,129 | 18 |
| genetic_algorithm | (0.55, 0.25, 60) | 58,129 | 48 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.55, 'hold_min_p_improve': 0.25, 'max_hold_min': 60}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000
