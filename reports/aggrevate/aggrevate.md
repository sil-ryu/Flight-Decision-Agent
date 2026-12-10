# AggreVaTe-style evaluation function for depth-limited game search (Week 4, item 9)

218 training situations; 82 held-out situations on 62 whole storm days (training months before 2026-02-01 00:00:00). Expert: the exact expectimax solution. Roll-in depth 2, 3 roll-ins per root state, 4 iterations, cost-sensitive weights = the action gap.

## Data aggregation

| iteration | new states | total states |
|---|---|---|
| 0 | 60680 | 60680 |
| 1 | 25828 | 86508 |
| 2 | 23153 | 109661 |
| 3 | 22986 | 132647 |
| 4 | 22955 | 155602 |

## Held-out decisions

| evaluation | depth | root states | agrees with exact % | mean regret $ (CE) |
|---|---|---|---|---|
| hand-written (divert now) | 2 | 217 | 96.3 | 190.0 |
| hand-written (divert now) | 4 | 217 | 99.5 | 4.0 |
| hand-written (divert now) | 6 | 217 | 100.0 | 0.0 |
| learned, W4 fit (all solved states) | 2 | 217 | 71.9 | 786.0 |
| learned, W4 fit (all solved states) | 4 | 217 | 92.2 | 83.0 |
| learned, W4 fit (all solved states) | 6 | 217 | 93.5 | 57.0 |
| AggreVaTe, iteration 1 | 2 | 217 | 73.7 | 840.0 |
| AggreVaTe, iteration 1 | 4 | 217 | 93.5 | 57.0 |
| AggreVaTe, iteration 1 | 6 | 217 | 95.4 | 45.0 |
| AggreVaTe, iteration 2 | 2 | 217 | 73.7 | 840.0 |
| AggreVaTe, iteration 2 | 4 | 217 | 92.6 | 81.0 |
| AggreVaTe, iteration 2 | 6 | 217 | 95.4 | 45.0 |
| AggreVaTe, iteration 3 | 2 | 217 | 73.7 | 840.0 |
| AggreVaTe, iteration 3 | 4 | 217 | 92.6 | 81.0 |
| AggreVaTe, iteration 3 | 6 | 217 | 95.4 | 45.0 |
| AggreVaTe, iteration 4 | 2 | 217 | 73.7 | 840.0 |
| AggreVaTe, iteration 4 | 4 | 217 | 92.6 | 81.0 |
| AggreVaTe, iteration 4 | 6 | 217 | 95.4 | 45.0 |

AggreVaTe (final iteration) **does not beat** the hand-written evaluation on both agreement and regret at every depth. The agent plans exactly either way; this is the Week-4 course comparison.

## Item 9 analysis

- **AggreVaTe improves the learned evaluation where it was trained to.** Rolling in with the learned search and
  weighting states by what the decision there is worth lowers the depth-6 regret from $57 (the W4 fit on all
  solved states) to $45 and raises agreement from 93.5% to 95.4%. The gain arrives in iteration 1 and stays flat:
  later iterations add data from the same states.
- **It does not beat the hand-written evaluation.** "Value of diverting now" agrees with the exact action in
  96.3%, 99.5% and 100% of held-out states at depths 2, 4 and 6 (regret $190, $4, $0); AggreVaTe reaches 73.7%,
  92.6% and 95.4%. At depth 2 every learned version is worse ($786-840 regret).
- **Why:** at a cutoff the true value is almost always "divert now" or "land soon", and the hand-written
  evaluation computes the first exactly from the model. A linear function of nine summary features cannot match
  that exactness; the cost-sensitive weights help it spend its accuracy where decisions flip, but not enough.
- **Decision.** The hand-written evaluation stays. The agent itself plans exactly, so this changes no decision;
  it is the Week-4 course comparison, now with an imitation-learning (DAgger/AggreVaTe) answer to "why did the
  learned evaluation lose?".
