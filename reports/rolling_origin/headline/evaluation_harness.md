# Evaluation harness: 120 flights on 23 storm days

Hindsight-oracle labels: {'APPROACH': 84, 'DIVERT': 32, 'HOLD': 4}; oracle mean cost $9,782.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 94.2 | 28,735 | 18,953 | 321,200 | 2,224 | 1 |
| model-based reflex | 94.2 | 28,735 | 18,953 | 321,200 | 2,224 | 1 |
| goal-based (TAF) | 81.7 | 28,933 | 19,151 | 310,933 | 2,422 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 84.2 | 29,275 | 19,494 | 320,082 | 2,765 | 1 |
| utility-based, Markov durations (ablation) | 80.8 | 11,547 | 1,766 | 15,248 | 1,766 | 0 |
| utility-based, uncalibrated (ablation) | 87.5 | 11,526 | 1,745 | 20,658 | 1,745 | 0 |
| utility-based (full agent) (reference) | 80.8 | 11,517 | 1,736 | 15,248 | 1,736 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 29 | 17,217 [-822, 56,772] | 17,217 [-822, 56,772] | 13.3 [6.0, 22.9] | 0.0037 |
| model-based reflex | 29 | 17,217 [-822, 56,772] | 17,217 [-822, 56,772] | 13.3 [6.0, 22.9] | 0.0037 |
| goal-based (TAF) | 31 | 17,415 [-351, 56,757] | 17,415 [-351, 56,757] | 0.8 [-3.2, 6.1] | 1.0 |
| learning (tuned thresholds) | 23 | 17,758 [-157, 57,344] | 17,758 [-157, 57,344] | 3.3 [0.0, 7.1] | 0.424 |
| utility-based, Markov durations (ablation) | 1 | 30 [0, 76] | 30 [0, 76] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, uncalibrated (ablation) | 14 | 9 [-656, 579] | 9 [-656, 579] | 6.7 [2.5, 12.3] | 0.0386 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 23 | 170,759 |
