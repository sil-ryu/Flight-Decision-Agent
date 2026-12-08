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
| utility-based, Markov durations (ablation) | 11,692 | 0 | 70.8 | 29.2 | 0.0 | 0.0 | 0.0 | 6.1 |
| utility-based (full agent) | 12,027 | 0 | 70.8 | 29.2 | 0.8 | 0.0 | 0.0 | 5.1 |

## Hold-then-divert (holding that did not pay off)

| agent | held % | held then diverted % | minutes held before diverting (all flights) |
|---|---|---|---|
| goal-based (TAF) | 18.3 | 15.8 | 885 |
| learning (tuned thresholds) | 4.2 | 3.3 | 90 |
| model-based reflex | 2.5 | 1.7 | 60 |
| simple reflex | 2.5 | 1.7 | 60 |
| utility-based (full agent) | 13.3 | 12.5 | 600 |
| utility-based, Markov durations (ablation) | 15.0 | 14.2 | 720 |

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

## Reading the results (honest analysis)

* **Most of the gap to the baselines is one episode.** KORH, 2026-03-05 23:52, 20 min of holding fuel:
  every baseline flew two missed approaches and ended below final reserve (EMERGENCY, $2M safety
  placeholder). Both utility-based agents diverted at once. Excluding emergencies, mean costs are:
  Markov-durations agent $11,692, simple/model-based reflex $11,806, learning $11,850, goal-based $12,006,
  semi-Markov agent $12,027. On ordinary flights the agents are within about 3% of each other.
* **The semi-Markov fix does what it was meant to, but does not lower the test cost.** It changes the
  decision in 6 of 120 test scenarios. In 4 it diverts earlier instead of holding and then diverting anyway
  (about $21k saved in total). Wasted holding falls from 720 to 600 minutes, and hold-then-divert from 14.2% to
  12.5% of flights. One of the other two is KJFK 2026-02-18: after 60 min of holding it diverted to KBDL,
  which then went below minimums (second diversion, +$57k). The Markov agent diverted 15 min later to KORH,
  which stayed open. That single alternate outcome outweighs the four gains: $12,027 vs $11,692 per flight.
  With six differing scenarios, neither direction is statistically meaningful.
* **Why the effect is small: the TAF already carries most of the persistence.** On their own, the learned
  hazards are clearly age-dependent: a BLM spell ends in the next 15 min with probability 0.18 when it is
  under 1 h old and 0.06 after 4 h. The Markov chain's constant 0.11 is too optimistic about old fog. Once TAF
  evidence is added, though, the Markov forecast is already close to calibrated for old spells. The
  semi-Markov chain then counts persistence twice and becomes slightly pessimistic for old BLM spells: on
  training BLM starts older than 2 h, P(at or above minimums 1 h later) was 0.19 (semi-Markov) vs 0.29
  (Markov) vs 0.27 observed. Overall forecast log-loss is a near tie (table above). A proper fix would make
  the TAF sensor model depend on the spell's age, or learn the TAF weight on decision points only.
* **Holding then diverting is often rational, not a bug.** One 15-minute hold costs about $2.6k. Diverting
  costs at least $35k plus the flight time. So a 30-40% chance that the weather opens can justify a hold that
  usually ends in a diversion anyway.
* **Local search overfits.** Five algorithms reach the same training cost ($12,952) with different
  thresholds, which means the objective is flat on 80 training scenarios. The tuned policy does not carry
  over to the test months.
* Medians are $0 for every agent: most LIFR situations still allowed a landing at the first approach.
