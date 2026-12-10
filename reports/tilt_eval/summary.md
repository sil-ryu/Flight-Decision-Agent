# Rolling-origin evaluation over winters

Each fold trains on every earlier winter and is tested on the next one (expanding window). `headline` is the original split (test Feb-Mar 2026). Regret is against the hindsight oracle; cost differences are paired over the same flights with a block bootstrap over storm days.

| fold | flights | storm days | calibration | hazard CV log-loss (age -> covariates) | full agent cost $ | full agent regret $ | full agent agreement % | best baseline regret $ | untilted regret $ | untilted - full cost $ [95% CI] | pooled regret $ | pooled - full cost $ [95% CI] | age-only regret $ | age-only - full cost $ [95% CI] | calibrated regret $ | calibrated - full cost $ [95% CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| headline | 120 | 24 | platt n=713 | 0.3435 -> 0.3285 | 10,648 | 1,851 | 90.8 | 2,670 | 1,350 | -501 [-1,243, 0] | 1,851 | 0 [0, 0] | 2,873 | 1,022 [-153, 2,797] | 2,353 | 502 [171, 781] |
| 2020-21 | 200 | 50 | platt n=821 | 0.3421 -> 0.3277 | 8,763 | 2,030 | 91.0 | 11,222 | 2,018 | -12 [-42, 4] | 2,030 | 0 [0, 0] | 2,083 | 52 [-55, 162] | 2,348 | 318 [162, 477] |
| 2021-22 | 200 | 42 | platt n=792 | 0.3448 -> 0.3299 | 8,697 | 1,320 | 94.0 | 12,925 | 1,321 | 1 [0, 4] | 1,321 | 1 [0, 4] | 1,499 | 179 [15, 381] | 1,910 | 590 [257, 965] |
| 2022-23 | 200 | 50 | beta n=758 | 0.3454 -> 0.3297 | 7,718 | 1,395 | 89.0 | 21,483 | 1,397 | 2 [-0, 5] | 1,205 | -190 [-570, 0] | 986 | -409 [-1,200, 0] | 1,225 | -169 [-1,002, 305] |
| 2023-24 | 200 | 49 | platt n=754 | 0.3487 -> 0.3333 | 6,751 | 1,285 | 92.5 | 1,342 | 1,285 | 0 [0, 0] | 1,285 | 0 [0, 0] | 1,272 | -13 [-44, 0] | 1,205 | -80 [-644, 460] |
| 2024-25 | 200 | 42 | platt n=738 | 0.3480 -> 0.3327 | 8,238 | 1,823 | 90.5 | 12,555 | 1,823 | 0 [0, 0] | 1,823 | 0 [0, 0] | 1,887 | 64 [-183, 403] | 1,856 | 33 [-578, 632] |

## Pooled over the rolling folds (2020-21, 2021-22, 2022-23, 2023-24, 2024-25)

Hindsight-oracle labels: {'APPROACH': 764, 'DIVERT': 171, 'HOLD': 65}; oracle mean cost $6,463.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| model-based reflex | 91.7 | 19,266 | 12,803 | 233,248 | 2,767 | 5 |
| goal-based (TAF) | 87.0 | 18,529 | 12,066 | 226,085 | 2,030 | 5 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 89.3 | 18,547 | 12,084 | 228,334 | 2,048 | 5 |
| utility-based, Markov durations (ablation) | 91.0 | 7,958 | 1,495 | 23,686 | 1,495 | 0 |
| utility-based, calibrated (ablation) | 87.4 | 8,172 | 1,709 | 23,187 | 1,709 | 0 |
| utility-based, age-only durations (ablation) | 91.6 | 8,008 | 1,545 | 24,743 | 1,545 | 0 |
| utility-based, pooled weather model (ablation) | 91.6 | 7,996 | 1,533 | 24,743 | 1,533 | 0 |
| utility-based, unconditioned transitions (ablation) | 91.4 | 8,032 | 1,569 | 25,187 | 1,569 | 0 |
| utility-based (full agent) (reference) | 91.4 | 8,033 | 1,571 | 25,177 | 1,571 | 0 |

### Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 126 | 11,232 [3,173, 21,184] | 11,232 [3,173, 21,184] | 0.3 [-2.1, 2.7] | 0.8534 |
| model-based reflex | 126 | 11,232 [3,173, 21,184] | 11,232 [3,173, 21,184] | 0.3 [-2.1, 2.7] | 0.8534 |
| goal-based (TAF) | 141 | 10,495 [2,413, 20,415] | 10,495 [2,413, 20,415] | -4.4 [-6.3, -2.6] | 0.0 |
| learning (tuned thresholds) | 124 | 10,513 [2,403, 20,421] | 10,513 [2,403, 20,421] | -2.1 [-4.1, -0.2] | 0.0186 |
| utility-based, Markov durations (ablation) | 25 | -76 [-259, 75] | -76 [-259, 75] | -0.4 [-1.3, 0.5] | 0.4807 |
| utility-based, calibrated (ablation) | 81 | 138 [-105, 360] | 138 [-105, 360] | -4.0 [-6.0, -2.1] | 0.0 |
| utility-based, age-only durations (ablation) | 20 | -25 [-189, 102] | -25 [-189, 102] | 0.2 [-0.6, 1.1] | 0.8036 |
| utility-based, pooled weather model (ablation) | 2 | -38 [-108, 1] | -38 [-108, 1] | 0.2 [0.0, 0.5] | 0.5 |
| utility-based, unconditioned transitions (ablation) | 1 | -2 [-8, 2] | -2 [-8, 2] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 18 | 555,356 |
| held, should have diverted at once | 68 | 501,156 |


## Item 8 analysis: transition rows that depend on the current conditions (ordered logit)

- **One step ahead it is a clear win.** In every fold, leave-one-winter-out, the tilted 15-minute transition rows
  beat the untilted rows in every held-out winter (headline: log-loss 0.1574 -> 0.1488, 11 of 11 winters). The
  strongest effects are the margins above minimums (ceiling: odds of worsening x0.51 per SD; visibility x0.73)
  and the dew-point spread (x0.53 per SD).
- **The agent's full forecast does not improve.** On the test winters, the 2-hour forecast that also reads the TAF
  (600 points per fold) has a higher log-loss with the tilt in 4 of 6 folds (headline 1.163 -> 1.175, 2021-22
  1.173 -> 1.198; better only in 2022-23 and 2024-25). The tilt keeps the conditions at decision time fixed for
  the whole horizon, while the conditions keep changing; the 15-minute gain does not carry to 2 hours.
- **Decisions do not improve.** Over the five rolling folds 1 of 1,000 decisions differs (-$2, CI [-8, 2]). On the
  headline test one decision differs: during the 23 Feb 2026 blizzard the tilted agent diverted from KPVD to KMHT,
  which then closed too (second diversion), where the untilted agent chose KACK; that one flight is the whole
  -$501 per flight (CI [-1,243, 0]).
- **Decision.** Off by default (`FLIGHT_ORDERED_LOGIT=0`), like the hold calibration: a better probability in
  isolation that does not pay in the full system. The model, its validation and the switch stay in the code.
- Note: the item-6 fold tuning (reports/policy_eval) ran on these tilted fold models; the tilt changes 1 decision
  in 1,000 there, so its conclusions do not depend on it.
