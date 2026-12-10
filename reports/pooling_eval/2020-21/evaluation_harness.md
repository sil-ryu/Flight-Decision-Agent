# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 153, 'DIVERT': 36, 'HOLD': 11}; oracle mean cost $6,733.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| model-based reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| goal-based (TAF) | 86.5 | 17,955 | 11,222 | 199,932 | 1,188 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.5 | 18,455 | 11,722 | 213,325 | 1,688 | 1 |
| utility-based, Markov durations (ablation) | 90.5 | 8,925 | 2,192 | 30,518 | 2,192 | 0 |
| utility-based, calibrated (ablation) | 88.0 | 9,082 | 2,349 | 31,086 | 2,349 | 0 |
| utility-based, age-only durations (ablation) | 91.5 | 8,898 | 2,165 | 30,518 | 2,165 | 0 |
| utility-based, pooled weather model (ablation) | 91.0 | 8,763 | 2,030 | 29,779 | 2,030 | 0 |
| utility-based (full agent) (reference) | 91.0 | 8,751 | 2,018 | 29,802 | 2,018 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 24 | 9,859 [-693, 35,948] | 9,859 [-693, 35,948] | 1.5 [-4.3, 6.9] | 0.6636 |
| model-based reflex | 24 | 9,859 [-693, 35,948] | 9,859 [-693, 35,948] | 1.5 [-4.3, 6.9] | 0.6636 |
| goal-based (TAF) | 31 | 9,204 [-1,702, 35,220] | 9,204 [-1,702, 35,220] | -4.5 [-11.1, 0.6] | 0.0225 |
| learning (tuned thresholds) | 23 | 9,704 [-817, 35,667] | 9,704 [-817, 35,667] | 1.5 [-4.3, 6.9] | 0.6476 |
| utility-based, Markov durations (ablation) | 8 | 173 [27, 359] | 173 [27, 359] | -0.5 [-3.1, 2.1] | 1.0 |
| utility-based, calibrated (ablation) | 19 | 331 [168, 492] | 331 [168, 492] | -3.0 [-6.8, 0.7] | 0.146 |
| utility-based, age-only durations (ablation) | 9 | 147 [-16, 342] | 147 [-16, 342] | 0.5 [-2.2, 3.1] | 1.0 |
| utility-based, pooled weather model (ablation) | 1 | 12 [-4, 42] | 12 [-4, 42] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 15 | 172,830 |
| diverted, holding would have landed | 3 | 86,119 |
