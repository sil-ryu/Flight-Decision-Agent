# Rolling-origin evaluation over winters

Each fold trains on every earlier winter and is tested on the next one (expanding window). `headline` is the original split (test Feb-Mar 2026). Regret is against the hindsight oracle; cost differences are paired over the same flights with a block bootstrap over storm days.

| fold | flights | storm days | calibration | hazard CV log-loss (age -> covariates) | full agent cost $ | full agent regret $ | full agent agreement % | best baseline regret $ | age-only regret $ | age-only - full cost $ [95% CI] | calibrated regret $ | calibrated - full cost $ [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| headline | 120 | 24 | platt n=713 | 0.3435 -> 0.3285 | 10,151 | 1,354 | 90.8 | 2,670 | 1,781 | 427 [6, 823] | 1,831 | 477 [133, 765] |
| 2020-21 | 200 | 50 | platt n=821 | 0.3421 -> 0.3277 | 8,763 | 2,030 | 91.0 | 11,222 | 2,203 | 173 [-25, 437] | 2,361 | 331 [176, 492] |
| 2021-22 | 200 | 42 | platt n=792 | 0.3448 -> 0.3299 | 8,699 | 1,321 | 94.0 | 12,925 | 1,557 | 235 [2, 518] | 1,950 | 629 [276, 1,015] |
| 2022-23 | 200 | 50 | beta n=758 | 0.3454 -> 0.3297 | 7,530 | 1,207 | 90.0 | 21,778 | 1,146 | -61 [-507, 250] | 1,203 | -4 [-450, 266] |
| 2023-24 | 200 | 49 | platt n=754 | 0.3487 -> 0.3333 | 6,751 | 1,285 | 92.5 | 1,699 | 1,464 | 179 [-47, 548] | 1,205 | -80 [-644, 460] |
| 2024-25 | 200 | 42 | platt n=738 | 0.3480 -> 0.3327 | 8,238 | 1,823 | 90.5 | 12,555 | 1,823 | 0 [-80, 71] | 1,856 | 33 [-578, 632] |

## Pooled over the rolling folds (2020-21, 2021-22, 2022-23, 2023-24, 2024-25)

Hindsight-oracle labels: {'APPROACH': 764, 'DIVERT': 171, 'HOLD': 65}; oracle mean cost $6,463.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| model-based reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| goal-based (TAF) | 87.0 | 18,529 | 12,066 | 226,085 | 2,030 | 5 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 89.5 | 18,853 | 12,390 | 231,761 | 2,354 | 5 |
| utility-based, Markov durations (ablation) | 90.4 | 8,142 | 1,679 | 25,833 | 1,679 | 0 |
| utility-based, calibrated (ablation) | 87.2 | 8,178 | 1,715 | 23,185 | 1,715 | 0 |
| utility-based, age-only durations (ablation) | 90.9 | 8,102 | 1,639 | 25,270 | 1,639 | 0 |
| utility-based (full agent) (reference) | 91.6 | 7,996 | 1,533 | 24,747 | 1,533 | 0 |

### Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 126 | 11,269 [3,205, 21,220] | 11,269 [3,205, 21,220] | 0.1 [-2.4, 2.6] | 1.0 |
| model-based reflex | 126 | 11,269 [3,205, 21,220] | 11,269 [3,205, 21,220] | 0.1 [-2.4, 2.6] | 1.0 |
| goal-based (TAF) | 139 | 10,533 [2,462, 20,460] | 10,533 [2,462, 20,460] | -4.6 [-6.5, -2.9] | 0.0 |
| learning (tuned thresholds) | 120 | 10,857 [2,778, 20,785] | 10,857 [2,778, 20,785] | -2.1 [-4.1, -0.1] | 0.0238 |
| utility-based, Markov durations (ablation) | 26 | 146 [11, 312] | 146 [11, 312] | -1.2 [-2.2, -0.3] | 0.0118 |
| utility-based, calibrated (ablation) | 81 | 182 [-27, 382] | 182 [-27, 382] | -4.4 [-6.3, -2.6] | 0.0 |
| utility-based, age-only durations (ablation) | 33 | 105 [-17, 234] | 105 [-17, 234] | -0.7 [-1.8, 0.3] | 0.21 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 17 | 525,315 |
| held, should have diverted at once | 67 | 493,391 |


## Reading the results (literature-review item 5: covariate hazard of the below-minimums state)

* **What changed.** The full agent now uses `flight_agent/w11_temporal/hazard.py`: a discrete-time logistic hazard
  of "below minimums ends in the next 15 min" given spell age, how far visibility and ceiling are below minimums,
  their 1-h trend, dew-point spread, wind, precipitation type, time of day, the TAF and shrunk airport effects.
  It replaces the age-only hazard row of the semi-Markov chain, and only while the destination is below minimums.
  Hold calibration is off (default). Each fold fitted the hazard on its own training winters; nothing else was
  retrained (models from the rolling-origin folds, laptop run 2026-12-10, logs `hpc/logs/hazard-fold-*.out`).
* **The probability is better in every fold.** Leave-one-winter-out log-loss per 15-min interval fell from
  0.342-0.349 (age only) to 0.328-0.333 (covariates), and the model was better in every held-out winter of every
  fold. Strongest effects: depth below the ceiling and visibility minimums and a TAF that expects conditions to
  lift within the hour (`reports/blm_hazard.md`).
* **The comparison isolates the hazard model.** The age-only ablation reproduces the earlier uncalibrated agent
  on all 1,000 rolling flights (same actions and costs), and the baselines are unchanged.
* **Decisions: a likely but not proven gain.** Pooled over five winters the hazard agent is $105 per flight
  cheaper than the age-only agent, 95% CI [-$17, +$234], with 33 of 1,000 first decisions different and
  agreement +0.7 points (McNemar p = 0.21). By winter: +$173, +$235 (CI excludes 0), -$61, +$179 and $0; on
  Feb-Mar 2026 +$427 [$6, $823]. Tail regret is slightly lower (CVaR95 $24,747 vs $25,270).
* **Decision.** The model is kept on by default (`FLIGHT_COVARIATE_HAZARD=0` switches it off): its probability
  is better in every held-out winter, and its decisions are never clearly worse and cheaper in most winters.
  Unlike hold calibration, which lowered agreement with the oracle, it raises agreement slightly.
* **Against the baselines** the hazard agent saves $10.5k-11.3k per flight pooled (CIs exclude zero), and
  against first-order Markov durations $146 [$11, $312].
