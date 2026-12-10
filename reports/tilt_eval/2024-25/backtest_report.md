# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2024-11-01 00:00  
Test (all numbers below): 2024-11-01 00:00 to 2025-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 19,654 | 0 | 78.0 | 21.5 | 2.5 | 0.5 | 0.05 | 0.8 |
| model-based reflex | 19,654 | 0 | 78.0 | 21.5 | 2.5 | 0.5 | 0.05 | 0.8 |
| goal-based (TAF) | 18,970 | 0 | 82.0 | 17.5 | 2.0 | 0.5 | 0.05 | 6.8 |
| learning (tuned thresholds) | 19,163 | 0 | 80.5 | 19.0 | 1.5 | 0.5 | 0.05 | 6.4 |
| utility-based, Markov durations (ablation) | 8,328 | 0 | 79.5 | 20.5 | 0.5 | 0.0 | 0.0 | 3.2 |
| utility-based, calibrated (ablation) | 8,271 | 0 | 80.0 | 20.0 | 0.0 | 0.0 | 0.0 | 5.6 |
| utility-based, age-only durations (ablation) | 8,302 | 0 | 79.5 | 20.5 | 0.5 | 0.0 | 0.0 | 3.1 |
| utility-based, pooled weather model (ablation) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based, unconditioned transitions (ablation) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.0 | 12.5 | 1050 |
| learning (tuned thresholds) | 18.0 | 15.0 | 1155 |
| model-based reflex | 2.5 | 2.0 | 120 |
| simple reflex | 2.5 | 2.0 | 120 |
| utility-based (full agent) | 10.5 | 8.5 | 585 |
| utility-based, Markov durations (ablation) | 10.5 | 9.0 | 540 |
| utility-based, age-only durations (ablation) | 10.0 | 8.5 | 510 |
| utility-based, calibrated (ablation) | 16.5 | 14.5 | 960 |
| utility-based, pooled weather model (ablation) | 10.5 | 8.5 | 585 |
| utility-based, unconditioned transitions (ablation) | 10.5 | 8.5 | 585 |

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
| 1 h | < 1 h | 235 | 0.813 | 0.828 | 0.835 | 1.23 | 1.15 |
| 1 h | 1-2 h | 105 | 0.838 | 0.783 | 0.792 | 0.955 | 0.898 |
| 1 h | >= 2 h | 260 | 0.765 | 0.708 | 0.738 | 0.809 | 0.773 |
| 2 h | < 1 h | 234 | 0.838 | 0.833 | 0.846 | 1.315 | 1.291 |
| 2 h | 1-2 h | 105 | 0.848 | 0.785 | 0.8 | 1.237 | 1.209 |
| 2 h | >= 2 h | 259 | 0.788 | 0.709 | 0.747 | 1.116 | 1.096 |

Overall: semi-markov: log-loss 1.0672, Brier 0.1073; markov: log-loss 1.1072, Brier 0.1109

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.4, 45) | 58,182 | 19 |
| random_restart_hc | (0.55, 0.25, 60) | 57,998 | 28 |
| simulated_annealing | (0.3, 0.35, 90) | 57,932 | 121 |
| local_beam | (0.55, 0.25, 60) | 57,998 | 18 |
| genetic_algorithm | (0.8, 0.1, 45) | 57,760 | 52 |

Selected: **genetic_algorithm** -> {'approach_min_p': 0.8, 'hold_min_p_improve': 0.1, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
