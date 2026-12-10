# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 156, 'DIVERT': 34, 'HOLD': 10}; oracle mean cost $6,415.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.0 | 19,654 | 13,239 | 225,751 | 3,202 | 1 |
| model-based reflex | 93.0 | 19,654 | 13,239 | 225,751 | 3,202 | 1 |
| goal-based (TAF) | 86.5 | 18,970 | 12,555 | 215,911 | 2,517 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 83.5 | 19,452 | 13,037 | 219,569 | 3,000 | 1 |
| utility-based, Markov durations (ablation) | 84.0 | 8,410 | 1,995 | 23,584 | 1,995 | 0 |
| utility-based, uncalibrated (ablation) | 90.5 | 8,238 | 1,823 | 26,709 | 1,823 | 0 |
| utility-based (full agent) (reference) | 83.5 | 8,476 | 2,061 | 23,983 | 2,061 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 35 | 11,178 [-30, 36,561] | 11,178 [-30, 36,561] | 9.5 [2.7, 16.3] | 0.0009 |
| model-based reflex | 35 | 11,178 [-30, 36,561] | 11,178 [-30, 36,561] | 9.5 [2.7, 16.3] | 0.0009 |
| goal-based (TAF) | 38 | 10,494 [-793, 35,573] | 10,494 [-793, 35,573] | 3.0 [-2.2, 7.9] | 0.2379 |
| learning (tuned thresholds) | 27 | 10,976 [-30, 35,993] | 10,976 [-30, 35,993] | 0.0 [-3.3, 3.1] | 1.0 |
| utility-based, Markov durations (ablation) | 1 | -66 [-221, 0] | -66 [-221, 0] | 0.5 [0.0, 1.7] | 1.0 |
| utility-based, uncalibrated (ablation) | 18 | -238 [-910, 417] | -238 [-910, 417] | 7.0 [2.6, 11.5] | 0.0005 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 28 | 193,360 |
| diverted, holding would have landed | 5 | 144,879 |
