# Evaluation harness: 120 flights on 23 storm days

Hindsight-oracle labels: {'APPROACH': 84, 'DIVERT': 31, 'HOLD': 5}; oracle mean cost $10,447.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 28,735 | 18,288 | 312,324 | 1,559 | 1 |
| model-based reflex | 93.3 | 28,735 | 18,288 | 312,324 | 1,559 | 1 |
| goal-based (TAF) | 82.5 | 28,933 | 18,486 | 304,254 | 1,757 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 85.0 | 29,275 | 18,828 | 311,127 | 2,099 | 1 |
| utility-based, Markov durations (ablation) | 87.5 | 11,522 | 1,075 | 19,908 | 1,075 | 0 |
| utility-based, calibrated (ablation) | 81.7 | 11,517 | 1,070 | 14,157 | 1,070 | 0 |
| utility-based (full agent) (reference) | 88.3 | 11,526 | 1,079 | 19,908 | 1,079 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 17 | 17,208 [-551, 56,926] | 17,208 [-551, 56,926] | 5.0 [-1.7, 12.5] | 0.2101 |
| model-based reflex | 17 | 17,208 [-551, 56,926] | 17,208 [-551, 56,926] | 5.0 [-1.7, 12.5] | 0.2101 |
| goal-based (TAF) | 23 | 17,406 [24, 56,891] | 17,406 [24, 56,891] | -5.8 [-12.8, 0.9] | 0.0654 |
| learning (tuned thresholds) | 11 | 17,749 [81, 57,316] | 17,749 [81, 57,316] | -3.3 [-7.9, 0.0] | 0.125 |
| utility-based, Markov durations (ablation) | 2 | -4 [-81, 59] | -4 [-81, 59] | -0.8 [-2.7, 0.0] | 1.0 |
| utility-based, calibrated (ablation) | 14 | -9 [-579, 656] | -9 [-579, 656] | -6.7 [-12.3, -2.5] | 0.0386 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 12 | 86,229 |
| diverted, holding would have landed | 2 | 61,745 |
