"""Week 10 - Probabilistic reasoning with Bayesian networks.

* Each node stores P(X | Parents(X)); the full joint is the product of the CPT entries
  (chain rule over a topological order), so a sparse graph needs far fewer numbers.
* Exact inference: enumeration (sum the joint over hidden variables) and variable
  elimination (factor products + summing out, avoids recomputing shared products).
* Approximate inference: prior (direct) sampling, rejection sampling, likelihood
  weighting (fix evidence, weight the sample) and Gibbs sampling (MCMC: re-draw one
  non-evidence variable from its Markov blanket).
* Canonical CPTs: noisy-OR (one inhibition probability per cause + leak) so the
  2^k table rows need not be filled by hand.
* Learning: CPTs estimated from data counts with Laplace (add-alpha) smoothing.
"""
from __future__ import annotations

import itertools
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Dict, Hashable, Iterable, List, Optional, Sequence, Tuple

BOOL = (True, False)


@dataclass
class BayesNode:
    name: str
    parents: Tuple[str, ...]
    domain: Tuple[Hashable, ...]
    cpt: Dict[Tuple, Dict[Hashable, float]]    # parent-value tuple -> distribution over domain

    def p(self, value, event: Dict[str, Any]) -> float:
        key = tuple(event[p] for p in self.parents)
        return self.cpt[key][value]

    def distribution(self, event) -> Dict[Hashable, float]:
        return self.cpt[tuple(event[p] for p in self.parents)]

    def sample(self, event, rng: random.Random):
        dist = self.distribution(event)
        r, acc = rng.random(), 0.0
        for v in self.domain:
            acc += dist[v]
            if r <= acc:
                return v
        return self.domain[-1]


class BayesNet:
    def __init__(self, nodes: Iterable[BayesNode] = ()):
        self.nodes: Dict[str, BayesNode] = {}
        self.order: List[str] = []
        for n in nodes:
            self.add(n)

    def add(self, node: BayesNode) -> None:
        for p in node.parents:
            assert p in self.nodes, f"parent {p} must be added before {node.name}"
        for key, dist in node.cpt.items():
            s = sum(dist.values())
            assert abs(s - 1) < 1e-6, f"CPT row {node.name}{key} sums to {s}"
        self.nodes[node.name] = node
        self.order.append(node.name)

    def domain(self, var):
        return self.nodes[var].domain

    def children(self, var):
        return [n for n in self.order if var in self.nodes[n].parents]

    def n_parameters(self) -> int:
        """Independent numbers needed to specify the network (vs 2^n - 1 for the joint)."""
        return sum(len(n.cpt) * (len(n.domain) - 1) for n in self.nodes.values())

    def joint_probability(self, world: Dict[str, Any]) -> float:
        prob = 1.0
        for name in self.order:
            prob *= self.nodes[name].p(world[name], world)
        return prob

    def replace_prior(self, var: str, dist: Dict[Hashable, float]) -> "BayesNet":
        """Return a copy where a root node's prior is replaced (soft evidence from a filter)."""
        node = self.nodes[var]
        assert not node.parents, "only root priors can be replaced"
        new = BayesNet()
        for name in self.order:
            n = self.nodes[name]
            if name == var:
                total = sum(dist.values())
                n = BayesNode(name, (), n.domain, {(): {v: dist.get(v, 0.0) / total for v in n.domain}})
            new.add(n)
        return new


def normalize(dist: Dict[Hashable, float]) -> Dict[Hashable, float]:
    s = sum(dist.values())
    if s <= 0:
        raise ZeroDivisionError("evidence has zero probability")
    return {k: v / s for k, v in dist.items()}


# --------------------------------------------------------------------------- exact
def enumeration_ask(X: str, e: Dict[str, Any], bn: BayesNet) -> Dict[Hashable, float]:
    def enumerate_all(vars_: List[str], ev: Dict[str, Any]) -> float:
        if not vars_:
            return 1.0
        Y, rest = vars_[0], vars_[1:]
        node = bn.nodes[Y]
        if Y in ev:
            return node.p(ev[Y], ev) * enumerate_all(rest, ev)
        return sum(node.p(y, ev) * enumerate_all(rest, {**ev, Y: y}) for y in node.domain)

    return normalize({x: enumerate_all(bn.order, {**e, X: x}) for x in bn.domain(X)})


class Factor:
    def __init__(self, variables: Sequence[str], table: Dict[Tuple, float], domains: Dict[str, tuple]):
        self.variables = list(variables)
        self.table = table
        self.domains = domains

    def p(self, event) -> float:
        return self.table[tuple(event[v] for v in self.variables)]

    def pointwise_product(self, other: "Factor") -> "Factor":
        vars_ = self.variables + [v for v in other.variables if v not in self.variables]
        doms = {**self.domains, **other.domains}
        table = {}
        for values in itertools.product(*(doms[v] for v in vars_)):
            ev = dict(zip(vars_, values))
            table[values] = self.p(ev) * other.p(ev)
        return Factor(vars_, table, doms)

    def sum_out(self, var: str) -> "Factor":
        vars_ = [v for v in self.variables if v != var]
        table = defaultdict(float)
        idx = self.variables.index(var)
        for values, p in self.table.items():
            table[values[:idx] + values[idx + 1:]] += p
        return Factor(vars_, dict(table), self.domains)

    def normalize(self) -> Dict[Hashable, float]:
        assert len(self.variables) == 1
        return normalize({k[0]: v for k, v in self.table.items()})


