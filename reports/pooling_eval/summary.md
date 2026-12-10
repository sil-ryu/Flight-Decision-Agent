# Rolling-origin evaluation over winters

Each fold trains on every earlier winter and is tested on the next one (expanding window). `headline` is the original split (test Feb-Mar 2026). Regret is against the hindsight oracle; cost differences are paired over the same flights with a block bootstrap over storm days.

| fold | flights | storm days | calibration | hazard CV log-loss (age -> covariates) | full agent cost $ | full agent regret $ | full agent agreement % | best baseline regret $ | pooled regret $ | pooled - full cost $ [95% CI] | age-only regret $ | age-only - full cost $ [95% CI] | calibrated regret $ | calibrated - full cost $ [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| headline | 120 | 24 | platt n=713 | 0.3435 -> 0.3285 | 10,147 | 1,350 | 90.8 | 2,670 | 1,354 | 4 [0, 10] | 1,670 | 320 [-136, 763] | 1,853 | 502 [171, 781] |
| 2020-21 | 200 | 50 | platt n=821 | 0.3421 -> 0.3277 | 8,751 | 2,018 | 91.0 | 11,222 | 2,030 | 12 [-4, 42] | 2,165 | 147 [-16, 342] | 2,349 | 331 [168, 492] |
| 2021-22 | 200 | 42 | platt n=792 | 0.3448 -> 0.3299 | 8,699 | 1,321 | 94.0 | 12,665 | 1,321 | 0 [0, 0] | 1,583 | 262 [30, 537] | 1,911 | 589 [257, 965] |
| 2022-23 | 200 | 50 | beta n=758 | 0.3454 -> 0.3297 | 7,720 | 1,397 | 89.0 | 21,929 | 1,207 | -190 [-570, 0] | 1,286 | -111 [-518, 178] | 1,163 | -234 [-1,055, 200] |
| 2023-24 | 200 | 49 | platt n=754 | 0.3487 -> 0.3333 | 6,751 | 1,285 | 92.5 | 1,699 | 1,285 | 0 [0, 0] | 1,543 | 258 [-14, 615] | 1,205 | -80 [-644, 460] |
| 2024-25 | 200 | 42 | platt n=738 | 0.3480 -> 0.3327 | 8,238 | 1,823 | 90.5 | 12,555 | 1,823 | 0 [0, 0] | 1,797 | -26 [-92, 0] | 1,856 | 33 [-578, 632] |

## Pooled over the rolling folds (2020-21, 2021-22, 2022-23, 2023-24, 2024-25)

Hindsight-oracle labels: {'APPROACH': 764, 'DIVERT': 171, 'HOLD': 65}; oracle mean cost $6,463.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| model-based reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| goal-based (TAF) | 87.0 | 18,529 | 12,066 | 226,085 | 2,030 | 5 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.0 | 18,686 | 12,223 | 231,701 | 2,187 | 5 |
| utility-based, Markov durations (ablation) | 90.4 | 8,124 | 1,661 | 25,465 | 1,661 | 0 |
| utility-based, calibrated (ablation) | 87.5 | 8,160 | 1,697 | 23,095 | 1,697 | 0 |
| utility-based, age-only durations (ablation) | 90.8 | 8,138 | 1,675 | 25,925 | 1,675 | 0 |
| utility-based, pooled weather model (ablation) | 91.6 | 7,996 | 1,533 | 24,747 | 1,533 | 0 |
| utility-based (full agent) (reference) | 91.4 | 8,032 | 1,569 | 25,187 | 1,569 | 0 |

### Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 126 | 11,234 [3,172, 21,184] | 11,234 [3,172, 21,184] | 0.3 [-2.1, 2.7] | 0.8534 |
| model-based reflex | 126 | 11,234 [3,172, 21,184] | 11,234 [3,172, 21,184] | 0.3 [-2.1, 2.7] | 0.8534 |
| goal-based (TAF) | 141 | 10,497 [2,414, 20,417] | 10,497 [2,414, 20,417] | -4.4 [-6.3, -2.6] | 0.0 |
| learning (tuned thresholds) | 109 | 10,654 [2,573, 20,578] | 10,654 [2,573, 20,578] | 0.6 [-1.4, 2.7] | 0.5811 |
| utility-based, Markov durations (ablation) | 32 | 92 [-81, 236] | 92 [-81, 236] | -1.0 [-2.0, 0.0] | 0.0639 |
| utility-based, calibrated (ablation) | 82 | 128 [-114, 349] | 128 [-114, 349] | -3.9 [-5.9, -2.0] | 0.0 |
| utility-based, age-only durations (ablation) | 34 | 106 [-13, 229] | 106 [-13, 229] | -0.6 [-1.6, 0.4] | 0.3075 |
| utility-based, pooled weather model (ablation) | 3 | -36 [-107, 5] | -36 [-107, 5] | 0.2 [0.0, 0.5] | 0.5 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 18 | 555,356 |
| held, should have diverted at once | 68 | 498,655 |


## Item 4 analysis: per-airport weather models (partial pooling)

- **Forecast.** Leave-one-winter-out, the airport models beat the single shared model a little:
  transition log-loss 0.15743 -> 0.15633, duration hazards 0.12666 -> 0.12611 (alpha = 256 for both).
- **Decisions.** Over the five rolling folds the full agent (airport models) costs $8,032 per flight, the same agent
  with one shared model $7,996: a difference of $36 in favour of the shared model, 95% CI [-107, 5], with only
  3 of 1,000 decisions different. Folds 2021-22, 2023-24 and 2024-25 make identical decisions; the difference comes
  from a few flights in 2022-23 (-$190, CI [-570, 0]). On the headline test the airport models are $4 cheaper.
- **Check.** The shared-model ablation reproduces the item-5 agent's pooled cost ($7,996) exactly.
- **Decision (revised).** Off by default (`FLIGHT_POOLING=0`). The project's rule is that a change counts only if
  it improves decisions on held-out winters, and this one does not. A second sign: with the airport models the
  agent holds 15 minutes into freezing drizzle at KBDL on 2026-01-07 (HOLD $40,007 vs DIVERT $40,033 certainty
  equivalent, a near-tie) before diverting, $2,432 more than the shared model's immediate diversion, which is the
  hindsight-best plan. The final defaults were re-scored on every fold in `reports/final_eval/`.
