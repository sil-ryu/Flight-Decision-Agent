"""Week 3 - Online search in unknown environments: LRTA*.

The agent only learns an action's outcome / true cost by executing it.  It keeps a
table H(s) of cost-to-go estimates (initialised by an admissible heuristic) and after
each move updates  H(s) <- min_a [c(s, a, s') + H(s')]  using what it has learned.
"Optimism under uncertainty": untried actions are assumed to lead straight to cheap
states, so the agent explores; repeated visits raise H in dips so it escapes them.

Applied: online re-routing - hazard penalties on airway legs are only discovered when
the aircraft flies them (a new PIREP), as in a real diversion where the picture changes.
"""
from __future__ import annotations

from typing import Callable, Dict, Hashable, List, Optional, Tuple


class LRTAStarAgent:
    def __init__(self, neighbours: Callable[[Hashable], List[Hashable]], is_goal: Callable[[Hashable], bool],
                 h: Callable[[Hashable], float], believed_cost: Callable[[Hashable, Hashable], float]):
        self.neighbours = neighbours
        self.is_goal = is_goal
        self.h = h
        self.believed_cost = believed_cost
        self.H: Dict[Hashable, float] = {}
        self.learned_cost: Dict[Tuple[Hashable, Hashable], float] = {}

    def cost(self, s, s2) -> float:
        return self.learned_cost.get((s, s2), self.believed_cost(s, s2))

    def lrta_cost(self, s, s2) -> float:
        if s2 is None:
            return self.h(s)
        return self.cost(s, s2) + self.H.get(s2, self.h(s2))

    def step(self, s) -> Optional[Hashable]:
        if self.is_goal(s):
            return None
        self.H.setdefault(s, self.h(s))
        nbrs = self.neighbours(s)
        best = min(nbrs, key=lambda s2: self.lrta_cost(s, s2))
        self.H[s] = self.lrta_cost(s, best)          # learn after looking, then move
        return best


def run_lrta(agent: LRTAStarAgent, start, true_cost: Callable[[Hashable, Hashable], float],
             max_steps: int = 100) -> Dict:
    s, path, total = start, [start], 0.0
    for _ in range(max_steps):
        nxt = agent.step(s)
        if nxt is None:
            break
        c = true_cost(s, nxt)
        agent.learned_cost[(s, nxt)] = c             # outcome observed only after acting
        agent.H[s] = min(agent.lrta_cost(s, s2) for s2 in agent.neighbours(s))
        total += c
        s = nxt
        path.append(s)
    return {"path": path, "cost": total, "reached_goal": agent.is_goal(s), "H": dict(agent.H)}
