# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2026-02-01 00:00  
Test (all numbers below): 2026-02-01 00:00 to 2026-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 28,735 | 0 | 70.0 | 29.2 | 1.7 | 0.83 | 0.05 | 0.8 |
| model-based reflex | 28,735 | 0 | 70.0 | 29.2 | 1.7 | 0.83 | 0.05 | 0.8 |
| goal-based (TAF) | 28,933 | 0 | 71.7 | 27.5 | 0.8 | 0.83 | 0.05 | 8.2 |
| learning (tuned thresholds) | 29,275 | 0 | 70.8 | 28.3 | 1.7 | 0.83 | 0.05 | 5.6 |
| utility-based, Markov durations (ablation) | 11,547 | 0 | 72.5 | 27.5 | 0.0 | 0.0 | 0.0 | 8.6 |
| utility-based, uncalibrated (ablation) | 11,526 | 0 | 70.8 | 29.2 | 0.0 | 0.0 | 0.0 | 5.0 |
| utility-based (full agent) | 11,517 | 0 | 72.5 | 27.5 | 0.0 | 0.0 | 0.0 | 8.5 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 18.3 | 15.8 | 885 |
| learning (tuned thresholds) | 15.8 | 14.2 | 630 |
| model-based reflex | 2.5 | 1.7 | 60 |
| simple reflex | 2.5 | 1.7 | 60 |
| utility-based (full agent) | 22.5 | 20.0 | 930 |
| utility-based, Markov durations (ablation) | 22.5 | 20.0 | 945 |
| utility-based, uncalibrated (ablation) | 12.5 | 11.7 | 585 |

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
| 1 h | < 1 h | 258 | 0.806 | 0.791 | 0.791 | 1.103 | 1.095 |
| 1 h | 1-2 h | 108 | 0.769 | 0.734 | 0.738 | 1.032 | 1.033 |
| 1 h | >= 2 h | 234 | 0.675 | 0.68 | 0.679 | 1.048 | 1.055 |
| 2 h | < 1 h | 257 | 0.817 | 0.804 | 0.809 | 1.277 | 1.262 |
| 2 h | 1-2 h | 107 | 0.776 | 0.764 | 0.767 | 1.256 | 1.263 |
| 2 h | >= 2 h | 232 | 0.711 | 0.722 | 0.712 | 1.269 | 1.287 |

Overall: semi-markov: log-loss 1.1698, Brier 0.1278; markov: log-loss 1.1691, Brier 0.1266

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.3, 45) | 8,779 | 7 |
| random_restart_hc | (0.55, 0.15, 45) | 8,468 | 51 |
| simulated_annealing | (0.5, 0.3, 45) | 8,779 | 121 |
| local_beam | (0.55, 0.15, 45) | 8,468 | 62 |
| genetic_algorithm | (0.3, 0.1, 15) | 8,714 | 46 |

Selected: **random_restart_hc** -> {'approach_min_p': 0.55, 'hold_min_p_improve': 0.15, 'max_hold_min': 45}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000

## Decision accuracy (first action vs a hindsight oracle)

The oracle knows the weather that actually happened. It tries every legal plan (hold k x 15 min then approach,
diverting if the approach is missed; or hold k x 15 min then divert) and keeps the cheapest; it may not start an
approach the rule book bans. Its first action is the label. Details: `flight_agent/evaluation/accuracy.py`,
`reports/accuracy.json`. Paired statistics (block bootstrap over storm days, McNemar): `reports/evaluation_harness.md`.

| agent | accuracy % | mean regret $ | CVaR95 regret $ | recall APPROACH / HOLD / DIVERT % |
|---|---|---|---|---|
| always the most common label (APPROACH) | 70.0 | - | - | - |
| simple reflex | 93.3 | 18,288 | 312,324 | 100 / 0 / 90.3 |
| learning (tuned thresholds) | 85.0 | 18,828 | 311,127 | 100 / 60 / 48.4 |
| goal-based (TAF) | 82.5 | 18,486 | 304,254 | 100 / 60 / 38.7 |
| utility-based, Markov durations (ablation) | 81.7 | 1,100 | 14,157 | 100 / 100 / 29.0 |
| utility-based, uncalibrated (ablation) | 88.3 | 1,079 | 19,908 | 100 / 60 / 61.3 |
| utility-based (full agent) | 81.7 | 1,070 | 14,157 | 100 / 100 / 29.0 |

Labels on the 120 test flights (23 storm days): APPROACH 84, DIVERT 31, HOLD 5.

## Reading the results (honest analysis)

* **This run trains on ten winters (Nov 2015 - Jan 2026)**, not one. The test flights are the same 120 as in
  the single-winter run, which is archived with its analysis in `reports/single_winter_2025-26/` (models in
  `dataset/data/processed/single_winter_2025-26/`). Training and evaluation ran on the ISU HPC as the `headline`
  fold of the rolling-origin array (Slurm job 65912_0, 4 CPUs, 56 min).
* **More data fixed most of what calibration was fixing.** With one winter the planner's raw P(land | hold) on
  approach-banned decisions was worse than the base rate (log-loss 0.477 vs 0.468). With ten winters, on 713 such
  decisions (base rate 0.17), it is clearly better: CV log-loss 0.389 vs 0.462. Platt scaling still wins the
  grouped CV, but only just (0.378), and it is a milder map (0.1% -> 1.1%, 1% -> 4.4%, 50% -> 41%).
* **On the headline flights calibration no longer changes the cost.** The uncalibrated agent's regret fell from
  $1,448 (one winter) to $1,079 (ten winters), and the calibrated agent's from $1,100 to $1,070. Paired difference
  $9 per flight, 95% CI [-$656, +$579]. Calibration still costs agreement (88.3% -> 81.7%, McNemar p = 0.039) and
  still lowers tail regret (CVaR95 $19,908 -> $14,157).
* **Over five more test winters calibration does not pay** (`reports/rolling_origin/summary.md`, 1,000 flights on
  233 storm days). The uncalibrated agent is cheaper in four of five winters, by $157 per flight pooled, CI
  [-$384, +$77]; agreement is 3.8 points higher without calibration (CI [2.0, 5.7], McNemar p < 0.001). Tail regret
  is about the same (CVaR95 $24,864 vs $23,457). The single-winter benefit of calibration was mostly a small-data
  effect.
* **The utility-based agent's advantage over the baselines does hold across winters.** Pooled over the five rolling
  winters it saves $10,270-11,007 per flight against every baseline (CIs exclude zero). The baselines reach
  fuel emergencies on 5 of 1,000 flights; the utility-based agents on none. Without emergencies baseline regret is
  $1,710-2,447 per flight vs $1,476 for the full agent. In 2023-24, a winter with no baseline emergency, the gap
  shrinks to $1,381 vs $900.
* **Semi-Markov vs Markov durations: still no difference.** On the headline flights they differ on 1 of 120
  decisions ($30, CI [$0, $76]); pooled, on 6 of 1,000 ($37, CI [-$100, $219]).
* **Where regret comes from.** Pooled, 119 misses are "held, should have diverted at once" ($709k in total) and
  12 are "diverted, holding would have landed" ($257k). On the headline flights all 22 misses are the first kind
  ($90k).
* Every look at test data, including the rolling folds, is logged in `reports/test_set_looks.jsonl`.
