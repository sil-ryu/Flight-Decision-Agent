# JEV and flight agent held-out comparison

Scored 23 of 24 requested cases from 2026-02-01 00:00 through 2026-04-01 00:00 (exclusive), sampling seed 21. Unusable JEV replies: 0.
Model: jev-1.14.0. The latest observation at the start was below minimums in every case.

The scored event is at least one 15-minute checkpoint after the decision, within the available hold, when the reported ceiling and visibility meet minimums. The agent uses its weather forecast to compute the probability of reaching that state. JEV answers a typed yes/no question on the same event using archived evidence available at decision time.

Observed event rate: 34.8%. The constant forecast uses 231 training cases.

| Forecast | Mean predicted | Brier | Log loss |
| --- | ---: | ---: | ---: |
| Training base rate | 26.0% | 0.2346 | 0.6650 |
| Flight agent | 33.8% | 0.1285 | 0.4126 |
| JEV | 26.5% | 0.2373 | 0.6853 |

## First actions

Agreed on 12 of 23 cases.

| Flight agent | JEV | Cases |
| --- | --- | ---: |
| DIVERT | DIVERT | 12 |
| HOLD | DIVERT | 11 |

Replayed both first actions on 21 cases where the rule book and decision model allowed JEV's choice. Both policies used the flight agent after the first action.
Mean replay cost difference (JEV first minus agent): +1,153 USD per case.
