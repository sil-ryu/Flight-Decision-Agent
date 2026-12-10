# Flight Decision Agent — wait or reroute when the weather is uncertain

An AI agent that sits at the approach fix of a US-Northeast airport in winter and decides,
every 15 minutes, whether to **PROCEED** (fly the approach), **WAIT** (hold) or **REROUTE**
(divert to an alternate). It uses real METAR, TAF, PIREP and OurAirports data for 12 airports
(eleven winters, Nov–Mar 2015-16 to 2025-26), and applies every topic of the AI Principles course (weeks 1–12) inside
the decision, not as separate demos.

## Quick start

```bash
python -m venv .venv && .venv\Scripts\activate          # or: uv venv
pip install -r requirements.txt
copy .env.example .env                                   # then paste your JEV key (see below)

python -m flight_agent build                             # one-time: cache data, fit HMM + BN (~5 min)
python -m flight_agent train                             # course-wide training pipeline, W1-W12 (~10 min)
streamlit run training_dashboard.py                      # watch training live (or start a run from it)
python -m flight_agent decide --dest KBOS --time "2026-02-07 17:30" --fuel 60 --full --brief
python -m flight_agent backtest --n-test 120 --n-train 80
streamlit run app.py                                     # interactive dashboard
python -m flight_agent evaluate                          # paired statistics on the backtest episodes
python -m pytest                                         # 113 tests (no network)
python -m flight_agent course-map
```

## JEV (TypeSafe decision model)

Only the key is needed. Put it in `.env`:

```
JEV_API_KEY=...
```

The base URL (`https://api.typesafe.ai`) and the model (`jev-latest`) are defaults. `JEV_BASE_URL`, `JEV_MODEL`
and `JEV_TIMEOUT` are optional overrides, and the vendor's `TYPESAFE_API_KEY` name also works.
`python -m flight_agent llm-check` lists the models and asks one test question.

JEV is a *decision model*, not a text generator. The client (`flight_agent/llm/jev_client.py`) calls
`POST /v1/systemone` with a `state` and typed questions (`noul` yes/no, `choice`, `score`), and gets back
probabilities. `flight_agent/llm/jev_advisor.py` uses it as an **independent second opinion** (Week 9 RAG).
JEV receives the evidence records retrieved from the knowledge graph (METAR, TAF, PIREP, runway facts) and
the flight's situation. The agent's own computations are left out, so JEV's answer is not an echo of the
agent. It is asked three questions:

| Question | Type | Answer |
|---|---|---|
| What should the flight do: PROCEED, WAIT or REROUTE? | choice | probability of each option |
| Will the destination be landable before the holding fuel runs out? | noul | P(yes) |
| How risky is an approach right now (low .. very high)? | score | level + probabilities |

