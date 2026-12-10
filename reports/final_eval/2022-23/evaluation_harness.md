# Evaluation harness: 200 flights on 50 storm days

Hindsight-oracle labels: {'APPROACH': 154, 'DIVERT': 34, 'HOLD': 12}; oracle mean cost $6,323.

| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |
|---|---|---|---|---|---|---|
| simple reflex | 92.0 | 28,533 | 22,210 | 392,069 | 2,135 | 2 |
| model-based reflex | 92.0 | 28,533 | 22,210 | 392,069 | 2,135 | 2 |
| goal-based (TAF) | 86.0 | 28,252 | 21,929 | 387,194 | 1,854 | 2 |
| learning (tuned thresholds) (non-clairvoyant benchmark) | 90.5 | 28,101 | 21,778 | 389,674 | 1,703 | 2 |
| utility-based, Markov durations (ablation) | 89.5 | 7,782 | 1,459 | 21,433 | 1,459 | 0 |
| utility-based, calibrated (ablation) | 88.5 | 7,526 | 1,203 | 15,923 | 1,203 | 0 |
| utility-based, age-only durations (ablation) | 90.0 | 7,469 | 1,146 | 15,800 | 1,146 | 0 |
| utility-based, airport weather models (ablation) | 89.0 | 7,720 | 1,397 | 20,022 | 1,397 | 0 |
| utility-based (full agent) (reference) | 90.0 | 7,530 | 1,207 | 17,570 | 1,207 | 0 |

## Paired comparisons against utility-based (full agent)
Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. Negative cost or regret differences favour the other agent.

| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |
|---|---|---|---|---|---|
| simple reflex | 31 | 21,003 [386, 53,389] | 21,003 [386, 53,389] | 2.0 [-4.3, 8.2] | 0.5847 |
| model-based reflex | 31 | 21,003 [386, 53,389] | 21,003 [386, 53,389] | 2.0 [-4.3, 8.2] | 0.5847 |
| goal-based (TAF) | 31 | 20,722 [78, 52,956] | 20,722 [78, 52,956] | -4.0 [-7.3, -0.7] | 0.0574 |
| learning (tuned thresholds) | 25 | 20,571 [14, 52,863] | 20,571 [14, 52,863] | 0.5 [-3.8, 4.8] | 1.0 |
| utility-based, Markov durations (ablation) | 5 | 252 [-388, 977] | 252 [-388, 977] | -0.5 [-2.2, 1.2] | 1.0 |
| utility-based, calibrated (ablation) | 9 | -4 [-450, 266] | -4 [-450, 266] | -1.5 [-3.3, 0.6] | 0.4531 |
| utility-based, age-only durations (ablation) | 8 | -61 [-507, 250] | -61 [-507, 250] | 0.0 [-2.0, 2.0] | 1.0 |
| utility-based, airport weather models (ablation) | 2 | 190 [0, 570] | 190 [0, 570] | -1.0 [-2.6, 0.0] | 0.5 |

## Where the reference agent's regret comes from

| miss type | n | regret $ |
|---|---|---|
| held, should have diverted at once | 18 | 101,088 |
| diverted, holding would have landed | 2 | 65,894 |
