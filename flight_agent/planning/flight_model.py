"""The sequential WAIT-or-REROUTE model shared by Weeks 3, 4 and 12.

The aircraft is at the destination's approach fix.  Every 15-minute epoch the agent
chooses one action:

  APPROACH  - fly the approach now.  Nature decides: landed (prob p_land[step][cat],
              from the Bayesian network) or missed (costs one epoch + go-around).
              In state BLM (below minimums) it almost surely fails (BN: ~98 %); the legal
              approach ban on the *reported* weather is enforced by the Week-6 rule book
              in front of the planner.  Not allowed after `max_missed` missed approaches.
  HOLD      - hold one epoch (needs >= 15 min of discretionary fuel).  Nature moves the
              weather: w' ~ M_k[w, :] (HMM transition conditioned on future TAF evidence).
              With the semi-Markov weather model the weather state w = (category, dwell):
              how long the category has lasted changes how likely it is to end, so a
              4-hour fog is not expected to lift as fast as one that formed 15 min ago.
  DIVERT    - fly the A* route to the best alternate.  Nature: alternate usable
              (p_alt) or not (second diversion).  Diverting with negative discretionary
              fuel means landing below final reserve -> EMERGENCY.

Discretionary fuel = fuel on board minus (fuel to the alternate + final reserve), so
holding never silently eats diversion fuel; the Week-6 rules forbid that explicitly.
States are small (step, category, dwell, missed approaches, fuel), so expectimax with a
transposition table solves the model exactly.  With n_dwell = 1 it is the first-order
Markov model.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from ..config import CATEGORIES, CostModel
from ..w12_decisions.utility import UtilityFunction, exponential

APPROACH, HOLD, DIVERT = "APPROACH", "HOLD", "DIVERT"
ACTIONS = (APPROACH, HOLD, DIVERT)
LANDED, DIVERTED, DIVERTED2, EMERGENCY = "LANDED", "DIVERTED", "DIVERTED2", "EMERGENCY"
SAFE_TERMINALS = {LANDED, DIVERTED, DIVERTED2}
BLM = CATEGORIES.index("BLM")


@dataclass(frozen=True)
class FState:
    step: int
    cat: int
    missed: int
    fuel: int
    terminal: str = ""
    dwell: int = 0                 # 15-min steps spent in `cat` so far (semi-Markov; 0 if Markov)

    def describe(self) -> str:
        if self.terminal:
            return f"{self.terminal}@{self.step * 15}min"
        age = f" ({self.dwell * 15}{'+' if self.dwell >= 16 else ''} min)" if self.dwell else ""
        return f"t+{self.step * 15}min {CATEGORIES[self.cat]}{age} fuel={self.fuel} missed={self.missed}"


@dataclass
class FlightDecisionModel:
    transitions: Sequence[np.ndarray]        # M_k for k = 0.. over weather states (from the HMM)
    p_land: np.ndarray                       # [step, cat] approach success probability
    initial_belief: np.ndarray               # P(weather state at step 0); state = cat * n_dwell + dwell
    fuel0: int                               # discretionary fuel at step 0 (minutes)
    divert_minutes: float                    # A* route flight time to the alternate
    p_alt: float                             # P(alternate usable on arrival)
    costs: CostModel = field(default_factory=CostModel)
    utility_fn: Optional[UtilityFunction] = None
    step_min: int = 15
    eps: float = 1e-4                        # outcomes below this probability are ignored
    max_missed: int = 2                      # operator policy: divert after two missed approaches
    missed0: int = 0                         # missed approaches already flown
    n_dwell: int = 1                         # dwell values per category (1 = first-order Markov)
    category_transitions: Optional[Sequence[np.ndarray]] = None   # 5 x 5 views (dwell marginalised)

    def __post_init__(self):
        if self.utility_fn is None:
            self.utility_fn = exponential(self.costs.risk_tolerance)
        self._memo: Dict[FState, Tuple[float, Optional[str]]] = {}

    # ---------------------------------------------------------------- dynamics
    def transition(self, step: int) -> np.ndarray:
        k = min(step, len(self.transitions) - 1)
        return self.transitions[k]

    def category_transition(self, step: int) -> np.ndarray:
        """Category-level 5 x 5 matrix (for the one-shot decision network and belief sets)."""
        if self.n_dwell == 1 or not self.category_transitions:
            return self.transition(step)
        return self.category_transitions[min(step, len(self.category_transitions) - 1)]

    def _weather_successors(self, s: "FState", scale: float = 1.0):
        """(prob, cat', dwell') after one epoch of weather evolution."""
        K = self.n_dwell
        row = self.transition(s.step)[s.cat * K + s.dwell]
        return [(scale * float(p), w // K, w % K) for w, p in enumerate(row) if scale * p > self.eps]

    def land_prob(self, step: int, cat: int) -> float:
        k = min(step, self.p_land.shape[0] - 1)
        return float(self.p_land[k, cat])

    def initial_states(self) -> List[Tuple[float, FState]]:
        K = self.n_dwell
        return [(float(p), FState(0, w // K, self.missed0, self.fuel0, dwell=w % K))
                for w, p in enumerate(self.initial_belief) if p > self.eps]

    def category_belief(self) -> np.ndarray:
        return np.asarray(self.initial_belief).reshape(-1, self.n_dwell).sum(axis=1)

    def likely_state(self, cat: Optional[int] = None) -> "FState":
        """Most likely initial state (of a given category)."""
        K = self.n_dwell
        b = np.asarray(self.initial_belief).reshape(-1, K)
        cat = int(np.argmax(b.sum(axis=1))) if cat is None else cat
        return FState(0, cat, self.missed0, self.fuel0, dwell=int(np.argmax(b[cat])))

    def actions(self, s: FState) -> List[str]:
        if s.terminal:
            return []
        acts = []
        if s.missed < self.max_missed:
            acts.append(APPROACH)
        if s.fuel >= self.step_min:
            acts.append(HOLD)
        acts.append(DIVERT)
        return acts

    def outcomes(self, s: FState, a: str) -> List[Tuple[float, FState]]:
        nxt = s.step + 1
        if a == HOLD:
            return [(p, FState(nxt, c, s.missed, s.fuel - self.step_min, dwell=d))
                    for p, c, d in self._weather_successors(s)]
        if a == APPROACH:
            p = self.land_prob(s.step, s.cat)
            out = []
            if p > self.eps:
                out.append((p, FState(s.step, s.cat, s.missed, s.fuel, LANDED)))
            if 1 - p > self.eps:
                if s.fuel - self.step_min < 0:
                    # missed with no discretionary fuel left: must divert below reserve
                    out.append((1 - p, FState(nxt, s.cat, s.missed + 1, s.fuel - self.step_min, EMERGENCY)))
                else:
                    out += [(q, FState(nxt, c, s.missed + 1, s.fuel - self.step_min, dwell=d))
                            for q, c, d in self._weather_successors(s, 1 - p)]
            return out
        if a == DIVERT:
            if s.fuel < 0:
                return [(1.0, FState(s.step, s.cat, s.missed, s.fuel, EMERGENCY))]
            out = []
            if self.p_alt > self.eps:
                out.append((self.p_alt, FState(s.step, s.cat, s.missed, s.fuel, DIVERTED)))
            if 1 - self.p_alt > self.eps:
                out.append((1 - self.p_alt, FState(s.step, s.cat, s.missed, s.fuel, DIVERTED2)))
            return out
        raise ValueError(a)

    def sample(self, s: FState, a: str, rng) -> FState:
        outs = self.outcomes(s, a)
        probs = np.array([p for p, _ in outs])
        return outs[rng.choice(len(outs), p=probs / probs.sum())][1]

    # ---------------------------------------------------------------- consequences
    def cost(self, s: FState) -> float:
        c = self.costs
        held = s.step * self.step_min
        total = (c.airborne_per_min + c.delay_per_min + c.hold_penalty_per_min) * held + c.missed_approach * s.missed
        if s.terminal in (DIVERTED, DIVERTED2, EMERGENCY):
            total += c.airborne_per_min * self.divert_minutes + c.diversion_fixed
        if s.terminal == DIVERTED2:
            total += c.second_diversion
        if s.terminal == EMERGENCY:
            total += c.emergency
        return total

    def utility(self, s: FState) -> float:
        return self.utility_fn(-self.cost(s))

    def attributes(self, s: FState) -> Dict[str, float]:
        """Multi-attribute view of an outcome (Week 12)."""
        return {"delay_min": s.step * self.step_min + (self.divert_minutes + 60 if s.terminal.startswith("DIVERT") else 0),
                "cost_usd": self.cost(s),
                "safety_event": 1.0 if s.terminal == EMERGENCY else 0.0,
                "at_destination": 1.0 if s.terminal == LANDED else 0.0}

    # ---------------------------------------------------------------- exact solution
    def value(self, s: FState) -> float:
        return self._solve(s)[0]

    def best_action(self, s: FState) -> Optional[str]:
        return self._solve(s)[1]

    def q_value(self, s: FState, a: str) -> float:
        return sum(p * self.value(s2) for p, s2 in self.outcomes(s, a))

    def _solve(self, s: FState) -> Tuple[float, Optional[str]]:
        """Expectimax (Week 4 chance nodes) with a transposition table."""
        if s in self._memo:
            return self._memo[s]
        if s.terminal:
            res = (self.utility(s), None)
        else:
            best = (-np.inf, None)
            for a in self.actions(s):
                q = sum(p * self._solve(s2)[0] for p, s2 in self.outcomes(s, a))
                if q > best[0]:
                    best = (q, a)
            res = best
        self._memo[s] = res
        return res

    def root_q(self) -> Dict[str, float]:
        """Q(a | evidence) averaged over the uncertain category at the fix (action-utility table).
        Legality depends only on fuel and missed approaches, which are known, so an action is
        either legal in every initial state or in none."""
        q = {}
        for a in ACTIONS:
            states = self.initial_states()
            if all(a in self.actions(s) for _, s in states):
                q[a] = sum(p * self.q_value(s, a) for p, s in states)
        return q

    def outcome_distribution(self, first_action: str) -> List[Tuple[float, FState]]:
        """Distribution over terminal states when taking first_action then acting optimally."""
        dist: Dict[FState, float] = {}

        def walk(s, p, a=None):
            if p < 1e-7:
                return
            if s.terminal:
                dist[s] = dist.get(s, 0.0) + p
                return
            act = a or self.best_action(s)
            for q, s2 in self.outcomes(s, act):
                walk(s2, p * q)

        for p, s in self.initial_states():
            if first_action in self.actions(s):
                walk(s, p, first_action)
        return [(p, s) for s, p in dist.items()]

    def policy_tree(self, max_depth: int = 4, min_prob: float = 0.05) -> List[str]:
        """Readable contingency plan from the optimal policy (most probable branches)."""
        lines: List[str] = []

        def walk(s, p, depth, indent):
            if s.terminal or depth > max_depth or p < min_prob:
                if s.terminal:
                    lines.append(f"{indent}-> {s.terminal} (p={p:.2f})")
                return
            a = self.best_action(s)
            lines.append(f"{indent}[{s.describe()}] {a}")
            for q, s2 in sorted(self.outcomes(s, a), key=lambda x: -x[0]):
                walk(s2, p * q, depth + 1, indent + "   ")

        for p, s in self.initial_states():
            if p >= min_prob:
                walk(s, p, 0, "")
        return lines
