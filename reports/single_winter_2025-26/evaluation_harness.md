# Evaluation harness: 120 test flights on 23 storm days

Hindsight-oracle labels: {'APPROACH': 84, 'DIVERT': 31, 'HOLD': 5}; oracle mean cost $10,447.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 28,735 | 18,288 | 312,324 | 1,559 | 1 |
| model-based reflex | 93.3 | 28,735 | 18,288 | 312,324 | 1,559 | 1 |
| goal-based (TAF) | 82.5 | 28,933 | 18,486 | 304,254 | 1,757 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 91.7 | 28,778 | 18,331 | 312,324 | 1,602 | 1 |
| utility-based, Markov durations (ablation) | 80.8 | 11,438 | 991 | 14,157 | 991 | 0 |
| utility-based, uncalibrated (ablation) | 88.3 | 11,895 | 1,448 | 27,997 | 1,448 | 0 |
| utility-based (full agent) (reference) | 81.7 | 11,547 | 1,100 | 14,157 | 1,100 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 29 | 17,187 [-822, 56,772] | 17,187 [-822, 56,772] | 11.7 [5.1, 20.2] | 0.0125 |
| model-based reflex | 29 | 17,187 [-822, 56,772] | 17,187 [-822, 56,772] | 11.7 [5.1, 20.2] | 0.0125 |
| goal-based (TAF) | 31 | 17,385 [-351, 56,733] | 17,385 [-351, 56,733] | 0.8 [-3.2, 6.1] | 1.0 |
| learning (tuned thresholds) | 28 | 17,231 [-771, 56,818] | 17,231 [-771, 56,818] | 10.0 [3.0, 18.5] | 0.029 |
| utility-based, Markov durations (ablation) | 1 | -109 [-375, 0] | -109 [-375, 0] | -0.8 [-2.9, 0.0] | 1.0 |
| utility-based, uncalibrated (ablation) | 17 | 348 [-568, 1,459] | 348 [-568, 1,459] | 6.7 [3.1, 11.1] | 0.0386 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 22 | 93,260 |
