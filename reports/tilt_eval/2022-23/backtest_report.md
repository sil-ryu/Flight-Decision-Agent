# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2022-11-01 00:00  
Test (all numbers below): 2022-11-01 00:00 to 2023-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 28,533 | 0 | 77.0 | 22.0 | 0.0 | 1.0 | 0.05 | 0.8 |
| model-based reflex | 28,533 | 0 | 77.0 | 22.0 | 0.0 | 1.0 | 0.05 | 0.8 |
| goal-based (TAF) | 28,252 | 0 | 81.5 | 17.5 | 0.5 | 1.0 | 0.05 | 6.7 |
| learning (tuned thresholds) | 27,807 | 0 | 80.5 | 18.5 | 0.0 | 1.0 | 0.05 | 3.8 |
| utility-based, Markov durations (ablation) | 7,348 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 3.8 |
| utility-based, calibrated (ablation) | 7,548 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 5.0 |
| utility-based, age-only durations (ablation) | 7,309 | 0 | 81.5 | 18.5 | 0.0 | 0.0 | 0.0 | 3.6 |
| utility-based, pooled weather model (ablation) | 7,528 | 0 | 81.0 | 19.0 | 0.0 | 0.0 | 0.0 | 3.9 |
| utility-based, unconditioned transitions (ablation) | 7,720 | 0 | 80.5 | 19.5 | 0.0 | 0.0 | 0.0 | 4.0 |
| utility-based (full agent) | 7,718 | 0 | 80.5 | 19.5 | 0.0 | 0.0 | 0.0 | 4.0 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.5 | 12.0 | 1035 |
| learning (tuned thresholds) | 14.5 | 10.0 | 540 |
| model-based reflex | 2.5 | 1.5 | 90 |
| simple reflex | 2.5 | 1.5 | 90 |
| utility-based (full agent) | 14.0 | 10.5 | 615 |
| utility-based, Markov durations (ablation) | 14.5 | 10.0 | 540 |
| utility-based, age-only durations (ablation) | 13.5 | 9.0 | 495 |
| utility-based, calibrated (ablation) | 16.5 | 12.0 | 765 |
| utility-based, pooled weather model (ablation) | 14.0 | 10.0 | 570 |
| utility-based, unconditioned transitions (ablation) | 14.0 | 10.5 | 615 |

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
| 1 h | < 1 h | 257 | 0.813 | 0.808 | 0.812 | 1.013 | 1.016 |
| 1 h | 1-2 h | 112 | 0.812 | 0.739 | 0.744 | 1.129 | 1.108 |
| 1 h | >= 2 h | 231 | 0.784 | 0.703 | 0.724 | 0.869 | 0.865 |
| 2 h | < 1 h | 257 | 0.84 | 0.817 | 0.824 | 1.226 | 1.222 |
| 2 h | 1-2 h | 112 | 0.83 | 0.753 | 0.76 | 1.22 | 1.217 |
| 2 h | >= 2 h | 231 | 0.792 | 0.712 | 0.731 | 1.188 | 1.158 |

Overall: semi-markov: log-loss 1.0859, Brier 0.1125; markov: log-loss 1.0947, Brier 0.1153

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 45) | 12,498 | 7 |
| random_restart_hc | (0.75, 0.15, 30) | 12,324 | 51 |
| simulated_annealing | (0.75, 0.45, 75) | 12,367 | 121 |
| local_beam | (0.55, 0.3, 60) | 12,498 | 32 |
| genetic_algorithm | (0.7, 0.7, 15) | 12,556 | 42 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.75, 'hold_min_p_improve': 0.15, 'max_hold_min': 30}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
