# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 153, 'DIVERT': 36, 'HOLD': 11}; oracle mean cost $6,733.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 18,610 | 11,878 | 213,862 | 1,843 | 1 |
| model-based reflex | 92.0 | 18,343 | 11,610 | 211,085 | 1,576 | 1 |
| goal-based (TAF) | 86.5 | 17,955 | 11,222 | 199,932 | 1,188 | 1 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.0 | 18,653 | 11,920 | 214,400 | 1,886 | 1 |
| utility-based, Markov durations (ablation) | 90.0 | 8,949 | 2,217 | 30,494 | 2,217 | 0 |
| utility-based, calibrated (ablation) | 87.5 | 9,094 | 2,361 | 31,063 | 2,361 | 0 |
| utility-based, age-only durations (ablation) | 91.0 | 8,936 | 2,203 | 30,494 | 2,203 | 0 |
| utility-based, airport weather models (ablation) | 91.0 | 8,751 | 2,018 | 29,802 | 2,018 | 0 |
| utility-based (full agent) (reference) | 91.0 | 8,763 | 2,030 | 29,779 | 2,030 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 24 | 9,848 [-705, 35,926] | 9,848 [-705, 35,926] | 1.5 [-4.3, 6.9] | 0.6636 |
| model-based reflex | 21 | 9,580 [-870, 35,637] | 9,580 [-870, 35,637] | 1.0 [-4.4, 6.0] | 0.8145 |
| goal-based (TAF) | 31 | 9,192 [-1,717, 35,208] | 9,192 [-1,717, 35,208] | -4.5 [-11.1, 0.6] | 0.0225 |
| learning (tuned thresholds) | 24 | 9,890 [-650, 36,001] | 9,890 [-650, 36,001] | 1.0 [-4.5, 5.8] | 0.8238 |
| utility-based, Markov durations (ablation) | 9 | 187 [11, 447] | 187 [11, 447] | -1.0 [-4.6, 2.0] | 0.6875 |
| utility-based, calibrated (ablation) | 19 | 331 [176, 492] | 331 [176, 492] | -3.5 [-7.4, 0.5] | 0.0923 |
| utility-based, age-only durations (ablation) | 9 | 173 [-25, 437] | 173 [-25, 437] | 0.0 [-3.7, 3.1] | 1.0 |
| utility-based, airport weather models (ablation) | 1 | -12 [-42, 4] | -12 [-42, 4] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 15 | 175,455 |
| diverted, holding would have landed | 3 | 86,119 |
