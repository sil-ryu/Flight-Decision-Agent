# Pilot: can JEV make the agent decide better?

**Setup.** 100 hard decisions from the training months (Nov 2025 – Jan 2026). In each one, the approach was banned at
decision time and the flight could still hold, so the only choice was **WAIT or REROUTE**. At each decision JEV
(`jev-1.14.0`) received the same evidence the briefing uses and the same three questions. The answers are cached in
`jev_answers.jsonl` (100 calls, about 240k tokens in total). The correct answers come from the weather that actually
happened afterwards:

- whether the destination became landable before the holding fuel ran out;
- the first move of the best plan in hindsight (`evaluation/accuracy.py`).

No test-month data was used. Code: `flight_agent/evaluation/jev_pilot.py`. Raw rows: `pilot_rows.csv`.

## Results

**1. JEV almost always says REROUTE.** It recommended REROUTE in 99 of 100 hard cases. Its 62% accuracy is the
same as always guessing the most common answer (DIVERT 63%). It agreed with the agent in 46% of cases. When they
disagreed, JEV was right 28 times and the agent 26 times.

**2. Following JEV costs money.** The table below forces JEV's first move, then lets the agent decide the rest of the
flight:

| policy (100 hard training decisions) | accuracy | mean cost | mean regret |
|---|---|---|---|
| agent | 60% | $38,945 | $8,044 |
| JEV's first move, then the agent | 62% | $43,003 | $12,101 |
| blend learned leave-one-out, then the agent | 62% | $42,508 | $11,606 |

Following JEV costs **+$4,058 per hard flight** (bootstrap 95% CI +$679 to +$7,543).

The cost comes from the 25 cases where the agent held and holding was right. JEV diverted instead and paid about
$35k for each diversion. In three of those the alternate also closed (second diversion, about +$55k each). One
successful hold saves more than many unsuccessful holds cost ($2.6k per 15 min), and JEV does not weigh that
asymmetry.

**3. JEV's weather probability carries a little information.** The question was: is the destination landable
before the fuel runs out? This was true in 35% of the cases.

| estimate | AUC | Brier | log-loss |
|---|---|---|---|
| constant 35% (no information) | 0.50 | 0.228 | 0.647 |
| agent P(land at destination if it holds now) | 0.662 | 0.254 | 1.019 |
| JEV P(weather improves in time) | 0.696 | 0.243 | 0.706 |
| leave-one-out logistic blend, agent only | 0.589 | 0.222 | 0.638 |
| leave-one-out logistic blend, agent + JEV | 0.662 | 0.213 | 0.614 |

JEV ranks the cases slightly better than the agent's own number. Adding it to a calibrated blend lowers the
log-loss by 0.024. That gain is small, and it did not turn into better decisions (row 3 of the cost table).

**Side finding: the agent's own estimate is overconfident in these hard cases.** Its log-loss (1.019) is worse than
the constant 35% guess. Recalibrating it on the training months, with no JEV involved, is a cheaper improvement to try.

## Conclusion

JEV is **not** made part of the decision or the training. As a decision-maker it is close to the rule "always divert
when the approach is banned". That rule is 62% "accurate", but on the training months it is significantly more
expensive than the agent. JEV's weather probability adds a little information, but not enough to pay for:

- an API call at every decision;
- a model that can change under `jev-latest`;
- no measurable gain in cost.

JEV stays an independent second opinion in the briefing. A dispatcher should know that, in practice, a JEV
"disagreement" on a banned approach usually just means "divert".

**Note (2026-12-10).** This pilot ran on 2026-12-09 with the single-winter models and the hindsight oracle of
that time, which diverted only to the nearest usable airport. The oracle now also tries every other alternate in
range (`flight_agent/evaluation/accuracy.py`). The pilot was not re-run, because a new run would draw from ten
winters of training data and spend JEV calls on decisions that are not cached. The cost comparison (+$4,058 per
hard flight for following JEV) does not use the oracle and is unaffected. The mean-regret column would shift by
the same amount for all three policies, and a few accuracy labels could change.
