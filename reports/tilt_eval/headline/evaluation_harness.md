# Evaluation harness: 120 flights on 24 storm days

Hindsight-oracle labels: {'APPROACH': 86, 'DIVERT': 28, 'HOLD': 6}; oracle mean cost $8,797.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| model-based reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| goal-based (TAF) | 83.3 | 11,836 | 3,039 | 37,246 | 3,039 | 0 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 84.2 | 11,720 | 2,923 | 39,051 | 2,923 | 0 |
| utility-based, Markov durations (ablation) | 88.3 | 11,670 | 2,873 | 39,058 | 2,873 | 0 |
| utility-based, calibrated (ablation) | 85.0 | 11,150 | 2,353 | 27,234 | 2,353 | 0 |
| utility-based, age-only durations (ablation) | 88.3 | 11,670 | 2,873 | 39,058 | 2,873 | 0 |
| utility-based, pooled weather model (ablation) | 90.8 | 10,648 | 1,851 | 25,160 | 1,851 | 0 |
| utility-based, unconditioned transitions (ablation) | 90.8 | 10,147 | 1,350 | 17,672 | 1,350 | 0 |
| utility-based (full agent) (reference) | 90.8 | 10,648 | 1,851 | 25,160 | 1,851 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 14 | 819 [-476, 2,026] | 819 [-476, 2,026] | 2.5 [-3.2, 7.9] | 0.5811 |
| model-based reflex | 14 | 819 [-476, 2,026] | 819 [-476, 2,026] | 2.5 [-3.2, 7.9] | 0.5811 |
| goal-based (TAF) | 22 | 1,188 [-408, 2,460] | 1,188 [-408, 2,460] | -7.5 [-16.4, 0.0] | 0.0352 |
| learning (tuned thresholds) | 18 | 1,072 [-101, 2,107] | 1,072 [-101, 2,107] | -6.7 [-13.1, 0.0] | 0.0386 |
| utility-based, Markov durations (ablation) | 7 | 1,022 [-153, 2,797] | 1,022 [-153, 2,797] | -2.5 [-5.9, 1.5] | 0.375 |
| utility-based, calibrated (ablation) | 8 | 502 [171, 781] | 502 [171, 781] | -5.8 [-8.3, -2.6] | 0.0156 |
| utility-based, age-only durations (ablation) | 7 | 1,022 [-153, 2,797] | 1,022 [-153, 2,797] | -2.5 [-5.9, 1.5] | 0.375 |
| utility-based, pooled weather model (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, unconditioned transitions (ablation) | 0 | -501 [-1,243, 0] | -501 [-1,243, 0] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 8 | 59,430 |
| diverted, holding would have landed | 2 | 53,829 |
| approached, should have diverted | 1 | 8,250 |
