# Analysis plan: the realistic world (written and committed before any test period is scored)

This plan fixes the comparisons, the statistics and the decision rules for the experiment below. It was written before any agent was run on a test period in the realistic world. It follows the literature review in `reports/Realistic landing rules from real flights.md`, especially its section "Fair evaluation needs a simulator the agent cannot read".

## What changes

| | Strict world (as published) | Realistic world (new) |
|---|---|---|
| Simulator, below CAT I or in freezing precipitation | The approach always fails | Succeeds if real flights landed while that report was the latest. Fails if flights were due and none landed. With no traffic in the window, it succeeds with the airport's relative availability from all months, decided by a draw fixed by (airport, report time) |
| Rule book (agent, oracle, fair baselines) | CAT I minimums (200 ft / ½ SM); no approach in freezing precipitation; severe-icing PIREP | Visibility only (14 CFR 121.651): ⅛ SM at the seven CAT III airports, ¼ SM at the other five; no freezing ban; severe-icing PIREP |
| Agent's landing chance below CAT I / in freezing precipitation | Expert BN (about 2%) / banned while it lasts | Relative availability learned from real flights **before TRAIN_END** |
| Agent's settings | Defaults (tuning kept them) | Re-tuned on 200 training-period flights per fold (same grid, same one-standard-error rule); the test periods are not used |

The simulator's fallback table (no-traffic windows) uses all months. The agent's table uses only months before each fold's cutoff. They are different fits, so the agent cannot read the simulator (no "inverse crime"). Observed windows, where real flights were due, decide most outcomes and need no table.

## Test flights

These are the same 1,120 test flights as the published evaluation (`reports/final_eval/<fold>/backtest_episodes.csv`): 120 in the headline period (Feb–Mar 2026) and 200 in each of the five rolling winters, 2020–21 to 2024–25. Regret is the cost minus the cost of the lawful hindsight oracle, recomputed in each world under that world's rule book.

**Control.** In the strict world, the simple-reflex, goal-based and full agents must reproduce their published costs exactly. If they don't, the run is invalid.

## Primary comparison (one)

**Realistic world, pooled over the six test periods:** the full agent against the **rule-book goal-based (TAF)** baseline. That baseline has the same rule book, its own look-ahead and no tuning. It was chosen as the comparator before any results, because it is the strongest fair baseline by construction.

- **Statistic:** the mean per-flight paired regret difference (baseline minus agent).
- **Interval:** 95% from a block bootstrap over storm days (10,000 resamples, seed 0, `harness.block_bootstrap`).
- **Claim rule:** the agent is better if the interval lies above zero. "No difference shown" is reported as such, not as "equal".

## Secondary comparisons (Holm–Bonferroni, family-wise α = 0.05, bootstrap p-values)

Realistic world, pooled:

1. Full agent vs rule-book reflex (always divert when the rules ban the approach)
2. Full agent vs simple reflex
3. Full agent vs model-based reflex
4. Full agent vs goal-based (TAF)
5. Full agent vs the same agent with the strict rules and expert numbers (value of the realistic rules and knowledge)
6. Full agent vs the same agent with the expert BN below minimums (value of learning landing chances from real flights)

Strict world, pooled (does the published lead survive a fair baseline?):

7. Full agent vs rule-book goal-based (TAF)
8. Full agent vs rule-book reflex

## Reported without a test (descriptive)

- **Per fold:** mean regret, CVaR95 of regret, emergencies, second diversions, and the share of flights landed at the destination, for every agent.
- **Stress test of the simulator:** the primary comparison re-run with the no-traffic availability scaled by 0.8 and 1.2 (`FLIGHT_WORLD_FALLBACK_SCALE`).
- **Split by how outcomes were decided:** the primary comparison on flights whose destination had a below-CAT-I or freezing report with no scheduled traffic during the flight, where the fallback table decides, and on the rest, where only observed windows decide.
- **The primary comparison without the flights where any agent had a fuel emergency.**

## Known limits, stated in advance

- These six test periods were already scored in the strict world (62 logged looks). So they are not a clean holdout for the strict world. They are fresh for the realistic world, but the decision to build that world came from looking at real-flight data that covers them.
- BTS covers US domestic carriers only, and cancelled flights never try to land. An empty window is weak evidence that the airport was closed.
- CAT II/III needs aircraft and crew authorization that varies by airline. The airport floors assume an authorized crew.
- Low minima that need the tower open (PVD, ORH, ISP, ACK) are not modelled.
- The learning agent (tuned thresholds) is not re-run in the realistic world.

Every fold run is recorded in `reports/test_set_looks.jsonl`.

## Amendment 1 (2026-12-12, before any test period was scored)

The first tuning run (training periods only, `reports/world_eval/realistic/<fold>/policy_tuning_realistic.md`) showed that none of the nine settings changed a single decision in the realistic world. It also showed a flaw in the agent: after a missed approach it tried again under the same weather report and missed again, because it treated the miss as bad luck.

The agent now treats a missed approach as evidence (W10/W11). If no new report has arrived since the miss, an approach before the next routine report is expected to fail. On the 2022–23 training flights this lowered the agent's mean cost from $2,695 to $2,425; the oracle's is $1,877.

The change applies in the realistic world only, so the strict-world control is unaffected. Tuning is re-run with the changed agent. The comparisons, statistics and claim rules above are unchanged.

## Amendment 2 (2026-12-13, AFTER the first scoring of the test periods; post hoc)

The first scoring (kept unchanged in `reports/world_eval/first_scoring/`) showed three problems. Each has a fix that is justified on its own terms, not by the results:

1. **Fuel for a missed approach.** Every fuel emergency came from a flight with 20 minutes of holding fuel that missed an approach and then started a second one with 5 minutes left. The rule book now permits an approach only with fuel for a possible missed approach (one 15-minute circuit). This is operator fuel policy, the same principle as the rule book's existing "never hold into the alternate fuel". It binds everyone who uses the rule book in both worlds: the agent, the hindsight oracle and the two rule-book baselines. The three original baselines are left as published.
2. **Persistence in the simulator.** 38.5% of flights passed through bad-weather windows with no scheduled traffic, where a draw from the table decided the outcome. Such a window now takes the status of the nearest window with traffic in the same spell of bad-weather reports, at most 2 hours away (weather persists, W11). Only windows with no such neighbour still use the table.
3. **The agent's fragility in the stress test** came from the same second approach with too little fuel, so fix 1 addresses it.

The re-run repeats everything in this plan with the same comparisons and statistics, including re-tuning on the training periods. Because these fixes were made after looking at the test periods, the re-run is reported as post hoc, next to the first scoring, not in place of it.
