# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2015-11-01 00:51:00 to 2026-02-01 00:00  
Test (all numbers below): 2026-02-01 00:00 to 2026-04-01 00:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 11,467 | 0 | 71.7 | 28.3 | 1.7 | 0.0 | 0.05 | 0.8 |
| model-based reflex | 11,467 | 0 | 71.7 | 28.3 | 1.7 | 0.0 | 0.05 | 0.8 |
| goal-based (TAF) | 11,836 | 0 | 74.2 | 25.8 | 1.7 | 0.0 | 0.07 | 7.8 |
| learning (tuned thresholds) | 11,899 | 0 | 73.3 | 26.7 | 1.7 | 0.0 | 0.05 | 6.6 |
| utility-based, Markov durations (ablation) | 10,635 | 0 | 73.3 | 26.7 | 0.0 | 0.0 | 0.02 | 5.2 |
| utility-based, calibrated (ablation) | 10,521 | 0 | 75.0 | 25.0 | 0.0 | 0.0 | 0.02 | 8.1 |
| utility-based (full agent) | 10,578 | 0 | 73.3 | 26.7 | 0.0 | 0.0 | 0.02 | 5.0 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 17.5 | 15.0 | 765 |
| learning (tuned thresholds) | 17.5 | 15.8 | 705 |
| model-based reflex | 2.5 | 2.5 | 90 |
| simple reflex | 2.5 | 2.5 | 90 |
| utility-based (full agent) | 11.7 | 10.0 | 480 |
| utility-based, Markov durations (ablation) | 12.5 | 10.8 | 510 |
| utility-based, calibrated (ablation) | 18.3 | 15.0 | 765 |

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
| 1 h | < 1 h | 253 | 0.798 | 0.793 | 0.792 | 1.155 | 1.146 |
| 1 h | 1-2 h | 122 | 0.746 | 0.736 | 0.74 | 1.005 | 1.014 |
| 1 h | >= 2 h | 225 | 0.689 | 0.683 | 0.681 | 1.003 | 1.02 |
| 2 h | < 1 h | 252 | 0.821 | 0.803 | 0.808 | 1.312 | 1.302 |
| 2 h | 1-2 h | 121 | 0.736 | 0.764 | 0.768 | 1.251 | 1.265 |
| 2 h | >= 2 h | 224 | 0.714 | 0.725 | 0.715 | 1.254 | 1.271 |

Overall: semi-markov: log-loss 1.177, Brier 0.1346; markov: log-loss 1.1724, Brier 0.1337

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
diverting if the approach is missed; or hold k x 15 min then divert), with every alternate airport in diversion
range, and keeps the cheapest. It may not start an approach the rule book bans. Its first action is the label.
Details: `flight_agent/evaluation/accuracy.py`, `reports/accuracy.json`. Paired statistics (block bootstrap over
storm days, McNemar): `reports/evaluation_harness.md`.

| agent | accuracy % | mean regret $ | CVaR95 regret $ | recall APPROACH / HOLD / DIVERT % |
|---|---|---|---|---|
| always the most common label (APPROACH) | 71.7 | - | - | - |
| simple reflex (model-based reflex identical) | 93.3 | 2,670 | 39,878 | 100 / 0 / 92.9 |
| goal-based (TAF) | 83.3 | 3,039 | 37,246 | 100 / 50 / 39.3 |
| learning (tuned thresholds) | 85.0 | 3,103 | 38,085 | 100 / 66.7 / 42.9 |
| utility-based, Markov durations (ablation) | 87.5 | 1,839 | 21,657 | 100 / 50 / 57.1 |
| utility-based, calibrated (ablation) | 85.0 | 1,724 | 17,659 | 100 / 83.3 / 39.3 |
| utility-based (full agent) | 88.3 | 1,781 | 21,657 | 100 / 50 / 60.7 |

Labels on the 120 test flights (24 storm days): APPROACH 86, DIVERT 28, HOLD 6.

## Reading the results (honest analysis)

* **Models are trained on ten winters (Nov 2015 - Jan 2026)** and come from the `headline` rolling-origin fold.
  This evaluation re-used those models without retraining (laptop run, 2026-12-10; log
  `hpc/logs/fa-headline-laptop.out`).
* **The test sample was redrawn.** The BOS 2026-03-16 22:46 METAR correction (a stray 0SM FG report, see
  `dataset/reports/data_processing_log.md` section 14) removed one LIFR start candidate, and the seeded sampler then
  drew a different set of flights: 37 of the 120 are the same as in the earlier sample. The earlier sample and its
  results are kept in `reports/rolling_origin/headline/`; the single-winter run is in `reports/single_winter_2025-26/`.
* **The oracle was corrected.** It used to divert only to the nearest airport that looked usable at the time,
  while the utility-based agent picks its alternate, so the agent could beat the "optimal" plan (negative regret;
  for example KORH 2026-02-23 15:55, where the nearest airport, KPVD, was below minimums on arrival). Every
  evaluation, including the five rolling winters, was re-scored with the fixed oracle. Costs did not change.
  The oracle is shared, so every agent's regret rose by the same amount ($605 per flight here) and the
  differences between agents are unchanged; a few oracle labels changed, which moves the agreement figures.
* **No flight in this sample ends in a fuel emergency**, so the utility-based agent's lead is small here: $889-1,322
  per flight cheaper than the baselines, with a 95% CI that excludes zero only against the learning agent
  ($1,322 [$116, $2,392]). In the earlier sample one flight (KORH, 2026-03-05, 20 min of holding fuel) took
  every baseline into an emergency and dominated the comparison. Across the five rolling winters (1,000 flights)
  the baselines had 5 emergencies, all of that kind, and the utility-based agent none; there its saving is
  $10.3k-11.0k per flight with CIs excluding zero (`reports/rolling_origin/summary.md`).
* **The reflex agents agree with the oracle most often (93.3%) but cost more.** They never hold, which is right on
  most flights; their misses are expensive (5 diversions that holding would have avoided, $137k, and 2 approaches
  that should have been diversions, $76k). Agreement and cost rank the agents differently; cost is the measure.
* **Hold calibration is off by default and stays tied here.** The calibrated ablation is $57 per flight cheaper,
  CI [-$520, $413], holds more often (18.3% of flights vs 11.7%) and agrees with the oracle 3.3 points less. Over
  the five rolling winters the uncalibrated agent was $157 per flight cheaper (CI [-$384, $77]) and agreed 4.2
  points more often (McNemar p < 0.001).
* **Semi-Markov vs Markov durations: no difference** (1 of 120 first decisions differs, $58, CI [-$9, $210]).
* **Where the full agent's regret comes from:** 10 "held, should have diverted at once" ($76k in total), 3
  "diverted, holding would have landed" ($89k) and 1 approach that should have been a diversion ($8k).
* Every look at test data, including the rolling folds and these re-runs, is logged in `reports/test_set_looks.jsonl`.