def make_factor(var: str, e: Dict[str, Any], bn: BayesNet) -> Factor:
    node = bn.nodes[var]
    vars_ = [v for v in (var,) + node.parents if v not in e]
    doms = {v: bn.domain(v) for v in vars_}
    table = {}
    for values in itertools.product(*(doms[v] for v in vars_)):
        ev = {**e, **dict(zip(vars_, values))}
        table[values] = node.p(ev[var], ev)
    return Factor(vars_, table, doms)


def elimination_ask(X: str, e: Dict[str, Any], bn: BayesNet,
                    stats: Optional[dict] = None) -> Dict[Hashable, float]:
    """Variable elimination; irrelevant variables (not ancestors of X or e) are pruned first."""
    relevant = _ancestors(bn, {X} | set(e))
    factors: List[Factor] = []
    max_size = 0
    for var in reversed(bn.order):
        if var not in relevant:
            continue
        factors.append(make_factor(var, e, bn))
        if var != X and var not in e:                  # hidden -> sum out now
            with_var = [f for f in factors if var in f.variables]
            others = [f for f in factors if var not in f.variables]
            prod = with_var[0]
            for f in with_var[1:]:
                prod = prod.pointwise_product(f)
            max_size = max(max_size, len(prod.table))
            factors = others + [prod.sum_out(var)]
    result = factors[0]
    for f in factors[1:]:
        result = result.pointwise_product(f)
    if stats is not None:
        stats["max_factor_size"] = max_size
    return result.normalize()


def _ancestors(bn: BayesNet, vars_: set) -> set:
    out, stack = set(), list(vars_)
    while stack:
        v = stack.pop()
        if v in out:
            continue
        out.add(v)
        stack.extend(bn.nodes[v].parents)
    return out


# --------------------------------------------------------------------------- approximate
def prior_sample(bn: BayesNet, rng: random.Random) -> Dict[str, Any]:
    event: Dict[str, Any] = {}
    for name in bn.order:
        event[name] = bn.nodes[name].sample(event, rng)
    return event


def rejection_sampling(X, e, bn, n: int = 10_000, seed: int = 0) -> Dict[Hashable, float]:
    rng = random.Random(seed)
    counts = {x: 0 for x in bn.domain(X)}
    for _ in range(n):
        s = prior_sample(bn, rng)
        if all(s[k] == v for k, v in e.items()):
            counts[s[X]] += 1
    if sum(counts.values()) == 0:
        return {x: float("nan") for x in counts}       # every sample rejected
    return normalize(counts)


def likelihood_weighting(X, e, bn, n: int = 10_000, seed: int = 0) -> Dict[Hashable, float]:
    rng = random.Random(seed)
    W = {x: 0.0 for x in bn.domain(X)}
    for _ in range(n):
        event, w = dict(e), 1.0
        for name in bn.order:
            node = bn.nodes[name]
            if name in e:
                w *= node.p(e[name], event)
            else:
                event[name] = node.sample(event, rng)
        W[event[X]] += w
    return normalize(W)


def gibbs_ask(X, e, bn, n: int = 10_000, burn_in: int = 500, seed: int = 0) -> Dict[Hashable, float]:
    rng = random.Random(seed)
    Z = [v for v in bn.order if v not in e]
    state = dict(e)
    for v in Z:
        state[v] = rng.choice(bn.domain(v))
    counts = {x: 0 for x in bn.domain(X)}
    for i in range(n + burn_in):
        for v in Z:
            dist = markov_blanket_distribution(v, state, bn)
            r, acc = rng.random(), 0.0
            for val, p in dist.items():
                acc += p
                if r <= acc:
                    state[v] = val
                    break
        if i >= burn_in:
            counts[state[X]] += 1
    return normalize(counts)


def markov_blanket_distribution(var, state, bn) -> Dict[Hashable, float]:
    node = bn.nodes[var]
    dist = {}
    for val in node.domain:
        s = {**state, var: val}
        p = node.p(val, s)
        for c in bn.children(var):
            p *= bn.nodes[c].p(s[c], s)
        dist[val] = p
    return normalize(dist)


# --------------------------------------------------------------------------- CPT helpers
def boolean_node(name, parents, table: Dict[Tuple, float]) -> BayesNode:
    """table maps parent tuple -> P(name = True)."""
    cpt = {k: {True: p, False: 1 - p} for k, p in table.items()}
    return BayesNode(name, tuple(parents), BOOL, cpt)


def noisy_or_node(name: str, parents: Sequence[str], inhibition: Dict[str, float],
                  leak: float = 0.0) -> BayesNode:
    """P(effect=False | active causes) = (1-leak) * prod_{active} q_i."""
    cpt = {}
    for values in itertools.product(BOOL, repeat=len(parents)):
        p_false = 1.0 - leak
        for par, val in zip(parents, values):
            if val:
                p_false *= inhibition[par]
        cpt[values] = {True: 1 - p_false, False: p_false}
    return BayesNode(name, tuple(parents), BOOL, cpt)


def learn_cpt(rows: Iterable[Dict[str, Any]], child: str, parents: Sequence[str],
              domains: Dict[str, Sequence], alpha: float = 1.0) -> Dict[Tuple, Dict[Hashable, float]]:
    """Maximum-likelihood counts with Laplace smoothing (alpha pseudo-counts per cell)."""
    counts: Dict[Tuple, Dict[Hashable, float]] = {
        key: {v: alpha for v in domains[child]}
        for key in itertools.product(*(domains[p] for p in parents))}
    for r in rows:
        key = tuple(r[p] for p in parents)
        if key in counts and r[child] in counts[key]:
            counts[key][r[child]] += 1
    return {k: normalize(v) for k, v in counts.items()}
