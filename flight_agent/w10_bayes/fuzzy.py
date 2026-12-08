"""Week 10 (other approaches to uncertainty) - fuzzy sets and Dempster-Shafer.

"Visibility is low to degree 0.6" is a statement about *vagueness*, not a 60 % chance.
Fuzzy membership is used only for the human-readable briefing ("marginal conditions"),
never as a probability inside the decision model.

Dempster-Shafer keeps belief that the evidence does not assign to a single hypothesis
on the set of hypotheses ("unsupported belief stays uncommitted").  We use it to
combine two independent hazard sources (PIREPs and the TAF) when reporting how much
the evidence actually *supports* "icing hazard", separating that from ignorance.
"""
from __future__ import annotations

from itertools import product
from typing import Dict, FrozenSet


def trapezoid(x: float, a: float, b: float, c: float, d: float) -> float:
    """Membership rising a->b, flat b->c, falling c->d."""
    if b <= x <= c:
        return 1.0
    if x <= a or x >= d:
        return 0.0
    if x < b:
        return (x - a) / (b - a)
    return (d - x) / (d - c)


def low_visibility(vis_sm: float) -> float:
    return trapezoid(vis_sm, -1, 0, 1.0, 5.0)


def low_ceiling(ceiling_ft: float) -> float:
    return trapezoid(ceiling_ft, -1, 0, 500, 3000)


def gusty(gust_kt: float) -> float:
    return trapezoid(gust_kt, 15, 35, 200, 201)


def f_and(*xs: float) -> float:          # Zadeh t-norm
    return min(xs)


def f_or(*xs: float) -> float:
    return max(xs)


def f_not(x: float) -> float:
    return 1.0 - x


def marginal_conditions(vis_sm: float, ceiling_ft: float, gust_kt: float) -> Dict[str, float]:
    lv, lc, g = low_visibility(vis_sm), low_ceiling(ceiling_ft), gusty(gust_kt)
    return {"low_visibility": round(lv, 2), "low_ceiling": round(lc, 2), "gusty": round(g, 2),
            "marginal": round(f_or(f_and(lv, lc), g), 2)}


# --------------------------------------------------------------------------- Dempster-Shafer
Mass = Dict[FrozenSet[str], float]


def dempster_combine(m1: Mass, m2: Mass) -> Mass:
    combined: Dict[FrozenSet[str], float] = {}
    conflict = 0.0
    for (a, pa), (b, pb) in product(m1.items(), m2.items()):
        inter = a & b
        if inter:
            combined[inter] = combined.get(inter, 0.0) + pa * pb
        else:
            conflict += pa * pb
    if conflict >= 1.0:
        raise ValueError("total conflict")
    return {k: v / (1 - conflict) for k, v in combined.items()}


def belief(m: Mass, hypothesis: FrozenSet[str]) -> float:
    return sum(v for k, v in m.items() if k <= hypothesis)


def plausibility(m: Mass, hypothesis: FrozenSet[str]) -> float:
    return sum(v for k, v in m.items() if k & hypothesis)
