# Backtest: wait-or-reroute agents on the real winter 2025-26

Train (models + tuning): 2025-11-01 00:51:00 to 2026-02-01 00:00  
Test (all numbers below): 2026-02-01 00:00 to 2026-03-31 23:58:00

Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are decided by the weather that was actually observed afterwards.

| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | emergency % | missed/flight | mean hold min |
|---|---|---|---|---|---|---|---|---|
| simple reflex | 28,735 | 0 | 70.0 | 29.2 | 1.7 | 0.83 | 0.05 | 0.8 |
| model-based reflex | 28,735 | 0 | 70.0 | 29.2 | 1.7 | 0.83 | 0.05 | 0.8 |
| goal-based (TAF) | 28,933 | 0 | 71.7 | 27.5 | 0.8 | 0.83 | 0.05 | 8.2 |
| learning (tuned thresholds) | 28,778 | 0 | 70.0 | 29.2 | 1.7 | 0.83 | 0.05 | 1.0 |
| utility-based, Markov durations (ablation) | 11,438 | 0 | 72.5 | 27.5 | 0.0 | 0.0 | 0.0 | 8.0 |
| utility-based, uncalibrated (ablation) | 11,895 | 0 | 70.8 | 29.2 | 0.8 | 0.0 | 0.0 | 4.4 |
| utility-based (full agent) | 11,547 | 0 | 72.5 | 27.5 | 0.0 | 0.0 | 0.0 | 8.6 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 18.3 | 15.8 | 885 |
| learning (tuned thresholds) | 4.2 | 3.3 | 90 |
| model-based reflex | 2.5 | 1.7 | 60 |
| simple reflex | 2.5 | 1.7 | 60 |
| utility-based (full agent) | 22.5 | 20.0 | 945 |
| utility-based, Markov durations (ablation) | 21.7 | 19.2 | 870 |
| utility-based, uncalibrated (ablation) | 12.5 | 11.7 | 510 |

## Weather durations: semi-Markov vs first-order Markov

Learned P(category changes in the next 15 min | how long it has lasted), training months:

| category | Markov (any age) | semi, <60 min | semi, 60-120 min | semi, 120-240 min | semi, >=240 min |
|---|---|---|---|---|---|
| VFR | 0.011 | 0.076 | 0.038 | 0.023 | 0.007 |
| MVFR | 0.144 | 0.175 | 0.137 | 0.118 | 0.086 |
| IFR | 0.152 | 0.188 | 0.132 | 0.110 | 0.120 |
| LIFR | 0.131 | 0.167 | 0.122 | 0.096 | 0.094 |
| BLM | 0.111 | 0.179 | 0.083 | 0.076 | 0.065 |

Forecast check on 600 LIFR/BLM situations in the test months (target: at or above landing minimums 1 h / 2 h later):

| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | Markov log-loss | semi-Markov log-loss |
|---|---|---|---|---|---|---|---|
| 1 h | < 1 h | 258 | 0.806 | 0.784 | 0.792 | 1.103 | 1.094 |
| 1 h | 1-2 h | 108 | 0.778 | 0.741 | 0.743 | 1.05 | 1.054 |
| 1 h | >= 2 h | 234 | 0.671 | 0.668 | 0.661 | 1.033 | 1.055 |
| 2 h | < 1 h | 257 | 0.817 | 0.796 | 0.806 | 1.277 | 1.261 |
| 2 h | 1-2 h | 107 | 0.785 | 0.766 | 0.766 | 1.28 | 1.299 |
| 2 h | >= 2 h | 232 | 0.707 | 0.709 | 0.689 | 1.249 | 1.282 |

Overall: semi-markov: log-loss 1.1732, Brier 0.13; markov: log-loss 1.1659, Brier 0.1269

## Learning agent: local search over threshold policies (training scenarios)

| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |
|---|---|---|---|
| hill_climbing | (0.5, 0.35, 30) | 12,952 | 19 |
| random_restart_hc | (0.8, 0.25, 15) | 12,952 | 48 |
| simulated_annealing | (0.45, 0.35, 30) | 12,952 | 121 |
| local_beam | (0.8, 0.25, 15) | 12,952 | 48 |
| genetic_algorithm | (0.7, 0.35, 15) | 12,952 | 43 |

Selected: **hill_climbing** -> {'approach_min_p': 0.5, 'hold_min_p_improve': 0.35, 'max_hold_min': 30}

Cost model (assumptions, USD): airborne_per_min=100, delay_per_min=75, diversion_fixed=35,000, missed_approach=1,500, second_diversion=60,000, emergency=2,000,000, risk_tolerance=150,000

## Decision accuracy (first action vs a hindsight oracle)

The oracle knows the weather that actually happened. It tries every legal plan (hold k x 15 min then approach,
diverting if the approach is missed; or hold k x 15 min then divert) and keeps the cheapest; it may not start an
approach the rule book bans. Its first action is the label. Details: `flight_agent/evaluation/accuracy.py`,
`reports/accuracy.json`. Paired statistics (block bootstrap over storm days, McNemar): `reports/evaluation_harness.md`.

