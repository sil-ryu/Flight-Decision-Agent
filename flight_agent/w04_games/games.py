"""Week 4 - Adversarial search and games.

* Minimax: MAX picks the child with the highest backed-up value, MIN the lowest.
* Alpha-beta pruning: alpha = best value MAX can guarantee so far, beta = best for MIN;
  prune a branch as soon as it cannot affect the decision.  Same answer as minimax,
  fewer nodes, especially with good move ordering.
* Imperfect real-time decisions: cut off at a depth and apply an evaluation function;
  iterative deepening keeps the deepest completed result.
* Stochastic games: chance nodes back up the probability-weighted average
  (expectiminimax).  Scale matters for chance nodes (only positive-linear transforms of
  leaf values preserve the decision).

Applied to the flight decision, "nature" is the second player:
  - expectiminimax: nature is a chance player (the realistic model),
  - minimax: nature is an adversary choosing the worst *plausible* outcome
    (prob >= eps) - a robust, pessimistic plan used as a safety cross-check.
"""
from __future__ import annotations

import math
from typing import Callable, Dict, Hashable, List, Optional, Tuple

MAX_PLAYER, MIN_PLAYER, CHANCE = "MAX", "MIN", "CHANCE"


class Game:
    def to_move(self, state) -> str:
        raise NotImplementedError

    def actions(self, state) -> List:
        raise NotImplementedError

    def result(self, state, move):
        raise NotImplementedError

    def is_terminal(self, state) -> bool:
        raise NotImplementedError

    def utility(self, state) -> float:
        """Utility from MAX's viewpoint."""
        raise NotImplementedError

    def chances(self, state) -> List[Tuple[float, Hashable]]:
        """For CHANCE nodes: [(probability, next_state)]."""
        raise NotImplementedError


# --------------------------------------------------------------------------- minimax
def minimax_search(game: Game, state, stats: Optional[dict] = None) -> Tuple[float, object]:
    stats = stats if stats is not None else {}
    stats.setdefault("nodes", 0)

    def value(s):
        stats["nodes"] += 1
        if game.is_terminal(s):
            return game.utility(s), None
        player = game.to_move(s)
        best_v = -math.inf if player == MAX_PLAYER else math.inf
        best_m = None
        for m in game.actions(s):
            v, _ = value(game.result(s, m))
            if (player == MAX_PLAYER and v > best_v) or (player == MIN_PLAYER and v < best_v):
                best_v, best_m = v, m
        return best_v, best_m

    return value(state)


def alphabeta_search(game: Game, state, stats: Optional[dict] = None,
                     cutoff: Optional[Callable[[object, int], bool]] = None,
                     eval_fn: Optional[Callable[[object], float]] = None,
                     order: Optional[Callable[[object, list], list]] = None) -> Tuple[float, object]:
    """Alpha-beta with optional depth cutoff + evaluation function and move ordering."""
    stats = stats if stats is not None else {}
    stats.setdefault("nodes", 0)
    stats.setdefault("pruned", 0)

    def max_value(s, alpha, beta, depth):
        stats["nodes"] += 1
        if game.is_terminal(s):
            return game.utility(s), None
        if cutoff and cutoff(s, depth):
            return eval_fn(s), None
        v, move = -math.inf, None
        moves = game.actions(s)
        moves = order(s, moves) if order else moves
        for i, m in enumerate(moves):
            v2, _ = min_value(game.result(s, m), alpha, beta, depth + 1)
            if v2 > v:
                v, move = v2, m
                alpha = max(alpha, v)
            if v >= beta:
                stats["pruned"] += len(moves) - i - 1
                return v, move
        return v, move

    def min_value(s, alpha, beta, depth):
        stats["nodes"] += 1
        if game.is_terminal(s):
            return game.utility(s), None
        if cutoff and cutoff(s, depth):
            return eval_fn(s), None
        v, move = math.inf, None
        moves = game.actions(s)
        moves = order(s, moves) if order else moves
        for i, m in enumerate(moves):
            v2, _ = max_value(game.result(s, m), alpha, beta, depth + 1)
            if v2 < v:
                v, move = v2, m
                beta = min(beta, v)
            if v <= alpha:
                stats["pruned"] += len(moves) - i - 1
                return v, move
        return v, move

    if game.to_move(state) == MAX_PLAYER:
        return max_value(state, -math.inf, math.inf, 0)
    return min_value(state, -math.inf, math.inf, 0)


def iterative_deepening_alphabeta(game: Game, state, eval_fn, max_depth: int = 8,
                                  node_budget: int = 200_000) -> Tuple[float, object, int]:
    """Deepen until the node budget runs out; return the deepest completed result."""
    best = (eval_fn(state), None, 0)
    used = 0
    for depth in range(1, max_depth + 1):
        stats: Dict[str, int] = {}
        v, m = alphabeta_search(game, state, stats, cutoff=lambda s, d: d >= depth, eval_fn=eval_fn)
        used += stats["nodes"]
        best = (v, m, depth)
        if used > node_budget:
            break
    return best


