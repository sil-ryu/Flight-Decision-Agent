# Evaluation harness: 120 flights on 24 storm days

Hindsight-oracle labels: {'APPROACH': 86, 'DIVERT': 28, 'HOLD': 6}; oracle mean cost $8,797.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| model-based reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| goal-based (TAF) | 83.3 | 11,836 | 3,039 | 37,246 | 3,039 | 0 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 85.0 | 11,899 | 3,103 | 38,085 | 3,103 | 0 |
| utility-based, Markov durations (ablation) | 87.5 | 10,635 | 1,839 | 21,657 | 1,839 | 0 |
| utility-based, calibrated (ablation) | 85.8 | 10,627 | 1,831 | 19,809 | 1,831 | 0 |
| utility-based, age-only durations (ablation) | 88.3 | 10,578 | 1,781 | 21,657 | 1,781 | 0 |
| utility-based, airport weather models (ablation) | 90.8 | 10,147 | 1,350 | 17,672 | 1,350 | 0 |
| utility-based (full agent) (reference) | 90.8 | 10,151 | 1,354 | 17,672 | 1,354 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 14 | 1,316 [-476, 3,209] | 1,316 [-476, 3,209] | 2.5 [-3.2, 7.9] | 0.5811 |
| model-based reflex | 14 | 1,316 [-476, 3,209] | 1,316 [-476, 3,209] | 2.5 [-3.2, 7.9] | 0.5811 |
| goal-based (TAF) | 22 | 1,685 [-407, 3,604] | 1,685 [-407, 3,604] | -7.5 [-16.4, 0.0] | 0.0352 |
| learning (tuned thresholds) | 15 | 1,749 [213, 3,177] | 1,749 [213, 3,177] | -5.8 [-12.9, -0.9] | 0.0156 |
| utility-based, Markov durations (ablation) | 4 | 485 [80, 859] | 485 [80, 859] | -3.3 [-5.6, -1.0] | 0.125 |
| utility-based, calibrated (ablation) | 7 | 477 [133, 765] | 477 [133, 765] | -5.0 [-7.9, -1.7] | 0.0312 |
| utility-based, age-only durations (ablation) | 5 | 427 [6, 823] | 427 [6, 823] | -2.5 [-4.5, 0.0] | 0.375 |
| utility-based, airport weather models (ablation) | 0 | -4 [-10, 0] | -4 [-10, 0] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 8 | 59,915 |
| diverted, holding would have landed | 2 | 53,829 |
| approached, should have diverted | 1 | 8,250 |
