# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 153, 'DIVERT': 36, 'HOLD': 11}; oracle mean cost $6,733.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| model-based reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| goal-based (TAF) | 86.5 | 17,955 | 11,222 | 199,932 | 1,188 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.0 | 18,653 | 11,920 | 214,400 | 1,886 | 1 |
| utility-based, Markov durations (ablation) | 87.5 | 9,130 | 2,398 | 31,586 | 2,398 | 0 |
| utility-based, uncalibrated (ablation) | 91.0 | 8,936 | 2,203 | 30,494 | 2,203 | 0 |
| utility-based (full agent) (reference) | 87.0 | 9,196 | 2,463 | 31,912 | 2,463 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 38 | 9,414 [-1,319, 35,454] | 9,414 [-1,319, 35,454] | 5.5 [-2.0, 12.3] | 0.0895 |
| model-based reflex | 38 | 9,414 [-1,319, 35,454] | 9,414 [-1,319, 35,454] | 5.5 [-2.0, 12.3] | 0.0895 |
| goal-based (TAF) | 41 | 8,759 [-2,197, 34,840] | 8,759 [-2,197, 34,840] | -0.5 [-6.2, 5.1] | 1.0 |
| learning (tuned thresholds) | 38 | 9,457 [-1,263, 35,609] | 9,457 [-1,263, 35,609] | 5.0 [-2.2, 11.4] | 0.1214 |
| utility-based, Markov durations (ablation) | 1 | -66 [-207, 0] | -66 [-207, 0] | 0.5 [0.0, 1.6] | 1.0 |
| utility-based, uncalibrated (ablation) | 14 | -260 [-586, -23] | -260 [-586, -23] | 4.0 [0.5, 8.2] | 0.0386 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 26 | 257,286 |
