# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 153, 'DIVERT': 35, 'HOLD': 12}; oracle mean cost $6,867.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 18,610 | 11,743 | 213,824 | 1,709 | 1 |
| model-based reflex | 92.5 | 18,610 | 11,743 | 213,824 | 1,709 | 1 |
| goal-based (TAF) | 86.5 | 17,955 | 11,088 | 199,280 | 1,053 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.0 | 18,653 | 11,786 | 214,362 | 1,751 | 1 |
| utility-based, Markov durations (ablation) | 88.0 | 9,130 | 2,263 | 31,351 | 2,263 | 0 |
| utility-based, uncalibrated (ablation) | 91.5 | 8,936 | 2,069 | 30,321 | 2,069 | 0 |
| utility-based (full agent) (reference) | 87.5 | 9,196 | 2,329 | 31,737 | 2,329 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 38 | 9,414 [-1,319, 35,454] | 9,414 [-1,319, 35,454] | 5.0 [-2.3, 11.5] | 0.1325 |
| model-based reflex | 38 | 9,414 [-1,319, 35,454] | 9,414 [-1,319, 35,454] | 5.0 [-2.3, 11.5] | 0.1325 |
| goal-based (TAF) | 41 | 8,759 [-2,197, 34,840] | 8,759 [-2,197, 34,840] | -1.0 [-6.3, 3.9] | 0.8145 |
| learning (tuned thresholds) | 38 | 9,457 [-1,263, 35,609] | 9,457 [-1,263, 35,609] | 4.5 [-2.5, 10.7] | 0.1755 |
| utility-based, Markov durations (ablation) | 1 | -66 [-207, 0] | -66 [-207, 0] | 0.5 [0.0, 1.6] | 1.0 |
| utility-based, uncalibrated (ablation) | 14 | -260 [-586, -23] | -260 [-586, -23] | 4.0 [0.5, 8.2] | 0.0386 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 25 | 230,121 |
