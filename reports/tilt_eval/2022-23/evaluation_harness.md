# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 154, 'DIVERT': 34, 'HOLD': 12}; oracle mean cost $6,323.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.0 | 28,533 | 22,210 | 392,069 | 2,135 | 2 |
| model-based reflex | 92.0 | 28,533 | 22,210 | 392,069 | 2,135 | 2 |
| goal-based (TAF) | 86.0 | 28,252 | 21,929 | 387,194 | 1,854 | 2 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 89.0 | 27,807 | 21,483 | 383,478 | 1,409 | 2 |
| utility-based, Markov durations (ablation) | 90.5 | 7,348 | 1,025 | 14,528 | 1,025 | 0 |
| utility-based, calibrated (ablation) | 88.5 | 7,548 | 1,225 | 15,932 | 1,225 | 0 |
| utility-based, age-only durations (ablation) | 91.5 | 7,309 | 986 | 14,524 | 986 | 0 |
| utility-based, pooled weather model (ablation) | 90.0 | 7,528 | 1,205 | 17,542 | 1,205 | 0 |
| utility-based, unconditioned transitions (ablation) | 89.0 | 7,720 | 1,397 | 20,022 | 1,397 | 0 |
| utility-based (full agent) (reference) | 89.0 | 7,718 | 1,395 | 20,000 | 1,395 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 31 | 20,815 [190, 53,151] | 20,815 [190, 53,151] | 3.0 [-3.3, 9.1] | 0.3616 |
| model-based reflex | 31 | 20,815 [190, 53,151] | 20,815 [190, 53,151] | 3.0 [-3.3, 9.1] | 0.3616 |
| goal-based (TAF) | 33 | 20,534 [-156, 52,760] | 20,534 [-156, 52,760] | -3.0 [-6.5, 0.5] | 0.2101 |
| learning (tuned thresholds) | 22 | 20,089 [-466, 52,566] | 20,089 [-466, 52,566] | 0.0 [-3.7, 3.5] | 1.0 |
| utility-based, Markov durations (ablation) | 5 | -370 [-1,162, 14] | -370 [-1,162, 14] | 1.5 [0.0, 4.2] | 0.25 |
| utility-based, calibrated (ablation) | 11 | -169 [-1,002, 305] | -169 [-1,002, 305] | -0.5 [-3.0, 2.8] | 1.0 |
| utility-based, age-only durations (ablation) | 7 | -409 [-1,200, 0] | -409 [-1,200, 0] | 2.5 [0.0, 5.7] | 0.0625 |
| utility-based, pooled weather model (ablation) | 2 | -190 [-570, 0] | -190 [-570, 0] | 1.0 [0.0, 2.6] | 0.5 |
| utility-based, unconditioned transitions (ablation) | 0 | 2 [-0, 5] | 2 [-0, 5] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 19 | 108,854 |
| diverted, holding would have landed | 3 | 95,935 |
