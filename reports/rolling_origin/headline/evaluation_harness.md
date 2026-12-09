# Evaluation harness: 120 flights on 23 storm days

Hindsight-oracle labels: {'APPROACH': 84, 'DIVERT': 31, 'HOLD': 5}; oracle mean cost $10,447.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 28,735 | 18,288 | 312,324 | 1,559 | 1 |
| model-based reflex | 93.3 | 28,735 | 18,288 | 312,324 | 1,559 | 1 |
| goal-based (TAF) | 82.5 | 28,933 | 18,486 | 304,254 | 1,757 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 85.0 | 29,275 | 18,828 | 311,127 | 2,099 | 1 |
| utility-based, Markov durations (ablation) | 81.7 | 11,547 | 1,100 | 14,157 | 1,100 | 0 |
| utility-based, uncalibrated (ablation) | 88.3 | 11,526 | 1,079 | 19,908 | 1,079 | 0 |
| utility-based (full agent) (reference) | 81.7 | 11,517 | 1,070 | 14,157 | 1,070 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 29 | 17,217 [-822, 56,772] | 17,217 [-822, 56,772] | 11.7 [5.1, 20.2] | 0.0125 |
| model-based reflex | 29 | 17,217 [-822, 56,772] | 17,217 [-822, 56,772] | 11.7 [5.1, 20.2] | 0.0125 |
| goal-based (TAF) | 31 | 17,415 [-351, 56,757] | 17,415 [-351, 56,757] | 0.8 [-3.2, 6.1] | 1.0 |
| learning (tuned thresholds) | 23 | 17,758 [-157, 57,344] | 17,758 [-157, 57,344] | 3.3 [0.0, 7.1] | 0.424 |
| utility-based, Markov durations (ablation) | 1 | 30 [0, 76] | 30 [0, 76] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, uncalibrated (ablation) | 14 | 9 [-656, 579] | 9 [-656, 579] | 6.7 [2.5, 12.3] | 0.0386 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 22 | 89,659 |
