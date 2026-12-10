# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 144, 'DIVERT': 38, 'HOLD': 18}; oracle mean cost $7,377.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| model-based reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| goal-based (TAF) | 86.0 | 20,302 | 12,925 | 222,006 | 2,891 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 86.5 | 20,501 | 13,124 | 225,515 | 3,090 | 1 |
| utility-based, Markov durations (ablation) | 92.5 | 8,830 | 1,453 | 21,751 | 1,453 | 0 |
| utility-based, calibrated (ablation) | 88.5 | 9,287 | 1,910 | 23,905 | 1,910 | 0 |
| utility-based, age-only durations (ablation) | 92.0 | 8,876 | 1,499 | 21,946 | 1,499 | 0 |
| utility-based, pooled weather model (ablation) | 94.0 | 8,699 | 1,321 | 20,538 | 1,321 | 0 |
| utility-based, unconditioned transitions (ablation) | 94.0 | 8,699 | 1,321 | 20,538 | 1,321 | 0 |
| utility-based (full agent) (reference) | 94.0 | 8,697 | 1,320 | 20,538 | 1,320 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 29 | 12,766 [1,240, 37,625] | 12,766 [1,240, 37,625] | -5.5 [-11.0, 0.0] | 0.0522 |
| model-based reflex | 29 | 12,766 [1,240, 37,625] | 12,766 [1,240, 37,625] | -5.5 [-11.0, 0.0] | 0.0522 |
| goal-based (TAF) | 31 | 11,605 [163, 36,561] | 11,605 [163, 36,561] | -8.0 [-11.6, -4.1] | 0.0004 |
| learning (tuned thresholds) | 28 | 11,804 [183, 36,615] | 11,804 [183, 36,615] | -7.5 [-11.9, -3.2] | 0.0003 |
| utility-based, Markov durations (ablation) | 6 | 133 [-36, 363] | 133 [-36, 363] | -1.5 [-4.1, 0.8] | 0.375 |
| utility-based, calibrated (ablation) | 17 | 590 [257, 965] | 590 [257, 965] | -5.5 [-9.1, -1.8] | 0.0034 |
| utility-based, age-only durations (ablation) | 4 | 179 [15, 381] | 179 [15, 381] | -2.0 [-3.8, -0.5] | 0.125 |
| utility-based, pooled weather model (ablation) | 0 | 1 [0, 4] | 1 [0, 4] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, unconditioned transitions (ablation) | 0 | 1 [0, 4] | 1 [0, 4] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 10 | 57,791 |
| diverted, holding would have landed | 2 | 56,530 |
