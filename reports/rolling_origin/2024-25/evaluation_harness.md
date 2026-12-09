# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 156, 'DIVERT': 30, 'HOLD': 14}; oracle mean cost $6,926.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 91.0 | 19,654 | 12,728 | 219,919 | 2,691 | 1 |
| model-based reflex | 91.0 | 19,654 | 12,728 | 219,919 | 2,691 | 1 |
| goal-based (TAF) | 85.5 | 18,970 | 12,044 | 208,782 | 2,006 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 84.5 | 19,452 | 12,526 | 212,772 | 2,489 | 1 |
| utility-based, Markov durations (ablation) | 85.0 | 8,410 | 1,484 | 23,277 | 1,484 | 0 |
| utility-based, uncalibrated (ablation) | 89.5 | 8,238 | 1,312 | 25,768 | 1,312 | 0 |
| utility-based (full agent) (reference) | 84.5 | 8,476 | 1,550 | 23,755 | 1,550 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 35 | 11,178 [-30, 36,561] | 11,178 [-30, 36,561] | 6.5 [0.4, 14.0] | 0.0294 |
| model-based reflex | 35 | 11,178 [-30, 36,561] | 11,178 [-30, 36,561] | 6.5 [0.4, 14.0] | 0.0294 |
| goal-based (TAF) | 38 | 10,494 [-793, 35,573] | 10,494 [-793, 35,573] | 1.0 [-3.5, 6.0] | 0.8145 |
| learning (tuned thresholds) | 27 | 10,976 [-30, 35,993] | 10,976 [-30, 35,993] | 0.0 [-3.1, 3.2] | 1.0 |
| utility-based, Markov durations (ablation) | 1 | -66 [-221, 0] | -66 [-221, 0] | 0.5 [0.0, 1.7] | 1.0 |
| utility-based, uncalibrated (ablation) | 18 | -238 [-910, 417] | -238 [-910, 417] | 5.0 [0.9, 9.9] | 0.0213 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 6 | 140,886 |
| held, should have diverted at once | 25 | 102,350 |
