# Rolling-origin evaluation over winters

Each fold trains on every earlier winter and is tested on the next one (expanding window). `headline` is the original split (test Feb-Mar 2026). Regret is against the hindsight oracle; cost differences are paired over the same flights with a block bootstrap over storm days.

| fold | flights | storm days | calibration | full agent cost $ | full agent regret $ | full agent agreement % | uncalibrated regret $ | best baseline regret $ | uncal - full cost $ [95% CI] |
|---|---|---|---|---|---|---|---|---|---|
| headline | 120 | 23 | platt n=713 | 11,517 | 1,070 | 81.7 | 1,079 | 18,288 | 9 [-656, 579] |
| 2020-21 | 200 | 50 | platt n=821 | 9,196 | 2,329 | 87.5 | 2,069 | 11,088 | -260 [-586, -23] |
| 2021-22 | 200 | 42 | platt n=792 | 9,185 | 1,294 | 88.0 | 1,043 | 12,412 | -251 [-573, 135] |
| 2022-23 | 200 | 50 | beta n=758 | 7,750 | 1,306 | 87.5 | 1,025 | 21,656 | -281 [-763, 135] |
| 2023-24 | 200 | 49 | platt n=754 | 6,684 | 900 | 87.0 | 1,146 | 1,381 | 246 [-388, 883] |
| 2024-25 | 200 | 42 | platt n=738 | 8,476 | 1,550 | 84.5 | 1,312 | 12,044 | -238 [-910, 417] |

## Pooled over the rolling folds (2020-21, 2021-22, 2022-23, 2023-24, 2024-25)

Hindsight-oracle labels: {'APPROACH': 764, 'DIVERT': 163, 'HOLD': 73}; oracle mean cost $6,783.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 91.1 | 19,266 | 12,483 | 230,202 | 2,447 | 5 |
| model-based reflex | 91.1 | 19,266 | 12,483 | 230,202 | 2,447 | 5 |
| goal-based (TAF) | 87.0 | 18,529 | 11,746 | 221,741 | 1,710 | 5 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 89.5 | 18,853 | 12,071 | 228,850 | 2,034 | 5 |
| utility-based, Markov durations (ablation) | 86.9 | 8,295 | 1,513 | 24,141 | 1,513 | 0 |
| utility-based, uncalibrated (ablation) | 90.7 | 8,102 | 1,319 | 24,864 | 1,319 | 0 |
| utility-based (full agent) (reference) | 86.9 | 8,258 | 1,476 | 23,457 | 1,476 | 0 |

### Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 188 | 11,007 [2,932, 20,968] | 11,007 [2,932, 20,968] | 4.2 [1.0, 7.4] | 0.0019 |
| model-based reflex | 188 | 11,007 [2,932, 20,968] | 11,007 [2,932, 20,968] | 4.2 [1.0, 7.4] | 0.0019 |
| goal-based (TAF) | 188 | 10,270 [2,187, 20,208] | 10,270 [2,187, 20,208] | 0.1 [-2.0, 2.3] | 1.0 |
| learning (tuned thresholds) | 164 | 10,595 [2,516, 20,592] | 10,595 [2,516, 20,592] | 2.6 [0.2, 5.0] | 0.0188 |
| utility-based, Markov durations (ablation) | 6 | 37 [-100, 219] | 37 [-100, 219] | 0.0 [-0.5, 0.5] | 1.0 |
| utility-based, uncalibrated (ablation) | 78 | -157 [-384, 77] | -157 [-384, 77] | 3.8 [2.0, 5.7] | 0.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 119 | 709,136 |
| diverted, holding would have landed | 12 | 257,394 |