The opinion is added to the briefing as one more cited record (`[S#]`). Disagreement with the agent is
flagged ("strongly" if JEV gives the agent's action under 20%). **JEV never makes the decision.** The rule book
stays a hard constraint (an approach ban overrides a PROCEED from JEV), and the expected-utility analysis
has the final say. Without a key, or if the API fails, the cited briefing is produced without the opinion.

## How one decision is made

```
percepts (METAR, TAF, PIREP, fuel)
  -> W9  knowledge graph snapshot: provenance on every claim, ontology (FZRA -> FreezingPrecipitation -> IcingHazard),
         TAF base group = default, TEMPO/PROB = time-scoped exception, amended TAF supersedes (retraction)
  -> W6  rule book: approach ban (14 CFR 121.651), fuel rules, 1-2-3 rule -> permitted actions (safety shield)
  -> W7  first-order KB: SuitableAlternate(x) <= runway, range, alternate minimums, no severe hazard
  -> W2  A* over airway legs (PIREP hazard penalties) to the best alternate; admissible, consistent heuristic
  -> W11 HMM over {VFR, MVFR, IFR, LIFR, BLM} x dwell (semi-Markov: how long the category has lasted
         changes how likely it is to end): filter recent METARs; TAF treated as a noisy sensor of
         the future (verification matrix per lead time, tempered); forward-backward + Viterbi
  -> W11 freezing-precipitation survival model: P(still freezing | spell age) keeps the approach ban alive
  -> W10 Bayesian network: P(missed approach | category, precipitation, crosswind, icing, runway, wind shear),
         CPTs learned from data + noisy-OR, variable elimination
  -> W4/W12 expectimax over HOLD/APPROACH/DIVERT vs nature with risk-averse exponential utility
  -> W12 P(land | hold) calibration: Platt map learned on training replays; off by default
         (FLIGHT_HOLD_CALIBRATION=1 applies it when the approach is banned)
  -> W3/W4 cross-checks: minimax + alpha-beta (nature as adversary), MCTS, AND-OR guaranteed-safe plan
  -> W12 dominance, risk premium, one-shot decision network, VPI of waiting, sensitivity analysis
  -> W9  cited briefing (every sentence cites a record) + JEV second opinion
```

## Course coverage

| Week | Topic | Where | How it is used in the decision |
|---|---|---|---|
| 1 | Intelligent agents | `w01_agents/` | PEAS + environment properties; simple-reflex, model-based, goal-based, utility-based and learning agents all run in a **replay environment** of the real winter, scored by one performance measure |
| 2 | Search | `w02_search/` | BFS, DFS, IDS, UCS, greedy, A* (admissibility/consistency checks) find the diversion route; algorithm comparison table |
| 3 | Beyond classical search | `w03_beyond/` | Hill climbing (+restarts), simulated annealing, local beam and a genetic algorithm tune the learning agent; AND-OR search builds the contingency plan; belief states model holding without reports; LRTA* for online re-routing; MCTS (UCT) |
| 4 | Adversarial search | `w04_games/`, `planning/` | Expectiminimax with nature as the chance player (the main solver); minimax + alpha-beta with cutoff and evaluation function, nature as adversary (robust check); iterative deepening |
| 6 | Propositional logic | `w06_logic/` | Flight-rule KB; forward/backward chaining, CNF, resolution refutation and truth-table entailment (three ways, same answer) |
| 7 | First-order logic | `w07_fol/` | Unification, FOL forward/backward chaining, resolution; built-in predicates; proof tree for the chosen alternate |
| 9 | Knowledge graphs + RAG | `w09_knowledge/`, `llm/` | Knowledge graph, ontology, provenance, default and nonmonotonic reasoning, local and global GraphRAG, cited briefing + JEV second opinion |
| 10 | Bayesian networks | `w10_bayes/` | Approach-risk network; enumeration = variable elimination; rejection sampling, likelihood weighting, Gibbs; noisy-OR; Laplace-smoothed learning; fuzzy sets and Dempster-Shafer |
| 11 | Temporal models | `w11_temporal/` | HMM filtering, prediction, smoothing, Viterbi; semi-Markov durations by state augmentation (category, dwell) with hazards learned from run lengths; conditioned transitions for the planner; Kalman trend with sensor-fault gate; particle filter |
| 12 | Simple decisions | `w12_decisions/` | Expected utility / MEU; exponential utility, certainty equivalent, risk premium; multi-attribute utility and dominance; decision network; VPI; myopic information gathering; sensitivity; optimizer's curse |

The tests reproduce the lecture numbers. Examples: minimax tree value 3 with two leaves pruned,
burglary 0.284, sprinkler 0.3, umbrella 0.818 / 0.883, fair EU 60 vs 65 and threshold 0.35,
VPI 21 and 12.5, certainty equivalent 49 and risk premium 9, optimizer's curse 75, site survey 60.

## Data and honesty rules

* The agent reads only `dataset/data/raw`, exactly as downloaded (METAR, TAF, PIREP, OurAirports), and never
  modifies it. The 25 METAR corrections found by the fix-errors notebook (typos such as 62 1/2SM -> 2 1/2SM and
  101 kt -> 10 kt, a stray report) are applied in code (`flight_agent/data/metar_fixes.py`), together with
  range checks that screen any raw file added later. Each change is logged to
  `dataset/data/processed/metar_corrections_applied.csv`. Derived caches go to `dataset/data/processed`
  (see `dataset/reports/data_processing_log.md`, section 3).
* `python -m flight_agent.data.fetch_iem --winters 2015-2024` downloads the earlier winters with the same IEM
  queries as `raw/README.md` (only the dates change) and logs each file in `raw/downloads_manifest.csv`.
  These winters (about 320 MB) are gitignored; only 2025-26 is in the repository.
  Then run `python -m flight_agent train --rebuild-data`. `python -m flight_agent.data.qc` writes per-winter
  quality tables (`reports/data_qc_by_winter.md`).
* Every query is **as of** a time: latest METAR / TAF / PIREP issued at or before it. There is no look-ahead.
* The default models are learned on every winter before Feb 2026 (Nov 2015 – Jan 2026). The backtest scores
  agents on Feb–Mar 2026, and outcomes come from the weather that was actually observed afterwards. The split is
  set by `FLIGHT_TRAIN_END` / `FLIGHT_TEST_END` (see the rolling-origin section).
* Cost figures (`config.CostModel`) and noisy-OR inhibitions are stated assumptions. Sensitivity
  analysis shows where each decision flips.

## Training pipeline (whole course) and the training dashboard

`python -m flight_agent train` runs one pipeline that covers every week of the course. It uses the
training months only (before `TRAIN_END`). The only stage that touches Feb–Mar is the last check, and it
never feeds a parameter. Each stage is labelled by what it does:

- **Learn:** fit parameters to data.
- **Build:** compile a knowledge structure.
- **Verify:** check a property on every case.
- **Evaluate:** score against data.

| Week | Stage | Kind | What happens |
|---|---|---|---|
| W2 | Airway graph and routes | build + verify | A* routes for all 132 airport pairs. BFS, DFS, IDS, UCS, greedy and A* are compared on nodes expanded and optimality. The heuristic is checked admissible and consistent for every origin and goal. Records how often PIREP hazards penalise each airway leg |
| W6 | Rule book | verify | Rules evaluated for all 256 combinations of percepts. Forward chaining, resolution and truth tables must agree on every one. Safety theorems are proved from the rules alone, plus one deliberate non-theorem that must fail |
| W9 | GraphRAG index | build | Knowledge-graph snapshots every 18 h. Counts ontology classes, amended-TAF retractions and airport communities, and writes community reports |
| W7 | FOL alternates | build + verify | `SuitableAlternate(x)` asked for every airport at every snapshot. Forward chaining must equal backward chaining. Records how often each airport qualifies and why rejected ones fail |
| W11 | HMM | learn | Transition model, TAF sensor model, semi-Markov hazards, TAF weight |
| W10 | Bayes net | learn + evaluate | Probability tables from about 27k hourly rows. Scored on unseen months against a network with no edges. Sampling algorithms checked against exact inference |
| W11 | Freezing persistence | learn | Survival table P(still freezing | spell age, minutes ahead) from training-month freezing-precipitation spells |
| W11 | Filters | learn | Kalman noise fitted by one-step prediction error and compared with persistence; adopted only if it beats persistence. Particle-filter error against the number of particles |
| W12 | Hold calibration | learn | Replays about 1,100 training scenarios in parallel (`--workers`), records the planner's P(land if hold) against what happened, and picks none / Platt / beta by storm-day grouped 5-fold CV. Adopted only if CV log-loss is at least 2% better (`--no-calibrate`, `--calibration-n`). The agent applies it only with `FLIGHT_HOLD_CALIBRATION=1` |
| W3 | Local search | learn | The learning agent's three thresholds, by five local-search algorithms |
| W1 | Agent tournament | evaluate | Five agent programs scored by the same performance measure on held-out training scenarios |
| W12 | Decision analysis | evaluate | How often risk aversion changes the choice. Dominated actions. Value of knowing the weather 30 min ahead against the cost of waiting for it. The optimizer's curse of the tuning stage, with its Bayesian shrinkage correction |
| W4 | Evaluation function | learn | A linear evaluation function for depth-limited game search, fitted to exact expectimax values. Compared with the hand-written one on unseen situations |
| W11 | Validation | evaluate | Forecast log-loss on the test months (held out) |

Models and `course_artifacts.json` are written to `dataset/data/processed/` only after every stage succeeds.
At decision time the agent can reuse two results: the learned evaluation function, in the alpha-beta
cross-check, and the learned Kalman noise. Each is adopted only if it beats what it would replace. In the
current run neither does:
- The best Kalman setting only matches persistence ("next visibility = last report").
- The learned evaluation function fits values much better (R² 0.66 vs −0.28), but picks the optimal action
  slightly less often in shallow search. At depth 2 it chooses the optimal action 67% of the time vs 75% for
  the hand-written one; at depth 4, 94% vs 97%.

`streamlit run training_dashboard.py` shows a run live, refreshing every 2 s:
- **Overview:** status, progress and time left for every stage, grouped by week, with each finished stage's
  result and the log.
- **One view per week:** that week's charts and tables.

You can reopen earlier runs from the sidebar, or start a new one there. Options: `--no-tune`, `--rebuild-data`,
`--n-train`, `--n-heldout`, `--n-decisions`, `--n-validation`.

## Weather durations (semi-Markov)

A first-order Markov chain gives every weather state the same chance of ending every 15 minutes. The
data say otherwise: a below-minimums spell under 1 h old ends in the next 15 min with probability 0.18,
one older than 4 h with probability 0.06. The default model therefore tracks (category, dwell). The hazard
P(leave | dwell) is learned per dwell bucket from observed runs, and the planner's state carries the dwell,
so a 4-hour fog is not expected to lift as fast as one that formed 15 minutes ago. To compare,
`FlightDecisionAgent(durations="markov")` (or the dashboard's sidebar switch) gives the old first-order model.

Result: it is **not cheaper**. On the Feb–Mar 2026 test flights both agents make the same first decision on 118
of 120 ($11,526 vs $11,522 per flight; paired difference -$4, CI [-$81, $59]). Over the five rolling-origin test
winters they differ on 6 of 1,000 flights ($37, CI [-$100, $219]).
The TAF evidence already carries most of the persistence, so adding the duration model mainly double-counts
it for old spells. See
`reports/backtest_report.md` for the per-age calibration table and the episode-level comparison.

## Hold calibration and the evaluation harness (Week 12)

Trained on one winter, the planner's own P(land if hold) was overconfident when the approach is banned: it
said 0-2% where 4-6% of holds actually landed, and 55% where 38% did. Its log-loss (0.477) was worse than always
forecasting the base rate (0.468). `w12_decisions/calibration.py` chooses none / Platt / beta by storm-day
grouped CV on approach-banned training decisions. When switched on (`FLIGHT_HOLD_CALIBRATION=1`), the agent
re-scores HOLD with the calibrated probability. It is **off by default**, because it did not pay off over the
rolling-origin test winters (next section). Training still fits the map and the backtest reports the calibrated
agent as an ablation.
Trained on ten winters, the raw probability is already much better than the base rate on 713 such decisions
(CV log-loss 0.389 vs 0.462). Platt still wins, narrowly (0.378), with a milder map.

`python -m flight_agent evaluate` (`evaluation/harness.py`) compares every agent with the full agent on the same
flights: mean cost, regret against the hindsight oracle, CVaR95 regret, a block bootstrap over storm days and
an exact McNemar test. Every look at the test months is logged in `reports/test_set_looks.jsonl`.

Test months Feb–Mar 2026, 120 flights on 23 storm days:

| agent | training winters | agreement with oracle % | mean cost $ | mean regret $ | CVaR95 regret $ |
|---|---|---|---|---|---|
| calibrated (the default then) | 1 | 81.7 | 11,547 | 1,100 | 14,157 |
| uncalibrated | 1 | 88.3 | 11,895 | 1,448 | 27,997 |
| calibrated (ablation) | 10 | 81.7 | 11,517 | 1,070 | 14,157 |
| uncalibrated, **default** | 10 | 88.3 | 11,526 | 1,079 | 19,908 |
| best reflex agent | 10 | 93.3 | 28,735 | 18,288 | 312,324 |

The calibrated agent holds more often. Most of those extra holds end in a diversion anyway, so agreement drops
(McNemar p = 0.039). With one winter the cost gain looked large but was not significant (+$348 per flight for
the uncalibrated agent, 95% CI [-$568, +$1,459]). With ten winters it is gone on these flights ($9, CI
[-$656, +$579]), and over five more test winters the uncalibrated agent is slightly cheaper (next section).
The single-winter run is archived in `reports/single_winter_2025-26/`.

## More winters and rolling-origin evaluation

`dataset/data/raw` now holds eleven winters for the same 12 airports: 579,078 METARs, 161,989 TAFs and 217,504
PIREPs. Coverage is 99.5–100% in every winter. Ten station-winters are flagged for a look, not excluded: eight
category shifts that are plausible weather, and KACK 2019-21 with 6–7% of reports missing visibility. PIREP
volume roughly triples from 2015-16 to 2025-26. See `reports/data_qc_by_winter.md` and
`dataset/reports/data_processing_log.md` (section 5).

`flight_agent/evaluation/rolling.py` trains on every winter before a test winter and tests on that winter
(expanding window), for test winters 2020-21 to 2024-25 (200 flights each) plus the headline split. Each fold
writes its models to `dataset/data/processed/rolling_origin/<fold>/` and its reports to
`reports/rolling_origin/<fold>/`. `python -m flight_agent.evaluation.rolling summarize` pools the five
rolling winters into one paired harness: `reports/rolling_origin/summary.md`. The folds ran with calibration
on, so the calibrated agent is the reference ("full agent") in those files.

| test winter | calibrated regret $ | uncalibrated regret $ | best baseline regret $ | uncal − cal cost $ [95% CI] |
|---|---|---|---|---|
| 2020-21 | 2,329 | 2,069 | 11,088 | -260 [-586, -23] |
| 2021-22 | 1,294 | 1,043 | 12,412 | -251 [-573, 135] |
| 2022-23 | 1,306 | 1,025 | 21,656 | -281 [-763, 135] |
| 2023-24 | 900 | 1,146 | 1,381 | 246 [-388, 883] |
| 2024-25 | 1,550 | 1,312 | 12,044 | -238 [-910, 417] |
| pooled (1,000 flights, 233 storm days) | 1,476 | 1,319 | 11,746 | -157 [-384, 77] |

What this shows:

* The utility-based agent beats every baseline in every winter. Pooled, it saves $10,270–11,007 per flight
  (CIs exclude zero). Baselines reach fuel emergencies on 5 of 1,000 flights, the utility-based agents on none.
* Calibration does **not** carry over. The uncalibrated agent is cheaper in four of five winters and agrees with
  the oracle 3.8 points more often (McNemar p < 0.001). The pooled cost difference is not significant, and tail
  regret is about the same (CVaR95 $24,864 vs $23,457). So the agent no longer applies it by default.
* More winters barely improve the forecast (`reports/learning_curve.md`). On Feb–Mar 2026, semi-Markov log-loss
  goes from 1.173 (1 winter) to 1.170 (11); on 2024-25 from 1.095 (1) to 1.092 (9). The TAF weight is 0.25 in
  every case. This suggests the limit is the five-state model, not the amount of data.

## Running on the ISU HPC

Training and evaluation run on the cluster (Slurm, `compute` partition), not the laptop. From the cluster
project folder:

```bash
bash hpc/setup_env.sh                 # once: conda-forge env pinned to the laptop's versions
sbatch hpc/train_calibrate.slurm      # tests, train --rebuild-data, full tests, backtest, accuracy, evaluate

# multi-winter run
P=$(sbatch --parsable hpc/multi_winter_prep.slurm)                                # store, QC, tests, learning curve
F=$(sbatch --parsable --dependency=afterok:$P --array=0-5%2 hpc/rolling_origin.slurm)
sbatch --dependency=afterok:$F hpc/rolling_summary.slurm                           # pooled harness
```

The single-winter job used 12 CPUs and took 19 min (job 65898). The multi-winter prep took 34 min (job 65911).
Each rolling fold took 47–56 min on 4 CPUs, two at a time (array 65912), and the summary took 1 min. Copy `dataset/data/processed/` and `reports/` back to the
laptop; the pickles load there because the versions match. Copy only the code, the raw data and the tests
across, never `.env`. Logs go to `hpc/logs/`.

## Known limitations

* Gibbs sampling mixes poorly in the approach network because `P(BelowMins | Category)` is
  near-deterministic. Exact inference (variable elimination) is what the agent uses.
* The TAF sensor model ignores how long the current spell has lasted, so with the semi-Markov chain the
  forecast double-counts persistence for spells older than about 2 h (slightly pessimistic). The proper fix
  is an age-dependent TAF verification matrix.
* Holding and approach outcomes use 15-minute epochs and five weather states. ATC, traffic and
  runway configuration are not modelled.
* The network contains only the 12 airports that have weather data.
