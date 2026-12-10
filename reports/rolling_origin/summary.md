# Rolling-origin evaluation over winters

Each fold trains on every earlier winter and is tested on the next one (expanding window). `headline` is the original split (test Feb-Mar 2026). Regret is against the hindsight oracle; cost differences are paired over the same flights with a block bootstrap over storm days.

| fold | flights | storm days | calibration | full agent cost $ | full agent regret $ | full agent agreement % | uncalibrated regret $ | best baseline regret $ | uncal - full cost $ [95% CI] |
|---|---|---|---|---|---|---|---|---|---|
| headline | 120 | 23 | platt n=713 | 11,517 | 1,736 | 80.8 | 1,745 | 18,953 | 9 [-656, 579] |
| 2020-21 | 200 | 50 | platt n=821 | 9,196 | 2,463 | 87.0 | 2,203 | 11,222 | -260 [-586, -23] |
| 2021-22 | 200 | 42 | platt n=792 | 9,185 | 1,808 | 88.5 | 1,557 | 12,925 | -251 [-573, 135] |
| 2022-23 | 200 | 50 | beta n=758 | 7,750 | 1,427 | 87.5 | 1,146 | 21,778 | -281 [-763, 135] |
| 2023-24 | 200 | 49 | platt n=754 | 6,684 | 1,218 | 87.0 | 1,464 | 1,699 | 246 [-388, 883] |
| 2024-25 | 200 | 42 | platt n=738 | 8,476 | 2,061 | 83.5 | 1,823 | 12,555 | -238 [-910, 417] |

## Pooled over the rolling folds (2020-21, 2021-22, 2022-23, 2023-24, 2024-25)

Hindsight-oracle labels: {'APPROACH': 764, 'DIVERT': 171, 'HOLD': 65}; oracle mean cost $6,463.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| model-based reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| goal-based (TAF) | 87.0 | 18,529 | 12,066 | 226,085 | 2,030 | 5 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 89.5 | 18,853 | 12,390 | 231,761 | 2,354 | 5 |
| utility-based, Markov durations (ablation) | 86.7 | 8,295 | 1,832 | 24,632 | 1,832 | 0 |
| utility-based, uncalibrated (ablation) | 90.9 | 8,102 | 1,639 | 25,270 | 1,639 | 0 |
| utility-based (full agent) (reference) | 86.7 | 8,258 | 1,795 | 23,930 | 1,795 | 0 |

### Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 188 | 11,007 [2,932, 20,968] | 11,007 [2,932, 20,968] | 5.0 [1.7, 8.3] | 0.0002 |
| model-based reflex | 188 | 11,007 [2,932, 20,968] | 11,007 [2,932, 20,968] | 5.0 [1.7, 8.3] | 0.0002 |
| goal-based (TAF) | 188 | 10,270 [2,187, 20,208] | 10,270 [2,187, 20,208] | 0.3 [-2.0, 2.6] | 0.8392 |
| learning (tuned thresholds) | 164 | 10,595 [2,516, 20,592] | 10,595 [2,516, 20,592] | 2.8 [0.4, 5.2] | 0.0111 |
| utility-based, Markov durations (ablation) | 6 | 37 [-100, 219] | 37 [-100, 219] | 0.0 [-0.5, 0.5] | 1.0 |
| utility-based, uncalibrated (ablation) | 78 | -157 [-384, 77] | -157 [-384, 77] | 4.2 [2.4, 6.1] | 0.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 124 | 925,196 |
| diverted, holding would have landed | 9 | 278,520 |

