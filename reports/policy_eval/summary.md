# Item 6: tuning the utility-based agent's settings, per rolling-origin fold

Each fold tunes risk tolerance R (exponential utility) and a planning-only hold penalty on 200 training-month
flights of its own training winters, over the grid R in {$75k, $150k, $400k} x penalty in {$0, $50, $100}/min.
Objective: mean regret + 0.1 x CVaR95 regret against the hindsight oracle; one-standard-error rule toward the
defaults (R = $150k, no penalty), SE by block bootstrap over storm days. A tuned setting would then have been
replayed on the fold's test winter; none was adopted, so the test-month agent is unchanged on every fold.
Models: the fold models with the item-4 airport models and the item-8 tilt (which changes 1 decision in 1,000).
Per-fold tables and per-flight costs: `<fold>/policy_tuning.md`, `<fold>/policy_tuning_flights.csv`.

| fold | flights | storm days | best setting | best objective $ | defaults objective $ | SE $ | gap / SE | result |
|---|---|---|---|---|---|---|---|---|
| headline | 200 | 153 | $75,000, $0/min | 5,883 | 5,961 | 1,056 | 0.07 | defaults kept |
| 2020-21 | 200 | 130 | $75,000, $0/min | 3,781 | 3,909 | 914 | 0.14 | defaults kept |
| 2021-22 | 200 | 125 | $75,000, $100/min | 3,428 | 3,534 | 969 | 0.11 | defaults kept |
| 2022-23 | 200 | 141 | $150,000, $50/min | 4,977 | 4,991 | 1,112 | 0.01 | defaults kept |
| 2023-24 | 200 | 138 | $75,000, $100/min | 4,990 | 5,171 | 1,341 | 0.13 | defaults kept |
| 2024-25 | 200 | 152 | $150,000, $0/min | 3,574 | 3,574 | 1,335 | 0.00 | defaults kept |

## Analysis

- **The defaults are never beaten by a meaningful margin.** The best setting beats them by at most 0.14 standard
  errors (2020-21: $128 on an SE of $914). Two folds pick the defaults or a neighbour outright.
- **The "best" setting is not stable.** Across folds it moves between R = $75k and $150k and between no penalty and
  $100/min. A setting that changes with the training winters is fitting noise.
- **Why so flat:** only a handful of training flights sit near the hold/divert boundary, and within this grid every
  setting flips the same few of them (R from $150k to $400k flips none on the headline fold).
- **Decision.** Defaults kept; nothing changes in the agent. The tuning machinery stays (`evaluation/policy_tuning.py`,
  `FLIGHT_POLICY_TUNING`) and would apply a setting only if a future tuning adopts one.
