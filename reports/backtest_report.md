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
| utility-based, Markov durations (ablation) | 11,539 | 0 | 70.8 | 29.2 | 0.0 | 0.0 | 0.0 | 5.2 |
| utility-based (full agent) | 11,895 | 0 | 70.8 | 29.2 | 0.8 | 0.0 | 0.0 | 4.4 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 18.3 | 15.8 | 885 |
| learning (tuned thresholds) | 4.2 | 3.3 | 90 |
| model-based reflex | 2.5 | 1.7 | 60 |
| simple reflex | 2.5 | 1.7 | 60 |
| utility-based (full agent) | 12.5 | 11.7 | 510 |
| utility-based, Markov durations (ablation) | 13.3 | 12.5 | 615 |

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
`reports/accuracy.json`.

| agent | accuracy % | mean regret $ | recall APPROACH / HOLD / DIVERT % |
|---|---|---|---|
| always the most common label (APPROACH) | 70.0 | - | - |
| simple reflex | 93.3 | 18,288 | 100 / 0 / 90.3 |
| learning (tuned thresholds) | 91.7 | 18,331 | 100 / 0 / 83.9 |
| goal-based (TAF) | 82.5 | 18,486 | 100 / 60 / 38.7 |
| utility-based, Markov durations (ablation) | 87.5 | 1,092 | 100 / 60 / 58.1 |
| utility-based (full agent) | 88.3 | 1,448 | 100 / 60 / 61.3 |

Labels on the 120 test flights: APPROACH 84, DIVERT 31, HOLD 5. The same measurement on 300 training-month flights
gives the full agent 94.7%.

## Reading the results (honest analysis)

* **Accuracy and cost disagree, and cost is the objective.** The reflex agents are "right" more often (93.3%) because
  holding is rarely best in hindsight (5 of 120 test flights). But one of their misses is the KORH fuel emergency, so their
  regret is 13x the full agent's. Of the full agent's 14 misses, 12 are holds below minimums that ended in a diversion
  anyway, costing $2.6k-13k each. In training months those same holds paid off about half the time (12 of 22), and one
  that pays off saves about $33k. Holding less would raise test accuracy but cannot be justified from the training data.
  The 95% CI on 120 flights is roughly +/-6 points.
* **Freezing precipitation fix (Week 11).** Diagnosis on training months only: the planner kept holding into freezing
  rain and drizzle, because the category HMM does not know that the freezing-precipitation approach ban persists. A
  learned survival model (`w11_temporal/freezing.py`) now gives P(still freezing) by spell age: a 2-4 h old spell is
  still going 1 h later with P=0.84. Training accuracy rose from 93.0% to 94.7%. Test: accuracy 87.5% -> 88.3%,
  regret $1,580 -> $1,448, mean cost $12,027 -> $11,895, wasted holding 600 -> 510 min. The Markov ablation agent's
  mean cost fell from $11,692 to $11,539.
* **Most of the cost gap to the baselines is one episode.** KORH, 2026-03-05 23:52, 20 min of holding fuel:
  every baseline flew two missed approaches and ended below final reserve (EMERGENCY, $2M safety placeholder). Both
  utility-based agents diverted at once. Excluding emergencies, mean costs are: Markov-durations agent $11,539,
  simple/model-based reflex $11,708, learning $11,751, semi-Markov agent $11,895, goal-based $11,906. On ordinary
  flights the agents are within about 3% of each other.
* **Semi-Markov vs Markov durations: no measurable difference.** They differ in 7 of 120 test flights. The semi-Markov
  agent diverts earlier in 4 (about $20k saved) and later in 3. One of the later ones is KJFK 2026-02-18: after 60 min
  of holding it diverted to KBDL, which then went below minimums (second diversion, +$57k), while the Markov agent
  diverted 15 min later to KORH, which stayed open. That single alternate outcome decides the comparison.
* **Why the duration effect is small: the TAF already carries most of the persistence.** The learned hazards are
  clearly age-dependent: a BLM spell ends in the next 15 min with probability 0.18 when it is under 1 h old and 0.06
  after 4 h. Once TAF evidence is added, the Markov forecast is already close to calibrated for old spells, and the
  semi-Markov chain counts persistence twice: on training BLM starts older than 2 h, P(at or above minimums 1 h later)
  was 0.19 (semi-Markov) vs 0.29 (Markov) vs 0.27 observed.
* **Holding then diverting is often rational, not a bug.** One 15-minute hold costs about $2.6k. Diverting costs at
  least $35k plus the flight time. So a 30-40% chance that the weather opens can justify a hold that usually ends in a
  diversion anyway.
* **Local search overfits.** Five algorithms reach the same training cost ($12,952) with different thresholds, which
  means the objective is flat on 80 training scenarios. The tuned policy does not carry over to the test months.
* Medians are $0 for every agent: most LIFR situations still allowed a landing at the first approach.
