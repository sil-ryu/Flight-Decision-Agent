# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 144, 'DIVERT': 38, 'HOLD': 18}; oracle mean cost $7,377.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| model-based reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| goal-based (TAF) | 86.0 | 20,302 | 12,925 | 222,006 | 2,891 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 91.0 | 20,042 | 12,665 | 221,424 | 2,630 | 1 |
| utility-based, Markov durations (ablation) | 91.0 | 9,038 | 1,661 | 24,437 | 1,661 | 0 |
| utility-based, calibrated (ablation) | 88.5 | 9,288 | 1,911 | 23,901 | 1,911 | 0 |
| utility-based, age-only durations (ablation) | 91.0 | 8,960 | 1,583 | 22,691 | 1,583 | 0 |
| utility-based, pooled weather model (ablation) | 94.0 | 8,699 | 1,321 | 20,538 | 1,321 | 0 |
| utility-based (full agent) (reference) | 94.0 | 8,699 | 1,321 | 20,538 | 1,321 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 29 | 12,764 [1,239, 37,624] | 12,764 [1,239, 37,624] | -5.5 [-11.0, 0.0] | 0.0522 |
| model-based reflex | 29 | 12,764 [1,239, 37,624] | 12,764 [1,239, 37,624] | -5.5 [-11.0, 0.0] | 0.0522 |
| goal-based (TAF) | 31 | 11,604 [162, 36,561] | 11,604 [162, 36,561] | -8.0 [-11.6, -4.1] | 0.0004 |
| learning (tuned thresholds) | 21 | 11,343 [-97, 36,212] | 11,343 [-97, 36,212] | -3.0 [-6.6, 1.0] | 0.1796 |
| utility-based, Markov durations (ablation) | 9 | 340 [16, 747] | 340 [16, 747] | -3.0 [-5.7, -0.4] | 0.0703 |
| utility-based, calibrated (ablation) | 17 | 589 [257, 965] | 589 [257, 965] | -5.5 [-9.1, -1.8] | 0.0034 |
| utility-based, age-only durations (ablation) | 8 | 262 [30, 537] | 262 [30, 537] | -3.0 [-4.8, -1.1] | 0.0312 |
| utility-based, pooled weather model (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 10 | 57,791 |
| diverted, holding would have landed | 2 | 56,530 |
