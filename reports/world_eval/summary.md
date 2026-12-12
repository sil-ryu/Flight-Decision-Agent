# The realistic world: results under the committed analysis plan

Plan: `reports/world_eval/ANALYSIS_PLAN.md`. Differences are baseline regret minus the full agent's regret per flight (positive = the agent is cheaper), with a 95% storm-day block-bootstrap interval.

## Primary

Realistic world, full agent vs rule-book goal-based (TAF): $286 [36, 569] (n=1120)

## Secondary (Holm)

| World | Baseline | Difference | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| realistic | rule-book reflex | $401 [81, 759] (n=1120) | 0.0122 | 0.0122 |
| realistic | simple reflex | $11,033 [5,742, 17,614] (n=1120) | 0.0 | 0.0 |
| realistic | model-based reflex | $10,772 [5,471, 17,354] (n=1120) | 0.0 | 0.0 |
| realistic | goal-based (TAF) | $10,429 [5,102, 17,056] (n=1120) | 0.0 | 0.0 |
| realistic | utility-based, strict rules (ablation) | $5,347 [4,467, 6,230] (n=1120) | 0.0 | 0.0 |
| realistic | utility-based, expert BN below minimums (ablation) | $3,414 [2,686, 4,156] (n=1120) | 0.0 | 0.0 |
| strict | rule-book goal-based (TAF) | $1,145 [724, 1,608] (n=1120) | 0.0 | 0.0 |
| strict | rule-book reflex | $1,322 [716, 1,973] (n=1120) | 0.0 | 0.0 |

## strict: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $910 | $13,927 | 0 | 2 | 79.4 | 3.6 |
| rule-book goal-based (TAF) | 1120 | $2,055 | $28,509 | 0 | 13 | 79.2 | 6.5 |
| rule-book reflex | 1120 | $2,232 | $40,358 | 0 | 15 | 75.9 | 0.0 |
| goal-based (TAF) | 1120 | $10,495 | $204,978 | 5 | 13 | 80.6 | 6.3 |
| model-based reflex | 1120 | $10,891 | $209,596 | 5 | 13 | 77.4 | 1.9 |
| simple reflex | 1120 | $11,113 | $212,804 | 5 | 13 | 76.2 | 0.6 |

## realistic: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $681 | $12,102 | 0 | 1 | 93.9 | 2.2 |
| rule-book goal-based (TAF) | 1120 | $967 | $17,387 | 0 | 2 | 93.4 | 2.3 |
| rule-book reflex | 1120 | $1,082 | $20,124 | 0 | 4 | 93.0 | 1.6 |
| utility-based, expert BN below minimums (ablation) | 1120 | $4,095 | $38,582 | 0 | 0 | 84.6 | 3.1 |
| utility-based, strict rules (ablation) | 1120 | $6,028 | $42,682 | 0 | 0 | 79.4 | 3.6 |
| goal-based (TAF) | 1120 | $11,110 | $152,325 | 3 | 4 | 81.9 | 5.9 |
| model-based reflex | 1120 | $11,454 | $145,209 | 3 | 3 | 78.7 | 1.5 |
| simple reflex | 1120 | $11,715 | $142,941 | 3 | 3 | 77.3 | 0.3 |

## realistic_x0.8: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $781 | $13,030 | 0 | 1 | 92.9 | 2.6 |
| rule-book goal-based (TAF) | 1120 | $1,142 | $19,062 | 0 | 2 | 92.1 | 2.7 |
| rule-book reflex | 1120 | $1,257 | $22,107 | 0 | 4 | 91.8 | 2.0 |
| goal-based (TAF) | 1120 | $10,892 | $152,039 | 3 | 4 | 81.5 | 6.0 |
| model-based reflex | 1120 | $11,235 | $145,201 | 3 | 3 | 78.3 | 1.6 |
| simple reflex | 1120 | $11,496 | $142,931 | 3 | 3 | 77.0 | 0.4 |

## realistic_x1.2: pooled

| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |
|---|---|---|---|---|---|---|---|
| utility-based (full agent) | 1120 | $589 | $11,106 | 0 | 1 | 95.0 | 1.9 |
| rule-book goal-based (TAF) | 1120 | $734 | $13,905 | 0 | 1 | 94.6 | 1.9 |
| rule-book reflex | 1120 | $796 | $15,256 | 0 | 2 | 94.3 | 1.2 |
| goal-based (TAF) | 1120 | $11,386 | $151,848 | 3 | 3 | 82.0 | 5.8 |
| model-based reflex | 1120 | $11,675 | $144,241 | 3 | 1 | 78.8 | 1.5 |
| simple reflex | 1120 | $11,936 | $141,941 | 3 | 1 | 77.4 | 0.2 |

## Stress test (primary comparison, no-traffic availability scaled)

- realistic_x0.8: $361 [99, 654] (n=1120)
- realistic_x1.2: $145 [-64, 398] (n=1120)

## Split by how outcomes were decided

- Flights touched by the fallback table (29.3%): $462 [107, 937] (n=328)
- Observed windows only: $212 [-93, 572] (n=792)
- Primary without flights where any agent had a fuel emergency (3 dropped): $286 [36, 571] (n=1117)
