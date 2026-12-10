# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2024-11-01 00:00  
Test (all numbers below): 2024-11-01 00:00 to 2025-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 19,654 | 0 | 78.0 | 21.5 | 2.5 | 0.5 | 0.05 | 0.8 |
| model-based reflex | 19,654 | 0 | 78.0 | 21.5 | 2.5 | 0.5 | 0.05 | 0.8 |
| goal-based (TAF) | 18,970 | 0 | 82.0 | 17.5 | 2.0 | 0.5 | 0.05 | 6.8 |
| learning (tuned thresholds) | 19,452 | 0 | 80.0 | 19.5 | 1.5 | 0.5 | 0.05 | 7.1 |
| utility-based, Markov durations (ablation) | 8,304 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 4.1 |
| utility-based, calibrated (ablation) | 8,271 | 0 | 80.0 | 20.0 | 0.0 | 0.0 | 0.0 | 5.6 |
| utility-based, age-only durations (ablation) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based, airport weather models (ablation) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |
| utility-based (full agent) | 8,238 | 0 | 80.0 | 20.0 | 0.5 | 0.0 | 0.0 | 3.8 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.0 | 12.5 | 1050 |
| learning (tuned thresholds) | 20.0 | 17.5 | 1320 |
| model-based reflex | 2.5 | 2.0 | 120 |
| simple reflex | 2.5 | 2.0 | 120 |
| utility-based (full agent) | 10.5 | 8.5 | 585 |
| utility-based, Markov durations (ablation) | 11.5 | 9.5 | 660 |
| utility-based, age-only durations (ablation) | 10.5 | 8.5 | 585 |
| utility-based, airport weather models (ablation) | 10.5 | 8.5 | 585 |
| utility-based, calibrated (ablation) | 16.5 | 14.5 | 960 |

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
| 1 h | < 1 h | 231 | 0.805 | 0.82 | 0.827 | 1.227 | 1.152 |
| 1 h | 1-2 h | 103 | 0.835 | 0.797 | 0.8 | 1.074 | 0.987 |
| 1 h | >= 2 h | 266 | 0.774 | 0.725 | 0.753 | 0.853 | 0.825 |
| 2 h | < 1 h | 230 | 0.835 | 0.824 | 0.838 | 1.284 | 1.268 |
| 2 h | 1-2 h | 102 | 0.843 | 0.801 | 0.811 | 1.253 | 1.202 |
| 2 h | >= 2 h | 266 | 0.793 | 0.734 | 0.768 | 1.159 | 1.153 |

Overall: semi-markov: log-loss 1.092, Brier 0.1138; markov: log-loss 1.129, Brier 0.1156

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.45, 45) | 58,182 | 25 |
| random_restart_hc | (0.55, 0.25, 60) | 58,129 | 32 |
| simulated_annealing | (0.5, 0.1, 45) | 57,924 | 121 |
| local_beam | (0.55, 0.25, 60) | 58,129 | 18 |
| genetic_algorithm | (0.8, 0.1, 60) | 58,023 | 51 |

Selected: **simulated_annealing** -> {'approach_min_p': 0.5, 'hold_min_p_improve': 0.1, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000, hold_penalty_per_min=0
