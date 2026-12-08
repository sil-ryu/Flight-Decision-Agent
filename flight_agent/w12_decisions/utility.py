"""Week 12 - Making simple decisions: utility theory.

* Expected utility  EU(a|e) = sum_s P(s|a,e) U(s);  MEU picks argmax_a EU(a|e).
* Utility is defined up to positive affine transformation U' = aU + b (a > 0).
* Risk attitude: a concave utility of money is risk-averse; the certainty equivalent
  CE satisfies U(CE) = EU(lottery) and the risk premium is EMV - CE.
* Multi-attribute utility: additive value V = sum_i w_i v_i (needs preferential
  independence) or a multiplicative form with interaction term when attributes
  interact; strict and first-order stochastic dominance prune options before any
  weights are agreed.
* Optimizer's curse: the maximum of noisy estimates is biased upward; correct by
  Bayesian shrinkage toward the prior mean.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Dict, Hashable, Iterable, List, Sequence, Tuple

import numpy as np

Lottery = Sequence[Tuple[float, float]]           # [(probability, outcome)]


# --------------------------------------------------------------------------- utility functions
@dataclass
class UtilityFunction:
    name: str
    u: Callable[[float], float]
    inverse: Callable[[float], float]

    def __call__(self, x: float) -> float:
        return self.u(x)


def risk_neutral() -> UtilityFunction:
    return UtilityFunction("risk-neutral", lambda x: x, lambda u: u)


def exponential(R: float) -> UtilityFunction:
    """U(x) = R (1 - exp(-x / R)): risk-averse, constant absolute risk aversion 1/R.
    Scaled by R so that utilities stay in dollar-like units near 0 (U'(0) = 1)."""
    if math.isinf(R):
        return risk_neutral()

    def u(x):
        return R * (1.0 - math.exp(min(-x / R, 700)))

    def inv(v):
        return -R * math.log(max(1.0 - v / R, 1e-300))
    return UtilityFunction(f"exponential(R={R:,.0f})", u, inv)


def sqrt_wealth() -> UtilityFunction:
    return UtilityFunction("sqrt", lambda w: math.sqrt(w), lambda v: v * v)


def expected_value(lottery: Lottery) -> float:
    return sum(p * x for p, x in lottery)


def expected_utility(lottery: Lottery, U: UtilityFunction) -> float:
    return sum(p * U(x) for p, x in lottery)


def certainty_equivalent(lottery: Lottery, U: UtilityFunction) -> float:
    return U.inverse(expected_utility(lottery, U))


def risk_premium(lottery: Lottery, U: UtilityFunction) -> float:
    return expected_value(lottery) - certainty_equivalent(lottery, U)


def meu(actions: Dict[Hashable, Lottery], U: UtilityFunction) -> Tuple[Hashable, Dict[Hashable, float]]:
    eus = {a: expected_utility(l, U) for a, l in actions.items()}
    return max(eus, key=eus.get), eus


# --------------------------------------------------------------------------- multi-attribute
def additive_value(scores: Dict[str, float], weights: Dict[str, float]) -> float:
    return sum(weights[k] * scores[k] for k in weights)


def multiplicative_utility(u1: float, u2: float, k1: float, k2: float) -> float:
    """Two-attribute multiplicative form with interaction: U = k1 u1 + k2 u2 + k1 k2 u1 u2."""
    return k1 * u1 + k2 * u2 + k1 * k2 * u1 * u2


def strictly_dominates(a: Dict[str, float], b: Dict[str, float], lower_is_better: Iterable[str] = ()) -> bool:
    """a dominates b if it is at least as good on every attribute and better on one."""
    lower = set(lower_is_better)
    better_somewhere = False
    for k in a:
        x, y = (-a[k], -b[k]) if k in lower else (a[k], b[k])
        if x < y:
            return False
        if x > y:
            better_somewhere = True
    return better_somewhere


def cdf(dist: Sequence[Tuple[float, float]], x: float) -> float:
    return sum(p for p, v in dist if v <= x)


def stochastically_dominates_cost(a: Lottery, b: Lottery) -> bool:
    """First-order stochastic dominance for COSTS: F_a(c) >= F_b(c) at every threshold c
    (a meets every budget at least as often) and strictly at some c."""
    points = sorted({v for _, v in a} | {v for _, v in b})
    ge = all(cdf(a, c) >= cdf(b, c) - 1e-12 for c in points)
    gt = any(cdf(a, c) > cdf(b, c) + 1e-12 for c in points)
    return ge and gt


def prune_dominated(options: Dict[str, Dict[str, float]], lower_is_better=()) -> Tuple[List[str], Dict[str, str]]:
    """Return non-dominated options and, for each removed option, who dominated it."""
    removed = {}
    for b in options:
        for a in options:
            if a != b and strictly_dominates(options[a], options[b], lower_is_better):
                removed[b] = a
                break
    return [o for o in options if o not in removed], removed


# --------------------------------------------------------------------------- preferences
def find_preference_cycle(prefers: Dict[Hashable, List[Hashable]]) -> List[Hashable]:
    """Detect intransitive (money-pump) preferences: a cycle in the 'strictly prefers' graph."""
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {k: WHITE for k in prefers}
    stack: List[Hashable] = []

    def dfs(u):
        colour[u] = GREY
        stack.append(u)
        for v in prefers.get(u, []):
            if colour.get(v, WHITE) == GREY:
                return stack[stack.index(v):] + [v]
            if colour.get(v, WHITE) == WHITE:
                cyc = dfs(v)
                if cyc:
                    return cyc
        stack.pop()
        colour[u] = BLACK
        return []

    for k in list(prefers):
        if colour[k] == WHITE:
            cyc = dfs(k)
            if cyc:
                return cyc
    return []


# --------------------------------------------------------------------------- optimizer's curse
def optimizers_curse_demo(true_value: float = 70, error: float = 10, k: int = 2,
                          n: int = 200_000, seed: int = 0) -> Dict[str, float]:
    """k equally good options, each estimate = true +/- error with equal probability."""
    rng = np.random.default_rng(seed)
    est = true_value + error * rng.choice([-1, 1], size=(n, k))
    return {"mean_estimate": float(est.mean()), "mean_selected_estimate": float(est.max(axis=1).mean()),
            "true_value_of_selected": float(true_value)}


def shrink_estimate(estimate: float, estimate_var: float, prior_mean: float, prior_var: float) -> float:
    """Posterior mean of a value under a normal prior and normal estimation noise:
    the Bayesian correction that removes the optimizer's-curse bias."""
    w = prior_var / (prior_var + estimate_var)
    return prior_mean + w * (estimate - prior_mean)
