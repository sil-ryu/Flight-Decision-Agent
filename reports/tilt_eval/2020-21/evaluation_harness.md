# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 153, 'DIVERT': 36, 'HOLD': 11}; oracle mean cost $6,733.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| model-based reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| goal-based (TAF) | 86.5 | 17,955 | 11,222 | 199,932 | 1,188 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.5 | 18,455 | 11,722 | 213,325 | 1,688 | 1 |
| utility-based, Markov durations (ablation) | 90.0 | 8,789 | 2,056 | 29,779 | 2,056 | 0 |
| utility-based, calibrated (ablation) | 88.0 | 9,081 | 2,348 | 31,063 | 2,348 | 0 |
| utility-based, age-only durations (ablation) | 91.5 | 8,815 | 2,083 | 30,256 | 2,083 | 0 |
| utility-based, pooled weather model (ablation) | 91.0 | 8,763 | 2,030 | 29,779 | 2,030 | 0 |
| utility-based, unconditioned transitions (ablation) | 91.0 | 8,751 | 2,018 | 29,802 | 2,018 | 0 |
| utility-based (full agent) (reference) | 91.0 | 8,763 | 2,030 | 29,779 | 2,030 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 24 | 9,847 [-705, 35,926] | 9,847 [-705, 35,926] | 1.5 [-4.3, 6.9] | 0.6636 |
| model-based reflex | 24 | 9,847 [-705, 35,926] | 9,847 [-705, 35,926] | 1.5 [-4.3, 6.9] | 0.6636 |
| goal-based (TAF) | 31 | 9,192 [-1,717, 35,208] | 9,192 [-1,717, 35,208] | -4.5 [-11.1, 0.6] | 0.0225 |
| learning (tuned thresholds) | 23 | 9,692 [-830, 35,657] | 9,692 [-830, 35,657] | 1.5 [-4.3, 6.9] | 0.6476 |
| utility-based, Markov durations (ablation) | 4 | 26 [-54, 122] | 26 [-54, 122] | -1.0 [-2.4, 0.0] | 0.5 |
| utility-based, calibrated (ablation) | 18 | 318 [162, 477] | 318 [162, 477] | -3.0 [-6.8, 0.7] | 0.146 |
| utility-based, age-only durations (ablation) | 4 | 52 [-55, 162] | 52 [-55, 162] | 0.5 [-1.1, 2.4] | 1.0 |
| utility-based, pooled weather model (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, unconditioned transitions (ablation) | 1 | -12 [-42, 4] | -12 [-42, 4] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 15 | 175,455 |
| diverted, holding would have landed | 3 | 86,119 |
