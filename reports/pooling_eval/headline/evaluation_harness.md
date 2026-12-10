# Evaluation harness: 120 flights on 24 storm days

Hindsight-oracle labels: {'APPROACH': 86, 'DIVERT': 28, 'HOLD': 6}; oracle mean cost $8,797.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| model-based reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| goal-based (TAF) | 83.3 | 11,836 | 3,039 | 37,246 | 3,039 | 0 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 84.2 | 12,281 | 3,485 | 42,798 | 3,485 | 0 |
| utility-based, Markov durations (ablation) | 88.3 | 11,225 | 2,428 | 31,457 | 2,428 | 0 |
| utility-based, calibrated (ablation) | 85.0 | 10,649 | 1,853 | 19,809 | 1,853 | 0 |
| utility-based, age-only durations (ablation) | 89.2 | 10,467 | 1,670 | 21,657 | 1,670 | 0 |
| utility-based, pooled weather model (ablation) | 90.8 | 10,151 | 1,354 | 17,672 | 1,354 | 0 |
| utility-based (full agent) (reference) | 90.8 | 10,147 | 1,350 | 17,672 | 1,350 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 14 | 1,320 [-476, 3,219] | 1,320 [-476, 3,219] | 2.5 [-3.2, 7.9] | 0.5811 |
| model-based reflex | 14 | 1,320 [-476, 3,219] | 1,320 [-476, 3,219] | 2.5 [-3.2, 7.9] | 0.5811 |
| goal-based (TAF) | 22 | 1,689 [-407, 3,615] | 1,689 [-407, 3,615] | -7.5 [-16.4, 0.0] | 0.0352 |
| learning (tuned thresholds) | 18 | 2,135 [370, 3,847] | 2,135 [370, 3,847] | -6.7 [-13.8, -1.7] | 0.0215 |
| utility-based, Markov durations (ablation) | 5 | 1,078 [2, 2,223] | 1,078 [2, 2,223] | -2.5 [-5.7, 1.0] | 0.375 |
| utility-based, calibrated (ablation) | 8 | 502 [171, 781] | 502 [171, 781] | -5.8 [-8.3, -2.6] | 0.0156 |
| utility-based, age-only durations (ablation) | 4 | 320 [-136, 763] | 320 [-136, 763] | -1.7 [-4.3, 1.7] | 0.625 |
| utility-based, pooled weather model (ablation) | 0 | 4 [0, 10] | 4 [0, 10] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 8 | 59,430 |
| diverted, holding would have landed | 2 | 53,829 |
| approached, should have diverted | 1 | 8,250 |
