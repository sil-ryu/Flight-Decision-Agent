# Evaluation harness: 120 flights on 24 storm days

Hindsight-oracle labels: {'APPROACH': 86, 'DIVERT': 28, 'HOLD': 6}; oracle mean cost $8,797.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| model-based reflex | 93.3 | 11,467 | 2,670 | 39,878 | 2,670 | 0 |
| goal-based (TAF) | 83.3 | 11,836 | 3,039 | 37,246 | 3,039 | 0 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 85.0 | 11,899 | 3,103 | 38,085 | 3,103 | 0 |
| utility-based, Markov durations (ablation) | 87.5 | 10,635 | 1,839 | 21,657 | 1,839 | 0 |
| utility-based, calibrated (ablation) | 85.0 | 10,521 | 1,724 | 17,659 | 1,724 | 0 |
| utility-based (full agent) (reference) | 88.3 | 10,578 | 1,781 | 21,657 | 1,781 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 15 | 889 [-624, 2,408] | 889 [-624, 2,408] | 5.0 [-1.5, 10.6] | 0.1796 |
| model-based reflex | 15 | 889 [-624, 2,408] | 889 [-624, 2,408] | 5.0 [-1.5, 10.6] | 0.1796 |
| goal-based (TAF) | 21 | 1,258 [-538, 2,818] | 1,258 [-538, 2,818] | -5.0 [-14.5, 2.5] | 0.146 |
| learning (tuned thresholds) | 12 | 1,322 [116, 2,392] | 1,322 [116, 2,392] | -3.3 [-11.1, 1.5] | 0.2188 |
| utility-based, Markov durations (ablation) | 1 | 58 [-9, 210] | 58 [-9, 210] | -0.8 [-2.9, 0.0] | 1.0 |
| utility-based, calibrated (ablation) | 9 | -57 [-520, 413] | -57 [-520, 413] | -3.3 [-6.9, 0.0] | 0.2891 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 3 | 89,170 |
| held, should have diverted at once | 10 | 76,384 |
| approached, should have diverted | 1 | 8,250 |
