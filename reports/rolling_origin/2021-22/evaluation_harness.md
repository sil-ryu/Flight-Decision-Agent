# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 144, 'DIVERT': 38, 'HOLD': 18}; oracle mean cost $7,377.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| model-based reflex | 88.5 | 21,463 | 14,086 | 223,753 | 4,052 | 1 |
| goal-based (TAF) | 86.0 | 20,302 | 12,925 | 222,006 | 2,891 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 90.0 | 20,715 | 13,338 | 223,289 | 3,304 | 1 |
| utility-based, Markov durations (ablation) | 88.5 | 9,186 | 1,808 | 22,191 | 1,808 | 0 |
| utility-based, uncalibrated (ablation) | 91.5 | 8,934 | 1,557 | 22,691 | 1,557 | 0 |
| utility-based (full agent) (reference) | 88.5 | 9,185 | 1,808 | 22,187 | 1,808 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 44 | 12,278 [674, 37,163] | 12,278 [674, 37,163] | 0.0 [-6.9, 5.9] | 1.0 |
| model-based reflex | 44 | 12,278 [674, 37,163] | 12,278 [674, 37,163] | 0.0 [-6.9, 5.9] | 1.0 |
| goal-based (TAF) | 39 | 11,117 [-395, 36,168] | 11,117 [-395, 36,168] | -2.5 [-7.0, 1.5] | 0.4049 |
| learning (tuned thresholds) | 39 | 11,531 [-64, 36,265] | 11,531 [-64, 36,265] | 1.5 [-4.1, 6.7] | 0.7201 |
| utility-based, Markov durations (ablation) | 0 | 1 [0, 2] | 1 [0, 2] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, uncalibrated (ablation) | 17 | -251 [-573, 135] | -251 [-573, 135] | 3.0 [0.0, 6.0] | 0.146 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 23 | 185,496 |
