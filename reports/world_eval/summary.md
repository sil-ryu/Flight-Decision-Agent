# The realistic world: results under the committed analysis plan

Plan: `reports/world_eval/ANALYSIS_PLAN.md`. Differences are baseline regret minus the full agent's regret per flight (positive = the agent is cheaper), with a 95% storm-day block-bootstrap interval.

## Primary

Realistic world, full agent vs rule-book goal-based (TAF): $12,650 [3,694, 24,113] (n=1120)

## Secondary (Holm)

| World | Baseline | Difference | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| realistic | rule-book reflex | $12,836 [3,881, 24,269] (n=1120) | 0.0 | 0.0 |
| realistic | simple reflex | $9,540 [5,524, 15,373] (n=1120) | 0.0 | 0.0 |
| realistic | model-based reflex | $9,279 [5,288, 15,103] (n=1120) | 0.0 | 0.0 |
| realistic | goal-based (TAF) | $8,883 [4,859, 14,711] (n=1120) | 0.0 | 0.0 |
| realistic | utility-based, strict rules (ablation) | $5,812 [4,912, 6,705] (n=1120) | 0.0 | 0.0 |
| realistic | utility-based, expert BN below minimums (ablation) | $3,724 [2,977, 4,476] (n=1120) | 0.0 | 0.0 |
| strict | rule-book goal-based (TAF) | $568 [46, 1,111] (n=1120) | 0.031 | 0.031 |
| strict | rule-book reflex | $1,322 [716, 1,973] (n=1120) | 0.0 | 0.0 |

## strict: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $1,514 | $24,174 | 0 | 2 | 79.4 | 3.6 |
| rule-book goal-based (TAF) | 1120 | $2,082 | $30,095 | 0 | 13 | 80.8 | 6.5 |
| rule-book reflex | 1120 | $2,836 | $41,131 | 0 | 15 | 75.9 | 0.0 |
| goal-based (TAF) | 1120 | $11,099 | $206,669 | 5 | 13 | 80.6 | 6.3 |
| model-based reflex | 1120 | $11,495 | $213,084 | 5 | 13 | 77.4 | 1.9 |
| simple reflex | 1120 | $11,717 | $213,310 | 5 | 13 | 76.2 | 0.6 |

## realistic: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $829 | $15,790 | 0 | 0 | 94.8 | 1.9 |
| utility-based, expert BN below minimums (ablation) | 1120 | $4,553 | $39,011 | 0 | 0 | 84.9 | 3.0 |
| utility-based, strict rules (ablation) | 1120 | $6,641 | $43,072 | 0 | 0 | 79.4 | 3.6 |
| goal-based (TAF) | 1120 | $9,712 | $115,967 | 2 | 2 | 82.1 | 5.8 |
| model-based reflex | 1120 | $10,108 | $110,256 | 2 | 2 | 78.9 | 1.4 |
| simple reflex | 1120 | $10,369 | $107,769 | 2 | 2 | 77.6 | 0.2 |
| rule-book goal-based (TAF) | 1120 | $13,479 | $264,378 | 7 | 1 | 94.7 | 2.1 |
| rule-book reflex | 1120 | $13,666 | $268,044 | 7 | 3 | 94.2 | 1.4 |

## realistic_x0.8: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $4,716 | $90,451 | 2 | 0 | 92.9 | 2.5 |
| goal-based (TAF) | 1120 | $9,400 | $115,490 | 2 | 2 | 81.7 | 5.9 |
| model-based reflex | 1120 | $9,797 | $110,068 | 2 | 2 | 78.5 | 1.6 |
| simple reflex | 1120 | $10,058 | $107,776 | 2 | 2 | 77.1 | 0.3 |
| rule-book reflex | 1120 | $21,103 | $411,742 | 11 | 3 | 92.4 | 2.0 |
| rule-book goal-based (TAF) | 1120 | $22,748 | $443,561 | 12 | 1 | 92.9 | 2.7 |

## realistic_x1.2: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $587 | $11,444 | 0 | 0 | 96.1 | 1.6 |
| goal-based (TAF) | 1120 | $9,912 | $115,545 | 2 | 1 | 82.2 | 5.8 |
| model-based reflex | 1120 | $10,309 | $109,846 | 2 | 1 | 79.0 | 1.4 |
| simple reflex | 1120 | $10,570 | $107,343 | 2 | 1 | 77.7 | 0.1 |
| rule-book goal-based (TAF) | 1120 | $11,375 | $223,465 | 6 | 0 | 96.0 | 1.7 |
| rule-book reflex | 1120 | $11,508 | $226,074 | 6 | 1 | 95.4 | 1.0 |

## Stress test (primary comparison, no-traffic availability scaled)

- realistic_x0.8: $18,032 [7,348, 30,575] (n=1120)
- realistic_x1.2: $10,789 [1,919, 21,880] (n=1120)

## Split by how outcomes were decided

- Flights touched by the fallback table (38.5%): $23,520 [5,152, 45,064] (n=431)
- Observed windows only: $5,850 [-16, 14,860] (n=689)
- Primary without flights where any agent had a fuel emergency (7 dropped): $137 [-54, 343] (n=1113)
