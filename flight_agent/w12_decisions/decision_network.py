"""Week 12 - Decision networks (influence diagrams) and the value of information.

A decision network = a Bayesian network of chance nodes (ovals) + a decision node
(rectangle) + a utility node (diamond).  Evaluation: set the evidence, try each
decision value, compute the posterior of the utility node's parents, average the
utility, and pick the action with maximum expected utility.

Value of perfect information about a chance variable E:
    VPI(E) = sum_e P(e | ev) max_a EU(a | ev, e)  -  max_a EU(a | ev)
It is never negative, and is zero when no observation could change the decision.
Myopic information gathering requests the observation with the best value/cost ratio
only while its value exceeds its cost.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Callable, Dict, Hashable, List, Optional, Sequence, Tuple

from ..w10_bayes.bayesnet import BayesNet, BayesNode, enumeration_ask


@dataclass
class DecisionNetwork:
    chance: BayesNet                                  # contains the decision as a root node
    decision: str
    actions: Tuple[Hashable, ...]
    utility_parents: Tuple[str, ...]                  # may include the decision node
    utility: Callable[..., float]                     # utility(**{parent: value})

    def _joint_over(self, vars_: Sequence[str], evidence: Dict) -> Dict[Tuple, float]:
        """P(vars | evidence) by enumeration over the chance network."""
        bn = self.chance
        hidden = [v for v in bn.order if v not in evidence]
        table: Dict[Tuple, float] = {}
        total = 0.0
        for values in itertools.product(*(bn.domain(v) for v in hidden)):
            world = {**evidence, **dict(zip(hidden, values))}
            p = bn.joint_probability(world)
            key = tuple(world[v] for v in vars_)
            table[key] = table.get(key, 0.0) + p
            total += p
        return {k: v / total for k, v in table.items()}

    def expected_utility(self, action, evidence: Optional[Dict] = None) -> float:
        ev = {**(evidence or {}), self.decision: action}
        joint = self._joint_over(self.utility_parents, ev)
        return sum(p * self.utility(**dict(zip(self.utility_parents, k))) for k, p in joint.items())

    def best_action(self, evidence: Optional[Dict] = None) -> Tuple[Hashable, Dict[Hashable, float]]:
        eus = {a: self.expected_utility(a, evidence) for a in self.actions}
        return max(eus, key=eus.get), eus

    def vpi(self, variable: str, evidence: Optional[Dict] = None) -> float:
        base, with_info = self.eu_with_and_without(variable, evidence)
        return with_info - base

    def eu_with_and_without(self, variable: str, evidence: Optional[Dict] = None) -> Tuple[float, float]:
        """(max_a EU(a|e), sum_v P(v|e) max_a EU(a|e,v))."""
        evidence = evidence or {}
        _, eus = self.best_action(evidence)
        base = max(eus.values())
        # P(variable | evidence) does not depend on the decision (no arc from D into it)
        dist = enumeration_ask(variable, {**evidence, self.decision: self.actions[0]}, self.chance)
        with_info = 0.0
        for val, p in dist.items():
            if p <= 0:
                continue
            _, eus_v = self.best_action({**evidence, variable: val})
            with_info += p * max(eus_v.values())
        return base, with_info

    def policy_given(self, variable: str, evidence: Optional[Dict] = None) -> Dict[Hashable, Hashable]:
        """The conditional plan: best action for each possible observation of `variable`."""
        evidence = evidence or {}
        return {val: self.best_action({**evidence, variable: val})[0]
                for val in self.chance.domain(variable)}


def decision_root(name: str, actions: Sequence[Hashable]) -> BayesNode:
    """A decision node represented as a root whose value is always set as evidence."""
    p = 1.0 / len(actions)
    return BayesNode(name, (), tuple(actions), {(): {a: p for a in actions}})


def myopic_information_gathering(options: List[Tuple[str, float, float]]) -> Optional[Tuple[str, float, float]]:
    """options: (name, gross value of information, cost).  Return the observation to
    request (best value/cost ratio) if its value exceeds its cost, else None (stop asking)."""
    worth = [o for o in options if o[1] > o[2]]
    if not worth:
        return None
    return max(worth, key=lambda o: o[1] / o[2] if o[2] > 0 else float("inf"))


def sensitivity_threshold(f_a: Callable[[float], float], f_b: Callable[[float], float],
                          lo: float, hi: float, tol: float = 1e-6) -> Optional[float]:
    """Find x in [lo, hi] where EU_a(x) = EU_b(x) (bisection); None if no sign change."""
    g = lambda x: f_a(x) - f_b(x)
    ga, gb = g(lo), g(hi)
    if ga == 0:
        return lo
    if ga * gb > 0:
        return None
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if g(lo) * g(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2