# --------------------------------------------------------------------------- expectiminimax
def expectiminimax(game: Game, state, depth_limit: int = 50,
                   eval_fn: Optional[Callable] = None, stats: Optional[dict] = None) -> Tuple[float, object]:
    stats = stats if stats is not None else {}
    stats.setdefault("nodes", 0)

    def value(s, depth):
        stats["nodes"] += 1
        if game.is_terminal(s):
            return game.utility(s), None
        if depth >= depth_limit and eval_fn is not None:
            return eval_fn(s), None
        player = game.to_move(s)
        if player == CHANCE:
            return sum(p * value(s2, depth + 1)[0] for p, s2 in game.chances(s)), None
        best_v = -math.inf if player == MAX_PLAYER else math.inf
        best_m = None
        for m in game.actions(s):
            v, _ = value(game.result(s, m), depth + 1)
            if (player == MAX_PLAYER and v > best_v) or (player == MIN_PLAYER and v < best_v):
                best_v, best_m = v, m
        return best_v, best_m

    return value(state, 0)


# --------------------------------------------------------------------------- explicit trees
class TreeGame(Game):
    """A game given as a nested structure, for teaching examples:
    ("MAX", {"a": subtree, ...}), ("MIN", {...}), ("CHANCE", [(p, subtree), ...]) or a number."""

    def to_move(self, s):
        return s[0]

    def actions(self, s):
        return list(s[1].keys())

    def result(self, s, m):
        return s[1][m]

    def is_terminal(self, s):
        return isinstance(s, (int, float))

    def utility(self, s):
        return float(s)

    def chances(self, s):
        return s[1]


# --------------------------------------------------------------------------- flight adapter
FLIGHT_MINIMAX_EPS = 0.10
FLIGHT_MINIMAX_DEPTH = 8


class FlightGame(Game):
    """The flight model as a two-player game: agent (MAX) vs nature.

    adversarial=True  -> nature is MIN and may pick any outcome with prob >= eps
    adversarial=False -> nature is a CHANCE player (expectiminimax)."""

    def __init__(self, model, adversarial: bool = False, eps: float = 0.05):
        self.m = model
        self.adversarial = adversarial
        self.eps = eps

    def to_move(self, s):
        if s[0] == "AGENT":
            return MAX_PLAYER
        return MIN_PLAYER if self.adversarial else CHANCE

    def actions(self, s):
        if s[0] == "AGENT":
            return self.m.actions(s[1])
        outs = self.m.outcomes(s[1], s[2])
        plausible = [o for p, o in outs if p >= self.eps] or [max(outs, key=lambda x: x[0])[1]]
        return plausible

    def result(self, s, move):
        if s[0] == "AGENT":
            return ("NATURE", s[1], move)
        return ("AGENT", move)

    def is_terminal(self, s):
        return s[0] == "AGENT" and bool(s[1].terminal)

    def utility(self, s):
        return self.m.utility(s[1])

    def chances(self, s):
        return [(p, ("AGENT", o)) for p, o in self.m.outcomes(s[1], s[2])]


FLIGHT_FEATURES = ["bias", "p_land_now", "u_land_now", "u_divert_now", "mix_land_or_divert",
                   "fuel_h", "missed", "is_below_minimums", "steps_held"]


def flight_features(model, st) -> list:
    """Features of a non-terminal flight state for a learned evaluation function (Week 4:
    a weighted linear function of state features, fitted to exact expectimax values)."""
    from ..planning.flight_model import BLM, LANDED, FState
    p = model.land_prob(st.step, st.cat)
    u_land = model.utility(FState(st.step, st.cat, st.missed, st.fuel, LANDED))
    u_div = sum(q * model.utility(o) for q, o in model.outcomes(st, "DIVERT"))
    return [1.0, p, u_land, u_div, p * u_land + (1 - p) * u_div, st.fuel / 60.0, float(st.missed),
            float(st.cat == BLM), float(st.step)]


def learned_flight_eval_fn(model, weights):
    """Evaluation at the cutoff from learned weights over FLIGHT_FEATURES."""
    w = list(weights)

    def ev(s):
        st = s[1]
        if st.terminal:
            return model.utility(st)
        return float(sum(a * b for a, b in zip(w, flight_features(model, st))))
    return ev


def flight_eval_fn(model):
    """Evaluation at the cutoff: utility of diverting right now (a pessimistic estimate)."""
    def ev(s):
        st = s[1]
        if st.terminal:
            return model.utility(st)
        return sum(p * model.utility(o) for p, o in model.outcomes(st, "DIVERT"))
    return ev
