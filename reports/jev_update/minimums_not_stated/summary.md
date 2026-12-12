# JEV and the agent: wait, wait for the update, or reroute

JEV model(s): jev-1.14.0; 355 held-out first decisions. Years masked in JEV's input; JEV saw the briefing evidence and the agent's cost assumptions, not the agent's computations.

## headline (all 120) (n = 120)

* JEV's choices: {'REROUTE': 119, 'WAIT_FOR_UPDATE': 1} (banned action chosen 4 times; its likeliest permitted option was used)
* Agent's first actions: {'APPROACH': 87, 'DIVERT': 21, 'HOLD': 12}; agent's update analysis: {'PROCEED': 87, 'REROUTE': 17, 'WAIT': 13, 'WAIT_FOR_UPDATE': 3}
* Agreement on the first move (approach / hold / divert): with the agent 20.8%, with the agent's update analysis 17.5%
* Both chose WAIT_FOR_UPDATE: 0
* By situation: {'approach allowed now': {'n': 87, 'agree_%': 4.6}, 'approach banned now': {'n': 33, 'agree_%': 63.6}, 'freezing precipitation': {'n': 4, 'agree_%': 100.0}}

| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 120 | 0.4683 | 1.2541 | 0.686 | 0.189 | 0.708 |
| agent | 120 | 0.0742 | 0.2702 | 0.931 | 0.741 | 0.708 |
| report_to_report_baseline | 120 | 0.081 | 0.3008 | 0.886 | 0.748 | 0.708 |

JEV minus agent Brier (storm-day bootstrap): +0.3940 [+0.3230, +0.4600]

| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 120 | 0.5184 | 1.4032 | 0.752 | 0.17 | 0.758 |
| agent | 120 | 0.2087 | 1.2841 | 0.794 | 0.555 | 0.758 |

* Mean cost: JEV's first move $35,361, the agent $10,151, the agent's update analysis $10,609
* JEV minus agent: +25,210 [+21,126, +29,465]; JEV minus the agent's update analysis: +24,752 [+20,722, +28,921]
* Where the first moves differ (95): JEV cheaper 10, agent cheaper 85, equal 0; mean JEV minus agent 31845
* Fuel emergencies: JEV 0, agent 0

## hard cases, all periods (approach banned now) (n = 268)

* JEV's choices: {'REROUTE': 260, 'WAIT_FOR_UPDATE': 8} (banned action chosen 0 times; its likeliest permitted option was used)
* Agent's first actions: {'DIVERT': 142, 'HOLD': 126}; agent's update analysis: {'REROUTE': 125, 'WAIT': 88, 'WAIT_FOR_UPDATE': 55}
* Agreement on the first move (approach / hold / divert): with the agent 55.2%, with the agent's update analysis 49.6%
* Both chose WAIT_FOR_UPDATE: 5
* By situation: {'approach banned now': {'n': 268, 'agree_%': 55.2}, 'freezing precipitation': {'n': 28, 'agree_%': 71.4}}

| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 268 | 0.2192 | 0.6472 | 0.625 | 0.18 | 0.306 |
| agent | 268 | 0.1605 | 0.5071 | 0.781 | 0.264 | 0.306 |
| report_to_report_baseline | 268 | 0.1727 | 0.5248 | 0.663 | 0.292 | 0.306 |

JEV minus agent Brier (storm-day bootstrap): +0.0590 [+0.0260, +0.0930]

| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 268 | 0.1935 | 0.5885 | 0.659 | 0.155 | 0.265 |
| agent | 268 | 0.1787 | 0.6746 | 0.722 | 0.182 | 0.265 |

* Mean cost: JEV's first move $36,343, the agent $34,051, the agent's update analysis $34,135
* JEV minus agent: +2,292 [+732, +3,930]; JEV minus the agent's update analysis: +2,207 [+547, +3,925]
* Where the first moves differ (120): JEV cheaper 85, agent cheaper 35, equal 0; mean JEV minus agent 5402
* Fuel emergencies: JEV 0, agent 0

## hard cases, rolling folds (n = 235)

* JEV's choices: {'REROUTE': 227, 'WAIT_FOR_UPDATE': 8} (banned action chosen 0 times; its likeliest permitted option was used)
* Agent's first actions: {'DIVERT': 121, 'HOLD': 114}; agent's update analysis: {'REROUTE': 108, 'WAIT': 75, 'WAIT_FOR_UPDATE': 52}
* Agreement on the first move (approach / hold / divert): with the agent 54.0%, with the agent's update analysis 49.4%
* Both chose WAIT_FOR_UPDATE: 5
* By situation: {'approach banned now': {'n': 235, 'agree_%': 54.0}, 'freezing precipitation': {'n': 24, 'agree_%': 66.7}}

| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 235 | 0.2297 | 0.6734 | 0.626 | 0.183 | 0.328 |
| agent | 235 | 0.1723 | 0.5409 | 0.773 | 0.272 | 0.328 |
| report_to_report_baseline | 235 | 0.1829 | 0.5476 | 0.669 | 0.294 | 0.328 |

JEV minus agent Brier (storm-day bootstrap): +0.0570 [+0.0220, +0.0970]

| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |
|---|---|---|---|---|---|---|
| JEV | 235 | 0.2013 | 0.6087 | 0.654 | 0.157 | 0.277 |
| agent | 235 | 0.1852 | 0.692 | 0.72 | 0.191 | 0.277 |

* Mean cost: JEV's first move $36,077, the agent $33,837, the agent's update analysis $33,685
* JEV minus agent: +2,240 [+597, +3,898]; JEV minus the agent's update analysis: +2,392 [+524, +4,402]
* Where the first moves differ (108): JEV cheaper 76, agent cheaper 32, equal 0; mean JEV minus agent 5190
* Fuel emergencies: JEV 0, agent 0
