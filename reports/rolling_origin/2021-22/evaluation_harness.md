# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 144, 'DIVERT': 38, 'HOLD': 18}; oracle mean cost $7,377.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| model-based reflex | 87.5 | 21,184 | 13,806 | 223,807 | 3,772 | 1 |
| goal-based (TAF) | 86.0 | 20,302 | 12,925 | 222,006 | 2,891 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 90.0 | 20,715 | 13,338 | 223,289 | 3,304 | 1 |
| utility-based, Markov durations (ablation) | 92.0 | 8,806 | 1,429 | 21,064 | 1,429 | 0 |
| utility-based, calibrated (ablation) | 88.0 | 9,327 | 1,950 | 23,901 | 1,950 | 0 |
| utility-based, age-only durations (ablation) | 91.5 | 8,934 | 1,557 | 22,691 | 1,557 | 0 |
| utility-based, airport weather models (ablation) | 94.0 | 8,699 | 1,321 | 20,538 | 1,321 | 0 |
| utility-based (full agent) (reference) | 94.0 | 8,699 | 1,321 | 20,538 | 1,321 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 29 | 12,764 [1,239, 37,624] | 12,764 [1,239, 37,624] | -5.5 [-11.0, 0.0] | 0.0522 |
| model-based reflex | 25 | 12,485 [1,010, 37,354] | 12,485 [1,010, 37,354] | -6.5 [-11.4, -1.8] | 0.0106 |
| goal-based (TAF) | 31 | 11,604 [162, 36,561] | 11,604 [162, 36,561] | -8.0 [-11.6, -4.1] | 0.0004 |
| learning (tuned thresholds) | 24 | 12,017 [494, 36,785] | 12,017 [494, 36,785] | -4.0 [-8.1, 0.5] | 0.0768 |
| utility-based, Markov durations (ablation) | 7 | 107 [-29, 234] | 107 [-29, 234] | -2.0 [-4.0, 0.0] | 0.2188 |
| utility-based, calibrated (ablation) | 18 | 629 [276, 1,015] | 629 [276, 1,015] | -6.0 [-9.7, -2.0] | 0.0018 |
| utility-based, age-only durations (ablation) | 7 | 235 [2, 518] | 235 [2, 518] | -2.5 [-4.3, -0.6] | 0.0625 |
| utility-based, airport weather models (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 10 | 57,791 |
| diverted, holding would have landed | 2 | 56,530 |