| agent | accuracy % | mean regret $ | CVaR95 regret $ | recall APPROACH / HOLD / DIVERT % |
|---|---|---|---|---|
| always the most common label (APPROACH) | 70.0 | - | - | - |
| simple reflex | 93.3 | 18,288 | 312,324 | 100 / 0 / 90.3 |
| learning (tuned thresholds) | 91.7 | 18,331 | 312,324 | 100 / 0 / 83.9 |
| goal-based (TAF) | 82.5 | 18,486 | 304,254 | 100 / 60 / 38.7 |
| utility-based, Markov durations (ablation) | 80.8 | 991 | 14,157 | 100 / 80 / 29.0 |
| utility-based, uncalibrated (ablation) | 88.3 | 1,448 | 27,997 | 100 / 60 / 61.3 |
| utility-based (full agent) | 81.7 | 1,100 | 14,157 | 100 / 100 / 29.0 |

Labels on the 120 test flights (23 storm days): APPROACH 84, DIVERT 31, HOLD 5.

## Reading the results (honest analysis)

* **Week 12 calibration of P(land | hold) (new).** The planner's own probability that holding ends in a landing was
  overconfident on the decisions that matter: approach-banned situations (below minimums, freezing precipitation or
  severe icing). Replaying 1,081 training-month scenarios on the ISU HPC gave 242 such decisions (base rate 0.18);
  raw log-loss 0.477 was worse than a constant base-rate forecast (0.468). Platt scaling, selected by storm-day
  grouped 5-fold CV among none / Platt / beta, cut it to 0.418 and was adopted. Before calibration the agent said 0-2%
  where 4-6% actually landed and 55% where 38% landed; afterwards the bins match within about 3-4 points. Calibration
  is applied only to approach-banned decisions (`w12_decisions/calibration.py`). Test months: mean cost $11,895 ->
  $11,547, regret $1,448 -> $1,100, CVaR95 regret $27,997 -> $14,157. Agreement with the oracle fell 88.3% -> 81.7%.
* **The cost gain is not statistically significant; the accuracy loss is.** Paired over storm days, the uncalibrated
  agent costs +$348 per flight more, 95% CI [-$568, +$1,459]. Its agreement is 6.7 points higher, CI [3.1, 11.1],
  McNemar p = 0.039. Of the 17 flights where the two differ, 14 are extra 15-45 min holds that ended in a diversion
  anyway (+$2.6k-7.9k each, +$77k in total). Three paid off: KISP 2026-03-16 and KPVD 2026-02-23 held and then landed
  (-$35k, -$27k), and KJFK 2026-02-18 13:01 diverted to KORH instead of KBDL, avoiding a second diversion (-$57k; the
  last is partly luck in which alternate stayed open). Net -$41.8k over 120 flights. One winter cannot settle it.
* **Accuracy and cost disagree, and cost is the objective.** Calibration raised small probabilities of landing (it
  turns 0.1% into 4% and 1% into 9%, and pulls 50% down to 34%), so the agent now holds once or twice more often before diverting. Hold pays off when
  P(clear) is above about 7.5% (one 15-min hold is about $2.6k, a diversion at least $35k), so these holds are
  rational bets even though most lose. All 22 of the full agent's misses are now "held, should have diverted at
  once" ($93k regret in total); the expensive "diverted, holding would have landed" misses are gone. The reflex agents
  are "right" more often (93.3%) because holding is rarely best in hindsight (5 of 120), but one of their misses is
  the KORH fuel emergency, so their regret is about 17x the full agent's.
* **Freezing precipitation fix (Week 11).** Diagnosis on training months only: the planner kept holding into freezing
  rain and drizzle, because the category HMM does not know that the freezing-precipitation approach ban persists. A
  learned survival model (`w11_temporal/freezing.py`) now gives P(still freezing) by spell age: a 2-4 h old spell is
  still going 1 h later with P=0.84. Test (before calibration): accuracy 87.5% -> 88.3%, regret $1,580 -> $1,448,
  mean cost $12,027 -> $11,895.
* **Most of the cost gap to the baselines is one episode.** KORH, 2026-03-05 23:52, 20 min of holding fuel:
  every baseline flew two missed approaches and ended below final reserve (EMERGENCY, $2M safety placeholder). All
  utility-based agents diverted at once. Excluding emergencies, baseline regret is $1,559-1,757 per flight vs $1,100
  for the full agent.
* **Semi-Markov vs Markov durations: still no measurable difference.** With calibration both agents make the same first
  decision on 119 of 120 flights (cost difference -$109, CI [-$375, $0]).
* **Why the duration effect is small: the TAF already carries most of the persistence.** The learned hazards are
  clearly age-dependent: a BLM spell ends in the next 15 min with probability 0.18 when it is under 1 h old and 0.06
  after 4 h. Once TAF evidence is added, the Markov forecast is already close to calibrated for old spells, and the
  semi-Markov chain counts persistence twice.
* **Local search overfits.** Five algorithms reach the same training cost ($12,952) with different thresholds, which
  means the objective is flat on 80 training scenarios. The tuned policy does not carry over to the test months.
* Medians are $0 for every agent: most LIFR situations still allowed a landing at the first approach.
* Training and evaluation ran on the ISU HPC (Slurm job 65898, `hpc/train_calibrate.slurm`, 12 CPUs, 19 min).
  Every look at the test months is logged in `reports/test_set_looks.jsonl`.
