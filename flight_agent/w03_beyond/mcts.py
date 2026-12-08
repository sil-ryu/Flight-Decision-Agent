"""Weeks 3-4 - Monte Carlo tree search (UCT).

Each iteration: (1) SELECT a path with UCB1 = mean + c sqrt(ln N_parent / N_child),
(2) EXPAND one untried action, (3) SIMULATE a rollout to a terminal state with a
default policy, (4) BACK-PROPAGATE the return along the selected path only.
After the budget, play the most-visited root action.

Works on any generative model with actions(s), sample(s, a, rng), utility(s) and a
`terminal` attribute on states (the flight model provides all four), so it can be
compared against the exact expectimax answer.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

import numpy as np


@dataclass
class MCTSNode:
    state: object
    parent: Optional["MCTSNode"] = None
    action: Optional[str] = None
    children: Dict[str, "MCTSNode"] = field(default_factory=dict)
    N: int = 0
    W: float = 0.0

    @property
    def mean(self) -> float:
        return self.W / self.N if self.N else 0.0


def uct_search(model, root_state, iterations: int = 3000, c: float = 1.4, seed: int = 0,
               rollout_policy: Optional[Callable] = None, scale: Optional[float] = None) -> Dict:
    """Open-loop UCT over action sequences; chance outcomes are re-sampled each visit."""
    rng = np.random.default_rng(seed)
    root = MCTSNode(root_state)
    scale = scale or abs(model.costs.diversion_fixed) or 1.0

    def rollout(s):
        while not s.terminal:
            acts = model.actions(s)
            a = rollout_policy(s, acts, rng) if rollout_policy else acts[rng.integers(len(acts))]
            s = model.sample(s, a, rng)
        return model.utility(s) / scale

    for _ in range(iterations):
        node, s = root, root_state
        # selection (open loop: a sampled outcome may change which actions are legal)
        while not s.terminal:
            legal = model.actions(s)
            if any(a not in node.children for a in legal):
                break
            parent = node
            node = max((parent.children[a] for a in legal),
                       key=lambda ch: ch.mean + c * math.sqrt(math.log(parent.N + 1) / (ch.N + 1e-9)))
            s = model.sample(s, node.action, rng)
        # expansion
        if not s.terminal:
            untried = [a for a in model.actions(s) if a not in node.children]
            a = untried[rng.integers(len(untried))]
            child = MCTSNode(None, node, a)
            node.children[a] = child
            node = child
            s = model.sample(s, a, rng)
        # simulation
        ret = rollout(s)
        # back-propagation
        while node is not None:
            node.N += 1
            node.W += ret
            node = node.parent

    stats = {a: {"visits": ch.N, "mean_utility": ch.mean * scale} for a, ch in root.children.items()}
    best = max(root.children.items(), key=lambda kv: kv[1].N)[0] if root.children else None
    return {"action": best, "stats": stats, "iterations": iterations}


def greedy_rollout_policy(model):
    """A sensible default policy: approach if likely to land, hold while fuel allows, else divert."""
    def pol(s, acts, rng):
        p = model.land_prob(s.step, s.cat)
        if p > 0.8 or "HOLD" not in acts:
            return "APPROACH" if p > 0.5 else "DIVERT"
        return "HOLD" if rng.random() < 0.7 else "DIVERT"
    return pol
