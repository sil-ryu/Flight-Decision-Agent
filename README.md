# Flight Decision Agent — wait or reroute when the weather is uncertain

An AI agent for one of the hardest calls in winter flying. The aircraft is at the approach fix of a
US-Northeast airport, the weather is at or below landing minimums, and every 15 minutes the agent decides:

- **PROCEED**: fly the approach now;
- **WAIT**: hold and hope the weather lifts;
- **REROUTE**: divert to an alternate airport.

The agent uses real weather reports, not simulated ones: METAR observations, TAF forecasts, pilot reports
(PIREPs) and OurAirports runway data. They cover 12 airports over eleven winters (Nov–Mar, 2015-16 to 2025-26).
It was built for the AI Principles course and uses every course topic (weeks 1–12) *inside* the decision, not
as separate demos.

## Results at a glance

Agents are replayed against the weather that actually happened. Each flight's cost uses the cost model in
`flight_agent/config.py` (minutes airborne, delay, diversion, missed approaches, second diversion, and a $2M
placeholder for a fuel emergency). **Regret** is the extra cost compared with a hindsight oracle that knew the
future weather.

**Held-out test months, Feb–Mar 2026**: 120 flights on 24 storm days, models trained on Nov 2015 – Jan 2026:

| agent | agreement with oracle % | mean cost $ | mean regret $ | CVaR95 regret $ | fuel emergencies |
|---|---|---|---|---|---|
| simple reflex | 93.3 | 11,467 | 2,670 | 39,878 | 0 |
| model-based reflex | 90.0 | 11,679 | 2,882 | 39,051 | 0 |
| goal-based (TAF) | 83.3 | 11,836 | 3,039 | 37,246 | 0 |
| learning (tuned thresholds) | 85.0 | 11,899 | 3,103 | 38,085 | 0 |
| utility-based, Markov durations (ablation) | 87.5 | 10,635 | 1,839 | 21,657 | 0 |
| utility-based, age-only durations (ablation) | 88.3 | 10,578 | 1,781 | 21,657 | 0 |
| utility-based, calibrated (ablation) | 85.8 | 10,627 | 1,831 | 19,809 | 0 |
| **utility-based (full agent)** | 90.8 | **10,151** | **1,354** | **17,672** | 0 |

The utility-based agent has the lowest cost and tail regret. No flight in this sample ends in a fuel emergency,
so its lead over the baselines is modest ($1,316–1,749 per flight); the 95% CI excludes zero against the
learning agent. The simple-reflex agent agrees with the oracle most often because it never holds, but its misses
are expensive. The rolling-origin evaluation below is the stronger test.

**Rolling-origin evaluation**: train on every earlier winter, test on the next one. Five test winters, 1,000
flights on 233 storm days:

| test winter | utility-based regret $ | best baseline regret $ |
|---|---|---|
| 2020-21 | 2,030 | 11,222 |
| 2021-22 | 1,321 | 12,925 |
| 2022-23 | 1,207 | 21,778 |
| 2023-24 | 1,285 | 1,699 |
| 2024-25 | 1,823 | 12,555 |
| pooled | 1,533 | 12,066 |

"Utility-based" is today's default agent: semi-Markov durations with the covariate hazard for below-minimums
weather (item 5), one weather model shared by all airports, hold calibration off, default risk settings. Both
tables come from the same runs (`reports/rolling_origin/`, copied from `reports/final_eval/`).

The utility-based agent is cheaper than every baseline in every test winter. Pooled, it saves about $10.5k per
flight, and the 95% confidence intervals exclude zero. The baselines ran into fuel emergencies on 5 of 1,000
flights; the utility-based agent on none. Leaving emergencies out, its regret is still lower pooled ($1,533 vs
$2,030–2,767) and in four of five winters; in 2020-21 every baseline did better (goal-based $1,188, model-based reflex $1,576, simple reflex
$1,843, learning $1,886, against $2,030).

