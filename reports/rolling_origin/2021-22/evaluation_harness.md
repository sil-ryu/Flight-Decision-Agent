# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 144, 'DIVERT': 35, 'HOLD': 21}; oracle mean cost $7,890.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 87.5 | 21,463 | 13,573 | 219,245 | 3,538 | 1 |
| model-based reflex | 87.5 | 21,463 | 13,573 | 219,245 | 3,538 | 1 |
| goal-based (TAF) | 87.0 | 20,302 | 12,412 | 215,871 | 2,378 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 89.0 | 20,715 | 12,825 | 218,526 | 2,791 | 1 |
| utility-based, Markov durations (ablation) | 88.0 | 9,186 | 1,295 | 21,628 | 1,295 | 0 |
| utility-based, uncalibrated (ablation) | 91.0 | 8,934 | 1,043 | 22,627 | 1,043 | 0 |
| utility-based (full agent) (reference) | 88.0 | 9,185 | 1,294 | 21,624 | 1,294 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 44 | 12,278 [674, 37,163] | 12,278 [674, 37,163] | -0.5 [-7.9, 5.9] | 1.0 |
| model-based reflex | 44 | 12,278 [674, 37,163] | 12,278 [674, 37,163] | -0.5 [-7.9, 5.9] | 1.0 |
| goal-based (TAF) | 39 | 11,117 [-395, 36,168] | 11,117 [-395, 36,168] | -1.0 [-4.9, 2.4] | 0.8318 |
| learning (tuned thresholds) | 39 | 11,531 [-64, 36,265] | 11,531 [-64, 36,265] | 1.0 [-5.4, 6.7] | 0.8555 |
| utility-based, Markov durations (ablation) | 0 | 1 [0, 2] | 1 [0, 2] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, uncalibrated (ablation) | 17 | -251 [-573, 135] | -251 [-573, 135] | 3.0 [0.0, 6.0] | 0.146 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 22 | 168,387 |
| diverted, holding would have landed | 2 | -17,133 |
