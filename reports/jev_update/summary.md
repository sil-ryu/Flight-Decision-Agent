# JEV and the agent: wait, wait for the update, or reroute

JEV model(s): jev-1.14.0; 355 held-out first decisions. Years masked in JEV's input; JEV saw the briefing evidence and the agent's cost assumptions, not the agent's computations.

## headline (all 120) (n = 120)

* JEV's choices: {'REROUTE': 103, 'PROCEED': 12, 'WAIT_FOR_UPDATE': 5} (banned action chosen 3 times; its likeliest permitted option was used)
* Agent's first actions: {'APPROACH': 87, 'DIVERT': 21, 'HOLD': 12}; agent's update analysis: {'PROCEED': 87, 'REROUTE': 17, 'WAIT': 13, 'WAIT_FOR_UPDATE': 3}
* Agreement on the first move (approach / hold / divert): with the agent 30.8%, with the agent's update analysis 27.5%
* Both chose WAIT_FOR_UPDATE: 0
* By situation: {'approach allowed now': {'n': 87, 'agree_%': 17.2}, 'approach banned now': {'n': 33, 'agree_%': 66.7}, 'freezing precipitation': {'n': 4, 'agree_%': 100.0}}

| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 120 | 0.1584 | 0.4837 | 0.889 | 0.531 | 0.708 |
| agent | 120 | 0.0742 | 0.2702 | 0.931 | 0.741 | 0.708 |
| report_to_report_baseline | 120 | 0.081 | 0.3008 | 0.886 | 0.748 | 0.708 |

JEV minus agent Brier (storm-day bootstrap): +0.0840 [+0.0320, +0.1300]

| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 120 | 0.1996 | 0.586 | 0.928 | 0.463 | 0.758 |
| agent | 120 | 0.2087 | 1.2841 | 0.794 | 0.555 | 0.758 |

* Mean cost: JEV's first move $31,454, the agent $10,151, the agent's update analysis $10,609
* JEV minus agent: +21,303 [+17,650, +24,441]; JEV minus the agent's update analysis: +20,845 [+17,223, +23,915]
* Where the first moves differ (83): JEV cheaper 10, agent cheaper 73, equal 0; mean JEV minus agent 29728
* Fuel emergencies: JEV 0, agent 0

## hard cases, all periods (approach banned now) (n = 268)

* JEV's choices: {'REROUTE': 262, 'WAIT_FOR_UPDATE': 6} (banned action chosen 0 times; its likeliest permitted option was used)
* Agent's first actions: {'DIVERT': 142, 'HOLD': 126}; agent's update analysis: {'REROUTE': 125, 'WAIT': 88, 'WAIT_FOR_UPDATE': 55}
* Agreement on the first move (approach / hold / divert): with the agent 53.7%, with the agent's update analysis 48.1%
* Both chose WAIT_FOR_UPDATE: 2
* By situation: {'approach banned now': {'n': 268, 'agree_%': 53.7}, 'freezing precipitation': {'n': 28, 'agree_%': 64.3}}

| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 268 | 0.1802 | 0.5456 | 0.715 | 0.272 | 0.306 |
| agent | 268 | 0.1605 | 0.5071 | 0.781 | 0.264 | 0.306 |
| report_to_report_baseline | 268 | 0.1727 | 0.5248 | 0.663 | 0.292 | 0.306 |

JEV minus agent Brier (storm-day bootstrap): +0.0200 [-0.0050, +0.0430]

| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 268 | 0.2019 | 0.6104 | 0.633 | 0.178 | 0.265 |
| agent | 268 | 0.1787 | 0.6746 | 0.722 | 0.182 | 0.265 |

* Mean cost: JEV's first move $36,586, the agent $34,051, the agent's update analysis $34,135
* JEV minus agent: +2,535 [+862, +4,283]; JEV minus the agent's update analysis: +2,450 [+725, +4,247]
* Where the first moves differ (124): JEV cheaper 87, agent cheaper 37, equal 0; mean JEV minus agent 4494
* Fuel emergencies: JEV 0, agent 0

## hard cases, rolling folds (n = 235)

* JEV's choices: {'REROUTE': 230, 'WAIT_FOR_UPDATE': 5} (banned action chosen 0 times; its likeliest permitted option was used)
* Agent's first actions: {'DIVERT': 121, 'HOLD': 114}; agent's update analysis: {'REROUTE': 108, 'WAIT': 75, 'WAIT_FOR_UPDATE': 52}
* Agreement on the first move (approach / hold / divert): with the agent 51.9%, with the agent's update analysis 47.2%
* Both chose WAIT_FOR_UPDATE: 2
* By situation: {'approach banned now': {'n': 235, 'agree_%': 51.9}, 'freezing precipitation': {'n': 24, 'agree_%': 58.3}}

| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 235 | 0.1894 | 0.5674 | 0.709 | 0.278 | 0.328 |
| agent | 235 | 0.1723 | 0.5409 | 0.773 | 0.272 | 0.328 |
| report_to_report_baseline | 235 | 0.1829 | 0.5476 | 0.669 | 0.294 | 0.328 |

JEV minus agent Brier (storm-day bootstrap): +0.0170 [-0.0110, +0.0440]

| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 235 | 0.2119 | 0.6352 | 0.62 | 0.181 | 0.277 |
| agent | 235 | 0.1852 | 0.692 | 0.72 | 0.191 | 0.277 |

* Mean cost: JEV's first move $36,343, the agent $33,837, the agent's update analysis $33,685
* JEV minus agent: +2,506 [+759, +4,331]; JEV minus the agent's update analysis: +2,658 [+729, +4,758]
* Where the first moves differ (113): JEV cheaper 78, agent cheaper 35, equal 0; mean JEV minus agent 4919
* Fuel emergencies: JEV 0, agent 0