What helped, measured the same way (cost of the agent without it, minus the full agent's):
- A covariate model of how long below-minimums weather lasts (item 5): $105 per flight over the rolling folds
  (CI [−$17, $234]) and $427 on the headline test (CI [$6, $823]); better forecasts in all 11 held-out winters.
- Semi-Markov durations, once the hazard has covariates: $146 over the rolling folds (CI [$11, $312]) and $485 on
  the headline test (CI [$80, $859]).

What did **not** help:
- Recalibrating the hold probability (Week 12 Platt scaling): $182 more per flight (CI [−$27, $382]) and 4.4
  points less agreement with the oracle.
- Per-airport weather models (item 4) and condition-dependent weather transitions (item 8): better forecasts in
  isolation, no better decisions; both off by default.
- Tuning the risk tolerance and a hold penalty (item 6): the defaults were within 0.14 SE of the best everywhere.
- Stacking the HMM with the TAF and JEV (item 7), and an AggreVaTe-trained evaluation function (item 9).
- Training on more winters, for the weather forecast.

Details are in [Evaluation](#evaluation).

**In a realistic world** whose rules come from the regulations and whose approach outcomes come from real flights,
and against baselines that share the agent's rule book, the lead shrinks to $286 per flight [$36, $569] after two
post-hoc fixes. Learning landing chances from real flights is worth $3,414 per flight
([details](#a-realistic-world-from-real-flights)).

## Quick start

Requires Python 3.12.

```bash
python -m venv .venv && .venv\Scripts\activate           # Windows; on Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                                    # optional: paste a JEV key (see "JEV second opinion")

python -m flight_agent.data.fetch_iem --winters 2015-2024 # optional: download the ten earlier winters (~320 MB)
python -m flight_agent build                              # cache the data, fit the weather HMM and Bayes net
python -m flight_agent train                              # course-wide training pipeline, W1-W12
python -m flight_agent decide --dest KBOS --time "2026-02-07 17:30" --fuel 60 --full --brief
streamlit run app.py                                      # interactive dashboard (localhost only)
```

The repository holds the 2025-26 winter only. Without the download step the agent trains on Nov 2025 – Jan 2026
and still runs; the published results use all eleven winters.

| command | what it does |
|---|---|
| `python -m flight_agent build` | Load the raw files, apply the METAR corrections, cache the store, fit the HMM and Bayes net |
| `python -m flight_agent train` | Training pipeline over every course week, with a live progress log (`--rebuild-data`, `--workers`, `--no-tune`, `--no-calibrate`) |
| `python -m flight_agent decide …` | One decision with its full reasoning (`--full` adds the teaching cross-checks, `--brief` the cited briefing) |
| `python -m flight_agent backtest --n-test 120 --n-train 80` | Replay all agents on the test months |
| `python -m flight_agent.evaluation.accuracy` | Score first actions against the hindsight oracle |
| `python -m flight_agent evaluate` | Paired statistics on the backtest episodes |
| `python -m flight_agent.evaluation.rolling env <k>` / `summarize` | Rolling-origin folds and their pooled summary |
| `python -m flight_agent.evaluation.learning_curve` | Forecast quality against the number of training winters |
| `python -m flight_agent.data.qc` | Data-quality tables per station and winter |
| `python -m flight_agent llm-check` | Test the JEV connection |
| `python -m flight_agent course-map` | Where each course topic lives in the code |
| `streamlit run training_dashboard.py` | Watch a training run live, or start one |
| `python -m pytest` | 115 tests, no network needed |

## Repository layout

```
flight_agent/
  agent.py              the decision pipeline (FlightDecisionAgent.decide)
  config.py             stations, cost model, train/test split, switches (environment variables)
  data/                 raw-file loaders, METAR corrections, IEM downloader, data-quality tables
  w01_agents/ … w12_decisions/   one package per course week (see "Course coverage")
  planning/             the flight decision model solved by expectimax
  llm/                  JEV client and second-opinion advisor
  training/             course-wide training pipeline and its stages
  evaluation/           replay backtest, hindsight oracle, paired harness, rolling origin, learning curve
app.py                  decision dashboard (Streamlit)
training_dashboard.py   live training dashboard (Streamlit)
tests/                  unit and integration tests, including the lecture examples
hpc/                    Slurm scripts used for training and evaluation on a cluster
dataset/
  data/raw/             IEM and OurAirports files exactly as downloaded (README.md lists the queries)
  data/interim/         notebook outputs: fixed and cleaned tables with change logs
  data/processed/       ML-ready tables (tracked); agent caches and models (not tracked)
  notebooks/            data story, errors, missing values and final table for each data source
  reports/data_processing_log.md   every cleaning decision, with evidence
reports/                backtest, accuracy, harness, rolling-origin, learning-curve and QC reports
research_notes/         literature notes behind reports/Pattern learning for flight diversion decisions.md
```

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
  -> W10-11 per-airport transition rows and hazards, shrunk toward the pooled model (empirical Bayes; off by
         default, FLIGHT_POOLING=1)
  -> W11 below-minimums hazard with covariates (margins, trends, dew point, hour, TAF) replaces the age-only row;
         Venn-Abers interval on P(landable before the fuel runs out)
  -> W11 freezing-precipitation survival model: P(still freezing | spell age) keeps the approach ban alive
  -> W10 Bayesian network: P(missed approach | category, precipitation, crosswind, icing, runway, wind shear),
         CPTs learned from data + noisy-OR, variable elimination
  -> W4/W12 expectimax over HOLD/APPROACH/DIVERT vs nature with risk-averse exponential utility
  -> W12 P(land | hold) calibration: learned on training replays; off by default (FLIGHT_HOLD_CALIBRATION=1)
  -> W3/W4 cross-checks: minimax + alpha-beta (nature as adversary), MCTS, AND-OR guaranteed-safe plan
  -> W12 dominance, risk premium, one-shot decision network, VPI of waiting, sensitivity analysis
  -> W9  cited briefing (every sentence cites a record) + JEV second opinion
```

The rule book is a hard constraint. An approach that the rules ban is never chosen, whatever the expected
utility or the JEV opinion says.

## Course coverage

| Week | Topic | Where | How it is used in the decision |
|---|---|---|---|
| 1 | Intelligent agents | `w01_agents/` | PEAS and environment properties. Simple-reflex, model-based, goal-based, utility-based and learning agents all run in a **replay environment** of the real winters, scored by one performance measure |
| 2 | Search | `w02_search/` | BFS, DFS, IDS, UCS, greedy and A* (admissibility and consistency checked) find the diversion route; algorithm comparison table |
| 3 | Beyond classical search | `w03_beyond/` | Hill climbing (with restarts), simulated annealing, local beam and a genetic algorithm tune the learning agent; a grid search with a one-standard-error rule tunes the utility agent's risk settings on regret and CVaR95. AND-OR search builds the contingency plan; belief states model holding without reports; LRTA* for online re-routing; MCTS (UCT) |
| 4 | Adversarial search | `w04_games/`, `planning/` | Expectiminimax with nature as the chance player (the main solver); minimax + alpha-beta with cutoff and evaluation function, nature as adversary (robust check); iterative deepening; evaluation function learned by least squares and AggreVaTe-style imitation of the exact solver |
| 6 | Propositional logic | `w06_logic/` | Flight-rule KB; forward and backward chaining, CNF, resolution refutation and truth-table entailment (three ways, same answer) |
| 7 | First-order logic | `w07_fol/` | Unification, FOL forward and backward chaining, resolution; built-in predicates; proof tree for the chosen alternate |
| 9 | Knowledge graphs + RAG | `w09_knowledge/`, `llm/` | Knowledge graph, ontology, provenance, default and nonmonotonic reasoning, local and global GraphRAG, cited briefing and JEV second opinion |
| 10 | Bayesian networks | `w10_bayes/` | Approach-risk network; enumeration and variable elimination; rejection sampling, likelihood weighting, Gibbs; noisy-OR; Laplace-smoothed learning; fuzzy sets and Dempster-Shafer |
| 11 | Temporal models | `w11_temporal/` | HMM filtering, prediction, smoothing and Viterbi; semi-Markov durations by state augmentation (category, dwell) with hazards learned from run lengths; covariate (discrete-time logistic) hazard of below-minimums spells; per-airport models by empirical-Bayes partial pooling; ordered-logit transitions (evaluated, off); freezing-precipitation survival model; Kalman trend with sensor-fault gate; particle filter |
| 12 | Simple decisions | `w12_decisions/` | Expected utility and MEU; exponential utility, certainty equivalent, risk premium; multi-attribute utility and dominance; decision network; VPI; myopic information gathering; sensitivity; optimizer's curse; probability calibration; Venn-Abers intervals and a break-even low-confidence flag; stacking of the HMM, TAF and JEV probabilities |

The tests reproduce the lecture numbers. Examples: minimax tree value 3 with two leaves pruned, burglary 0.284,
sprinkler 0.3, umbrella 0.818 / 0.883, fair EU 60 vs 65 and threshold 0.35, VPI 21 and 12.5, certainty
equivalent 49 and risk premium 9, optimizer's curse 75, site survey 60.

## Data

**Sources.**
- METAR, TAF and PIREP archives of the Iowa Environmental Mesonet (IEM).
- OurAirports runway data.
- Exact queries and download times: `dataset/data/raw/README.md`. Each earlier-winter file is logged in
  `dataset/data/raw/downloads_manifest.csv`.

Eleven winters give 579,077 METARs, 161,989 TAF products and 217,504 PIREPs for KACK, KALB, KBDL, KBOS, KEWR,
KHPN, KISP, KJFK, KLGA, KMHT, KORH and KPVD.

**Cleaning.**
- The agent reads only `dataset/data/raw`, exactly as downloaded, and never modifies it.
- The 26 METAR corrections found in the data notebooks are applied in code (`flight_agent/data/metar_fixes.py`).
  They include typos such as 62 1/2SM -> 2 1/2SM and 101 kt -> 10 kt, and two stray reports.
- Range checks screen every winter: an impossible value becomes missing, never a guess.
- On 2025-26 the result is identical, column by column, to the notebooks' `dataset/data/interim/metar_fixed.parquet`.
- Every change is logged to `dataset/data/processed/metar_corrections_applied.csv`. Every decision and its
  evidence is in `dataset/reports/data_processing_log.md`.

**Quality by winter** (`reports/data_qc_by_winter.md`).
- Coverage is 99.5–100% of hours in every station-winter.
- Ten station-winters are flagged for a look, not excluded:
  - eight category shifts that are consistent with year-to-year weather;
  - KACK 2019-21, where 6–7% of reports lack visibility.
- PIREP volume roughly triples from 2015-16 to 2025-26. That reflects reporting, not weather.

**ML-ready tables.** The dataset notebooks (`dataset/notebooks/<source>_01_story` … `_04_final`) also build
cleaned 2025-26 tables in `dataset/data/processed/`. The main one is `ml_dataset.parquet`: 217,440 rows that
predict the flight category 1–5 h ahead, described in `ml_dataset_README.md`.

**Honesty rules.**
- Every query is *as of* a time: the latest METAR, TAF or PIREP issued at or before it. There is no look-ahead.
- Models learn only from data before `FLIGHT_TRAIN_END` (default 2026-02-01). The test months never feed a
  parameter.
- Every look at test data is logged in `reports/test_set_looks.jsonl`.
- Costs and noisy-OR inhibitions are stated assumptions; sensitivity analysis shows where each decision flips.

## Training pipeline and dashboard

`python -m flight_agent train` runs one pipeline that covers every course week on the training months. Each
stage either **learns** parameters, **builds** a knowledge structure, **verifies** a property on every case or
**evaluates** against data:

| Week | Stage | Kind | What happens |
|---|---|---|---|
| W2 | Airway graph and routes | build + verify | A* routes for all 132 airport pairs; search algorithms compared; heuristic checked admissible and consistent for every origin and goal |
| W6 | Rule book | verify | Rules evaluated for all 256 percept combinations; forward chaining, resolution and truth tables must agree; safety theorems proved, plus one deliberate non-theorem that must fail |
| W9 | GraphRAG index | build | Knowledge-graph snapshots every 18 h; ontology classes, amended-TAF retractions, airport communities and community reports |
| W7 | FOL alternates | build + verify | `SuitableAlternate(x)` for every airport at every snapshot; forward chaining must equal backward chaining |
| W11 | HMM | learn | Transition model, TAF sensor model, semi-Markov hazards, TAF weight |
| W10 | Bayes net | learn + evaluate | Probability tables from hourly rows, scored on unseen months against a network with no edges; sampling checked against exact inference |
| W11 | Freezing persistence | learn | Survival table P(still freezing \| spell age, minutes ahead) |
| W11 | Filters | learn | Kalman noise fitted by one-step prediction error (adopted only if it beats persistence); particle-filter error against particle count |
| W12 | Hold calibration | learn | Replays training scenarios in parallel, records the planner's P(land if hold) against what happened, picks none / Platt / beta by storm-day grouped CV |
| W3 | Local search | learn | The learning agent's three thresholds, by five local-search algorithms |
| W1 | Agent tournament | evaluate | Five agent programs on held-out training scenarios |
| W12 | Decision analysis | evaluate | Where risk aversion changes the choice, dominated actions, value of waiting for information, the optimizer's curse with Bayesian shrinkage |
| W4 | Evaluation function | learn | Linear evaluation function for depth-limited search, fitted to exact expectimax values |
| W11 | Validation | evaluate | Forecast log-loss on the held-out months |

Models and `course_artifacts.json` are written only after every stage succeeds. A learned component replaces
a hand-written one only if it beats it. In the current run, neither the Kalman noise nor the learned
evaluation function does.

`streamlit run training_dashboard.py` shows a run live: progress and time left per stage, and one view per
week with its charts and tables. Earlier runs (`reports/training/`) can be reopened from the sidebar.

## Evaluation

**Replay backtest** (`evaluation/backtest.py`).
- A test flight starts at an airport whose latest report is LIFR or below minimums, with a random amount of
  holding fuel.
- Each agent flies it against the weather that actually followed.
- The agents compared: simple reflex, model-based reflex, goal-based (TAF), learning (thresholds tuned by local
  search), the full utility-based agent, and ablations of it.
- The model-based reflex agent holds while the ceiling or visibility has improved over the last two hours. An
  earlier version judged the trend by the weather category, which is always the worst one below minimums, so it
  could never hold. It was fixed and re-run on the same scenarios of every fold with
  `python -m flight_agent.evaluation.rerun_baseline --agent "model-based reflex"`, which first re-runs the
  simple-reflex agent as a control and writes nothing unless that reproduces the stored results exactly.

**Hindsight oracle** (`evaluation/accuracy.py`). It tries every legal plan (hold k × 15 min, then approach or
divert to any alternate in range) against the observed weather and keeps the cheapest. Its first action is the
label; regret is the cost above it. Because every agent is compared with the same oracle on the same flights,
differences in regret between agents equal differences in cost.

**Harness** (`evaluation/harness.py`). Paired comparisons on the same flights:
- mean cost and regret;
- CVaR95 regret (the mean of the worst 5%);
- a block bootstrap that resamples whole storm days;
- an exact McNemar test for agreement.

**Rolling origin** (`evaluation/rolling.py`).
- Expanding window: train on every winter before a test winter, test on that winter (2020-21 to 2024-25,
  200 flights each).
- Each fold writes to its own `dataset/data/processed/rolling_origin/<fold>/` and `reports/rolling_origin/<fold>/`.
- The pooled harness is in `reports/rolling_origin/summary.md`.

### Findings

- **The utility-based agent wins where it matters.** Most of the baselines' cost comes from rare, extreme
  episodes. All five fuel emergencies in the rolling winters look the same: 20 min of holding fuel, a destination
  below minimums, every baseline flies two missed approaches and runs out of fuel, while the utility-based agent
  diverts at once (for example KORH 2022-11-16 and 2025-03-29, KALB 2021-01-16). Leaving emergencies out, the
  utility-based agent is still ahead pooled ($500–1,230 per flight) and in four of five test winters, a far
  smaller gap than with them. The Feb–Mar 2026 sample has no such flight, and there the gap is small.
- **Hold calibration is off by default.**
  - Trained on one winter, the planner's P(land if hold) was worse than a constant base rate (log-loss 0.477 vs
    0.468), and Platt scaling fixed it.
  - Trained on ten winters, the raw probability is already good (0.389 vs 0.462).
  - Over the five rolling test winters, the calibrated agent was not cheaper. The uncalibrated agent was $182
    per flight cheaper, 95% CI [−$27, +$382], and agreed with the oracle 4.4 points more often (McNemar
    p < 0.001).
  - The map is still learned and reported as an ablation; `FLIGHT_HOLD_CALIBRATION=1` switches it on.
- **How long bad weather lasts depends on more than its age** (item 5, `w11_temporal/hazard.py`). A
  discrete-time logistic hazard for leaving below-minimums uses the spell's age plus the visibility and ceiling
  margins, their trends, dew-point spread, wind, precipitation, hour and whether the TAF lifts it. It beats the
  age-only table in all 11 held-out winters (log-loss 0.3435 -> 0.3285). In decisions it saves $105 per flight
  over the rolling folds (CI [−$17, $234]) and $427 on the headline test (CI [$6, $823]); it is on by default. Venn-Abers
  intervals on its "landable before the fuel runs out" probability (item 10) are narrow (mean width 0.002), so
  their low-confidence flag almost never fires.
- **Semi-Markov durations pay once the hazard has covariates.** A fog that has lasted 4 h really is less likely to
  lift. With the age-only table the two duration models differed on 6 of 1,000 rolling decisions; with the
  covariate hazard the Markov ablation costs $146 more over the rolling folds (CI [$11, $312], agreement 1.2
  points lower, McNemar p = 0.01) and $485 more on the headline test (CI [$80, $859]).
- **Better probabilities in isolation did not always pay** (one rule for all: a change counts if it improves
  the agent's decisions on held-out winters, not only its probabilities):
  - per-airport weather models by partial pooling (item 4, `w11_temporal/pooling.py`): forecasts slightly better,
    3 of 1,000 decisions differ ($36 in favour of one shared model, CI [−$5, $107]), and at KBDL on 2026-01-07
    they tip a freezing-drizzle case into a 15-minute hold; off by default (`FLIGHT_POOLING=1`);
  - condition-dependent transitions by ordered logit (item 8, `w11_temporal/ordered_logit.py`): the 15-minute
    forecast improves in every held-out winter, but the agent's 2-hour forecast gets worse in 4 of 6 test folds
    and decisions do not improve; off by default (`FLIGHT_ORDERED_LOGIT=1`);
  - stacking the HMM, the TAF and JEV (item 7, `evaluation/stacking.py`): recalibration does almost all the work,
    the TAF adds too little, JEV a little on the 100 cached pilot decisions; nothing deployed.
- **The default settings are as good as tuned ones** (item 6, `evaluation/policy_tuning.py`). Tuning the risk
  tolerance and a planning-only hold penalty on each fold's training flights (mean regret + 0.1 CVaR95, one-SE
  rule) never moved off the defaults: the best setting was within 0.14 SE and changed from fold to fold.
- **A learned evaluation function still loses to "divert now"** (item 9, `w04_games/aggrevate.py`). Training it
  AggreVaTe-style on the states the shallow search actually reaches lowers its depth-6 regret ($57 -> $45), but
  the hand-written evaluation is nearly exact (96–100% agreement with the full solution).
- **More winters barely improve the forecast** (`reports/learning_curve.md`). Log-loss on Feb–Mar 2026 goes
  from 1.173 with one training winter to 1.170 with eleven. The limit seems to be the five-state weather model,
  not the amount of data.
- **Where the remaining regret is.** Most misses are "held, should have diverted at once": holds that were
  rational bets (one 15-min hold costs about $2.6k, a diversion at least $35k) but lost.

Full tables: `reports/backtest_report.md`, `reports/evaluation_harness.md`, `reports/accuracy.json`,
`reports/rolling_origin/summary.md`. Each improvement has its own fold evaluation with an analysis at the end of
its summary: `reports/hazard_eval/` (item 5), `reports/pooling_eval/` (item 4), `reports/tilt_eval/` (item 8),
`reports/final_eval/` (the final defaults on every fold),
`reports/policy_eval/` (item 6), `reports/stacking/` (item 7), `reports/aggrevate/` (item 9). The single-winter
run is in `reports/single_winter_2025-26/`.

## The course instructor's pointers

The instructor asked for three changes: an information-gathering action ("wait for the next forecast update") with
its value of perfect information, the same decision put to JEV as a typed question and compared with the agent on
the same historical cases, and real flight data (BTS) to estimate and test P(delay | weather).

**Wait for the next weather update (Week 12, `w12_decisions/update_value.py`).** A decision network with the
decision PROCEED / REROUTE / WAIT and chance nodes WaitSteps (15-min epochs until the next report, learned from the
gaps between reports in the training winters, capped at the station's routine report), CatUpdate (weather model),
LandUpdate (Bayesian network) and AltOK. It gives the VPI of the next report, the myopic rule "ask if VPI > cost of
waiting", and the exact value of holding for the report and then approaching or diverting. The agent computes it
at every decision (`details["week12"]["wait_for_update"]`) and the dashboard shows it; it does not choose the
action. Evaluated on all 1,120 held-out first decisions (`python -m flight_agent.evaluation.update_value_eval`,
`reports/update_value/`):

| | Rolling folds (1,000) | Headline (120) |
|---|---|---|
| Brier of P(next report at or above minimums): agent / report-to-report table / persistence | 0.082 / 0.085 / 0.102 | 0.074 / 0.081 / 0.083 |
| Decisions with VPI > 0 (mean VPI) | 223 ($2,253) | 29 ($2,505) |
| Myopic rule asks for the report | 0 | 0 |
| Exact analysis holds for the report | 128 | 16 |
| Realized gain of holding for it, vs the best immediate action, when chosen | $5,561 [$1,961, $9,262] | $1,848 [−$5,048, $7,496] |
| Following the analysis for the first move, minus the full agent | −$77 [−$485, $320] | $458 [−$188, $1,707] |

The myopic rule never asks because it prices the wait (about $2.6k–$6.1k) as a separate cost, while holding has
value of its own; the planner, which holds and decides again after every report, already captures the value.

**JEV on the same decisions (`evaluation/jev_update_eval.py`, `reports/jev_update/`).** JEV was asked PROCEED /
WAIT / WAIT_FOR_UPDATE / REROUTE, P(next report at or above minimums) and P(landable before the fuel runs out) on all
120 headline first decisions and the 268 first decisions of all periods that start with the approach banned (355
cases, one call each, about 940k tokens, cached). Its input was the briefing evidence plus the landing minimums, the
cost assumptions and the time of the next routine report, with every calendar year masked. A first run without the
minimums (kept in `reports/jev_update/minimums_not_stated/`) had JEV treat LIFR as below minimums.

| | Headline (120) | Approach banned (268) |
|---|---|---|
| JEV's first moves | REROUTE 103, PROCEED 12, WAIT_FOR_UPDATE 5 | REROUTE 262, WAIT_FOR_UPDATE 6 |
| Agent's first moves | APPROACH 87, DIVERT 21, HOLD 12 | DIVERT 142, HOLD 126 |
| Agreement (approach / hold / divert) | 31% | 54% |
| Brier, P(next report OK): agent / JEV | 0.074 / 0.158 | 0.161 / 0.180 |
| AUC, P(landable in time): agent / JEV | 0.79 / 0.93 | 0.72 / 0.63 |
| JEV's first move minus the agent, per decision | +$21,303 [+$17,650, +$24,441] | +$2,535 [+$862, +$4,283] |

**Real flights (BTS, `data/fetch_bts.py`, `evaluation/bts_eval.py`, `reports/bts/`).** The BTS on-time records of
about 2.5 million flights scheduled to arrive at the 12 airports (Nov–Mar, 2015-16 to 2025-26) are downloaded
month by month, reduced to our airports (`python -m flight_agent.data.fetch_bts --winters 2015-2025`, about
40 min, into `processed/bts_arrivals.parquet`, not committed) and joined to the destination's latest report at the
scheduled arrival time. Then (`python -m flight_agent.evaluation.bts_eval learn | simcheck | agent | summarize`):

- **P(outcome | weather), learned on earlier months and tested on each held-out period (Week 10, Laplace-smoothed
  tables).** Diversions go from 0.11% of operated flights in VFR to 7.4% below minimums; the table beats the base
  rate by 7–13% in log-loss in every rolling test winter (3% on Feb–Mar 2026, interval includes zero). Late
  arrivals (18% in VFR, 36% below minimums) and extra airborne time depend on the destination's weather much less
  (0.6–1.6% and at most 1.1% better than the base rate).
- **The simulator's rules against real landings.** 8,017 real landings happened while the latest report showed
  freezing precipitation, and 12,598 below CAT I minimums (median visibility 1/4 SM, mostly CAT II/III airports).
  Of operated flights scheduled into freezing precipitation, 98.9% reached the destination (27% of those flights
  were cancelled before departure). The simulator fails every such approach, and that rule gives the agent most of
  its lead over the baselines, so **this lead does not carry over to real operations**.
- **The agent against real flights.** In the 479 slots of Feb–Mar 2026 in which 1,239 real flights were due while
  the approach was banned, the agent (60 min of holding fuel) held in 322, diverted in 117 and approached in 40;
  only 24 real flights diverted, no more often where the agent diverted (1.5%) than where it held (2.2%). The
  agent's mean P(land if it holds) was 0.35; 98% of the real flights landed.

### A realistic world from real flights

The real-flight check showed that the simulator's two strictest rules (no landing below CAT I, none in freezing
precipitation) are not how real operations work, and that most of the agent's lead rests on them. So there is now a
second world, chosen with `FLIGHT_WORLD=realistic` (`flight_agent/world.py`); the original is `strict`, the default.
The literature review behind it is [`reports/Realistic landing rules from real flights.md`](reports/Realistic%20landing%20rules%20from%20real%20flights.md).

- **Rules from the regulations (Week 6).** An approach may start while the visibility is at least the airport's lowest
  charted minimum: 1/8 SM at the seven CAT III airports (BOS, JFK, EWR, BDL, ORH, PVD, MHT), 1/4 SM at the other five.
  There's no ceiling test and no freezing-precipitation ban; the severe-icing PIREP ban stays. In both worlds an
  approach also needs fuel for a possible missed approach (15 min).
- **Outcomes from real flights.** Below CAT I or in freezing precipitation, an approach succeeds if real flights
  landed while that report was the latest, and fails if flights were due and none landed
  (`python -m flight_agent.data.availability` builds `processed/airport_availability.parquet` from the BTS records).
  A window with no traffic takes the status of the nearest window with traffic in the same bad-weather spell, up to
  2 hours away; otherwise a draw fixed by (airport, report time) against the airport's learned availability decides.
- **The agent learns its landing chances from real flights (Week 10)**, only from months before the cut-off, and
  treats a missed approach as evidence that the airport is closed until the next report.
- **Fair baselines**: `rule-book reflex` and `rule-book goal-based (TAF)` use the agent's own rule book.

The evaluation followed an analysis plan committed before scoring
([`reports/world_eval/ANALYSIS_PLAN.md`](reports/world_eval/ANALYSIS_PLAN.md)); results are in
[`reports/world_eval/summary.md`](reports/world_eval/summary.md). As planned, the agent's lead over the fairest
baseline came entirely from seven baseline fuel emergencies (see `reports/world_eval/first_scoring/`). Two fixes
made after seeing that (the missed-approach fuel rule and the persistence rule) are therefore reported as post hoc:

| Realistic world, 1,120 test flights | Mean regret | Fuel emergencies | Lands at destination |
|---|---|---|---|
| **utility-based (full agent)** | **$681** | 0 | 93.9% |
| rule-book goal-based (TAF) | $967 | 0 | 93.4% |
| rule-book reflex | $1,082 | 0 | 93.0% |
| same agent, expert BN below minimums | $4,095 | 0 | 84.6% |
| original agent (strict rules) | $6,028 | 0 | 79.4% |
| goal-based (TAF), original | $11,110 | 3 | 81.9% |

- The agent beats the fairest baseline by **$286 per flight [$36, $569]**. The difference isn't significant on flights
  decided only by observed traffic ($212 [−$93, $572]) or with 20% more availability in empty windows.
- Learning landing chances from real flights is worth **$3,414 per flight [$2,686, $4,156]**.
- With the original rules, a baseline that shares the agent's rule book comes within $1,145 [$724, $1,608] of it.
- Re-tuning the risk settings on training flights changed no decision; the defaults stay.

Re-run: `bash reports/world_eval/tune_all.sh`, `bash reports/world_eval/eval_all.sh`, then
`python -m flight_agent.evaluation.world_analysis` (about 3.5 h on a laptop).

## JEV second opinion

JEV (TypeSafe) is a decision model that returns probabilities for typed questions. The agent uses it as an
**independent second opinion** (Week 9 RAG). JEV receives only the retrieved evidence (METAR, TAF, PIREP and
runway records) and the flight's situation, not the agent's own computations. It is asked three questions:

| Question | Type | Answer |
|---|---|---|
| What should the flight do: PROCEED, WAIT or REROUTE? | choice | probability of each option |
| Will the ceiling and visibility meet landing minimums at any 15-minute checkpoint within the available hold? | noul | P(yes) |
| How risky is an approach right now (low .. very high)? | score | level + probabilities |

In the dashboard, click **Ask JEV** below **Analyze flight** in the sidebar to open a modal with JEV's opinion
and weather probability for the analyzed flight. The dashboard briefing is generated locally. The CLI's
`--brief` adds any JEV opinion as a cited
record. The rule book and expected-utility analysis make the flight agent's decision.

Only the key is needed, in `.env` (never committed):

```
JEV_API_KEY=...
```

`JEV_BASE_URL`, `JEV_MODEL` and `JEV_TIMEOUT` are optional overrides. Without a key, or if the API fails,
everything runs and the briefing is produced without the opinion. The training pilot is in `reports/jev_pilot/`.
The [held-out comparison](reports/jev_heldout/report.md) scores both forecasts on the same weather event
and reports decision agreement and replay cost separately. Run
`python -m flight_agent.evaluation.jev_heldout --n 24` to collect a fresh comparison using the configured JEV API.

## Configuration

| variable | default | effect |
|---|---|---|
| `FLIGHT_TRAIN_END` | `2026-02-01 00:00` | end of training data, start of the test period |
| `FLIGHT_TEST_END` | `2026-04-01 00:00` | end of the test period |
| `FLIGHT_TRAIN_START` | all data | drop older data (learning curves) |
| `FLIGHT_MODEL_DIR` | `dataset/data/processed` | where models and course artifacts are read and written |
| `FLIGHT_REPORTS_DIR` | `reports` | where reports are written |
| `FLIGHT_HOLD_CALIBRATION` | `0` | `1` applies the learned W12 hold calibration |
| `FLIGHT_COVARIATE_HAZARD` | `1` | `0` goes back to the age-only duration hazard for below-minimums weather (item 5) |
| `FLIGHT_POOLING` | `0` | `1` uses the per-airport weather models instead of one shared model (item 4; off because it did not pay) |
| `FLIGHT_ORDERED_LOGIT` | `0` | `1` tilts the transition rows by the current conditions (item 8; off because it did not pay) |
| `FLIGHT_WORLD` | `strict` | `realistic`: rules from the regulations, approach outcomes from real flights, landing chances learned from them |
| `FLIGHT_WORLD_FALLBACK_SCALE` | `1` | stress test: scales the realistic simulator's availability in windows with no traffic |
| `FLIGHT_WORLD_PERSISTENCE` | `1` | `0` lets the table decide every no-traffic window, instead of the nearest observed window of the same spell |
| `FLIGHT_POLICY_TUNING` | `1` | `0` ignores a tuned risk tolerance / hold penalty (item 6; only applied if the tuning adopted one) |
| `JEV_API_KEY` | none | enables the JEV second opinion |

## Running on a Slurm cluster

Training and evaluation were run on the ISU HPC Slurm cluster (CPU `compute` partition), not on a laptop. The
scripts in `hpc/` work on any Slurm cluster:

```bash
bash hpc/setup_env.sh                       # conda-forge environment pinned to the laptop's package versions
sbatch hpc/train_calibrate.slurm            # tests, train --rebuild-data, backtest, accuracy, evaluate

P=$(sbatch --parsable hpc/multi_winter_prep.slurm)                    # store, QC, tests, learning curve
F=$(sbatch --parsable --dependency=afterok:$P --array=0-5%2 hpc/rolling_origin.slurm)
sbatch --dependency=afterok:$F hpc/rolling_summary.slurm               # pooled rolling-origin harness
sbatch hpc/headline_eval.slurm              # re-evaluate the default models without retraining
```

The package versions match the laptop's, so the pickled models load on either machine. Copy the code, the raw
data and the tests to the cluster, never `.env`.

Measured run times:
- Each rolling-origin fold took about 50 min on 4 CPUs.
- The multi-winter preparation took 34 min.
- Re-scoring the default models without retraining (`hpc/headline_eval.slurm`) takes about 6 min, also on a laptop.

## Known limitations

- Holding and approach outcomes use 15-minute steps and five weather states. ATC, traffic and runway
  configuration are not modelled.
- The TAF sensor model ignores how long the current spell has lasted, so with semi-Markov durations it
  double-counts persistence for spells older than about 2 h. The fix would be an age-dependent TAF
  verification matrix.
- Condition-dependent transitions (item 8) hold the conditions at decision time fixed over the whole forecast
  horizon; that is why they help 15 minutes ahead but not 2 hours ahead. Forecasting the covariates too would be
  the next step.
- Gibbs sampling mixes poorly in the approach network, because P(BelowMins | Category) is near-deterministic.
  The agent uses exact inference.
- The oracle obeys the rule book. A baseline that ignores an approach ban and happens to land beats it, so its
  regret can be negative: four baselines approached KMHT on 2021-02-01 through a severe-icing PIREP ban and
  landed. The utility-based agent never does this.
- The network contains only the 12 airports with weather data, and costs are assumptions, not airline figures.
- The ML-ready tables cover 2025-26 only. The agent itself reads all eleven winters from the raw files.
- The realistic world is an estimate. BTS covers US domestic carriers only, and cancelled flights never try to land,
  so an empty window is weak evidence of a closure. 29% of test flights still pass a window that the simulator's
  table decides. The visibility floors assume authorized CAT II/III crews and ignore tower hours. Its two fixes were
  made after its first scoring, and no test winter remains unseen.
