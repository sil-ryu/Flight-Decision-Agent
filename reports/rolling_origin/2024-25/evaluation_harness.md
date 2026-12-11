# Evaluation harness: 200 flights on 42 storm days

Hindsight-oracle labels: {'APPROACH': 156, 'DIVERT': 34, 'HOLD': 10}; oracle mean cost $6,415.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.0 | 19,654 | 13,239 | 225,751 | 3,202 | 1 |
| model-based reflex | 93.0 | 19,550 | 13,135 | 226,096 | 3,098 | 1 |
| goal-based (TAF) | 86.5 | 18,970 | 12,555 | 215,911 | 2,517 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 83.5 | 19,452 | 13,037 | 219,569 | 3,000 | 1 |
| utility-based, Markov durations (ablation) | 89.5 | 8,304 | 1,889 | 26,710 | 1,889 | 0 |
| utility-based, calibrated (ablation) | 84.5 | 8,271 | 1,856 | 22,280 | 1,856 | 0 |
| utility-based, age-only durations (ablation) | 90.5 | 8,238 | 1,823 | 26,709 | 1,823 | 0 |
| utility-based, airport weather models (ablation) | 90.5 | 8,238 | 1,823 | 26,710 | 1,823 | 0 |
| utility-based (full agent) (reference) | 90.5 | 8,238 | 1,823 | 26,710 | 1,823 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 24 | 11,416 [407, 36,907] | 11,416 [407, 36,907] | 2.5 [-2.2, 7.5] | 0.3833 |
| model-based reflex | 22 | 11,312 [328, 36,636] | 11,312 [328, 36,636] | 2.5 [-1.8, 7.1] | 0.3593 |
| goal-based (TAF) | 28 | 10,731 [-270, 35,949] | 10,731 [-270, 35,949] | -4.0 [-7.4, -0.6] | 0.0386 |
| learning (tuned thresholds) | 32 | 11,214 [384, 36,338] | 11,214 [384, 36,338] | -7.0 [-11.2, -3.0] | 0.0013 |
| utility-based, Markov durations (ablation) | 2 | 66 [-0, 169] | 66 [-0, 169] | -1.0 [-2.5, 0.0] | 0.5 |
| utility-based, calibrated (ablation) | 17 | 33 [-578, 632] | 33 [-578, 632] | -6.0 [-11.2, -1.2] | 0.0018 |
| utility-based, age-only durations (ablation) | 4 | 0 [-80, 71] | 0 [-80, 71] | 0.0 [-1.4, 1.5] | 1.0 |
| utility-based, airport weather models (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 4 | 122,226 |
| held, should have diverted at once | 15 | 100,083 |
