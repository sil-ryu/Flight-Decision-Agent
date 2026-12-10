# Evaluation harness: 200 flights on 49 storm days

Hindsight-oracle labels: {'APPROACH': 157, 'DIVERT': 29, 'HOLD': 14}; oracle mean cost $5,466.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.5 | 8,068 | 2,601 | 36,162 | 2,601 | 0 |
| model-based reflex | 92.5 | 8,068 | 2,601 | 36,162 | 2,601 | 0 |
| goal-based (TAF) | 90.0 | 7,165 | 1,699 | 26,530 | 1,699 | 0 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 92.0 | 6,808 | 1,342 | 21,683 | 1,342 | 0 |
| utility-based, Markov durations (ablation) | 92.5 | 6,492 | 1,026 | 17,155 | 1,026 | 0 |
| utility-based, calibrated (ablation) | 87.5 | 6,671 | 1,205 | 16,596 | 1,205 | 0 |
| utility-based, age-only durations (ablation) | 93.0 | 6,738 | 1,272 | 21,838 | 1,272 | 0 |
| utility-based, pooled weather model (ablation) | 92.5 | 6,751 | 1,285 | 21,838 | 1,285 | 0 |
| utility-based, unconditioned transitions (ablation) | 92.5 | 6,751 | 1,285 | 21,838 | 1,285 | 0 |
| utility-based (full agent) (reference) | 92.5 | 6,751 | 1,285 | 21,838 | 1,285 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 18 | 1,317 [275, 2,476] | 1,317 [275, 2,476] | 0.0 [-4.5, 4.7] | 1.0 |
| model-based reflex | 18 | 1,317 [275, 2,476] | 1,317 [275, 2,476] | 0.0 [-4.5, 4.7] | 1.0 |
| goal-based (TAF) | 18 | 414 [-430, 1,359] | 414 [-430, 1,359] | -2.5 [-5.1, 0.4] | 0.1797 |
| learning (tuned thresholds) | 21 | 57 [-854, 1,123] | 57 [-854, 1,123] | -0.5 [-4.0, 2.9] | 1.0 |
| utility-based, Markov durations (ablation) | 6 | -259 [-703, 69] | -259 [-703, 69] | 0.0 [-1.9, 2.0] | 1.0 |
| utility-based, calibrated (ablation) | 18 | -80 [-644, 460] | -80 [-644, 460] | -5.0 [-10.1, -0.6] | 0.0309 |
| utility-based, age-only durations (ablation) | 1 | -13 [-44, 0] | -13 [-44, 0] | 0.5 [0.0, 1.7] | 1.0 |
| utility-based, pooled weather model (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |
| utility-based, unconditioned transitions (ablation) | 0 | 0 [0, 0] | 0 [0, 0] | 0.0 [0.0, 0.0] | 1.0 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| diverted, holding would have landed | 6 | 194,547 |
| held, should have diverted at once | 9 | 58,973 |
