"""Week 3 - Partial observability: belief states as sets of possible physical states.

predict: apply the action to every state in the belief (nondeterminism can WIDEN it);
observe: keep only states consistent with the percept (observation NARROWS it).
This is the logical (set-based) counterpart of the probabilistic filter of Week 11.
"""
from __future__ import annotations

from typing import Callable, FrozenSet, Hashable, Iterable

import numpy as np

Belief = FrozenSet[Hashable]


def predict(belief: Iterable[Hashable], results: Callable[[Hashable], Iterable[Hashable]]) -> Belief:
    return frozenset(s2 for s in belief for s2 in results(s))


def observe(belief: Iterable[Hashable], consistent: Callable[[Hashable], bool]) -> Belief:
    return frozenset(s for s in belief if consistent(s))


def category_belief_after_holding(start: Iterable[int], transition: np.ndarray, steps: int,
                                  eps: float = 0.02) -> list:
    """Possible categories after each hold epoch with NO new report (sensorless holding)."""
    b = frozenset(start)
    out = [b]
    for _ in range(steps):
        b = predict(b, lambda c: [j for j, p in enumerate(transition[c]) if p >= eps])
        out.append(b)
    return out
