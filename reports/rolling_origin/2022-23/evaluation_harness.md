# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 154, 'DIVERT': 34, 'HOLD': 12}; oracle mean cost $6,323.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.0 | 28,533 | 22,210 | 392,069 | 2,135 | 2 |
| model-based reflex | 92.0 | 28,533 | 22,210 | 392,069 | 2,135 | 2 |
| goal-based (TAF) | 86.0 | 28,252 | 21,929 | 387,194 | 1,854 | 2 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 90.5 | 28,101 | 21,778 | 389,674 | 1,703 | 2 |
| utility-based, Markov durations (ablation) | 86.5 | 8,065 | 1,742 | 23,128 | 1,742 | 0 |
| utility-based, uncalibrated (ablation) | 90.0 | 7,469 | 1,146 | 15,800 | 1,146 | 0 |
| utility-based (full agent) (reference) | 87.5 | 7,750 | 1,427 | 18,764 | 1,427 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 35 | 20,782 [53, 53,393] | 20,782 [53, 53,393] | 4.5 [-3.5, 12.5] | 0.1628 |
| model-based reflex | 35 | 20,782 [53, 53,393] | 20,782 [53, 53,393] | 4.5 [-3.5, 12.5] | 0.1628 |
| goal-based (TAF) | 37 | 20,502 [-238, 52,797] | 20,502 [-238, 52,797] | -1.5 [-6.7, 4.1] | 0.6476 |
| learning (tuned thresholds) | 31 | 20,350 [-303, 52,922] | 20,350 [-303, 52,922] | 3.0 [-2.5, 8.4] | 0.2632 |
| utility-based, Markov durations (ablation) | 4 | 315 [-368, 1,170] | 315 [-368, 1,170] | -1.0 [-2.9, 1.0] | 0.625 |
| utility-based, uncalibrated (ablation) | 9 | -281 [-763, 135] | -281 [-763, 135] | 2.5 [-1.0, 5.9] | 0.1797 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 23 | 146,538 |
| diverted, holding would have landed | 2 | 66,017 |
