# Evaluation harness: 200 flights on 49 storm days

Hindsight-oracle labels: {'APPROACH': 157, 'DIVERT': 29, 'HOLD': 14}; oracle mean cost $5,784.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 8,068 | 2,283 | 32,731 | 2,283 | 0 |
| model-based reflex | 92.5 | 8,068 | 2,283 | 32,731 | 2,283 | 0 |
| goal-based (TAF) | 90.0 | 7,165 | 1,381 | 20,838 | 1,381 | 0 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 91.5 | 7,344 | 1,560 | 24,292 | 1,560 | 0 |
| utility-based, Markov durations (ablation) | 87.0 | 6,684 | 900 | 16,364 | 900 | 0 |
| utility-based, uncalibrated (ablation) | 91.5 | 6,930 | 1,146 | 23,638 | 1,146 | 0 |
| utility-based (full agent) (reference) | 87.0 | 6,684 | 900 | 16,364 | 900 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 36 | 1,383 [124, 2,726] | 1,383 [124, 2,726] | 5.5 [-0.9, 12.6] | 0.0895 |
| model-based reflex | 36 | 1,383 [124, 2,726] | 1,383 [124, 2,726] | 5.5 [-0.9, 12.6] | 0.0895 |
| goal-based (TAF) | 33 | 481 [-432, 1,498] | 481 [-432, 1,498] | 3.0 [-1.4, 7.7] | 0.2632 |
| learning (tuned thresholds) | 29 | 659 [-365, 1,746] | 659 [-365, 1,746] | 4.5 [0.6, 8.9] | 0.0636 |
| utility-based, Markov durations (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, uncalibrated (ablation) | 20 | 246 [-388, 883] | 246 [-388, 883] | 4.5 [0.5, 9.6] | 0.0636 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 24 | 79,224 |
| diverted, holding would have landed | 2 | 67,624 |
