"""Week 3 - Local search and optimisation.

When only the final configuration matters (not the path), keep one (or k) current
states and move to neighbours:
  * hill climbing (steepest ascent) - stops at local maxima / plateaux / ridges;
    random restarts escape them,
  * simulated annealing - accepts a worse move with probability exp(dE / T), T cools,
  * local beam search  - keep the k best states among all successors,
  * genetic algorithm  - population, fitness-proportional selection, crossover,
    mutation (crossover preserves blocks; representation matters).

All routines MAXIMISE `value`.  The project uses them as the learning element of the
learning agent (Week 1): tuning the thresholds of a parametric hold/divert policy on
the training months (see evaluation/backtest.py).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable, Generic, List, Sequence, Tuple, TypeVar

S = TypeVar("S")


@dataclass
class LocalResult(Generic[S]):
    state: S
    value: float
    evaluations: int
    history: List[float] = field(default_factory=list)
    algorithm: str = ""


def hill_climbing(initial: S, neighbours: Callable[[S], Sequence[S]], value: Callable[[S], float],
                  max_steps: int = 1000) -> LocalResult[S]:
    current, cur_v, evals, hist = initial, value(initial), 1, []
    for _ in range(max_steps):
        hist.append(cur_v)
        nbrs = list(neighbours(current))
        if not nbrs:
            break
        scored = [(value(n), n) for n in nbrs]
        evals += len(scored)
        best_v, best = max(scored, key=lambda x: x[0])
        if best_v <= cur_v:
            break                                   # local maximum (or plateau)
        current, cur_v = best, best_v
    return LocalResult(current, cur_v, evals, hist, "hill-climbing")


def random_restart_hill_climbing(random_state: Callable[[random.Random], S], neighbours, value,
                                 restarts: int = 10, seed: int = 0) -> LocalResult[S]:
    rng = random.Random(seed)
    best, evals = None, 0
    for _ in range(restarts):
        r = hill_climbing(random_state(rng), neighbours, value)
        evals += r.evaluations
        if best is None or r.value > best.value:
            best = r
    best.evaluations, best.algorithm = evals, f"hill-climbing x{restarts} restarts"
    return best


def exp_schedule(k: float = 20, lam: float = 0.005, limit: int = 2000) -> Callable[[int], float]:
    return lambda t: k * math.exp(-lam * t) if t < limit else 0.0


def simulated_annealing(initial: S, random_neighbour: Callable[[S, random.Random], S],
                        value: Callable[[S], float], schedule=None, seed: int = 0) -> LocalResult[S]:
    rng = random.Random(seed)
    schedule = schedule or exp_schedule()
    current, cur_v = initial, value(initial)
    best, best_v, evals, hist = current, cur_v, 1, []
    t = 0
    while True:
        T = schedule(t)
        if T <= 1e-9:
            break
        nxt = random_neighbour(current, rng)
        nv = value(nxt)
        evals += 1
        dE = nv - cur_v
        if dE > 0 or rng.random() < math.exp(dE / T):
            current, cur_v = nxt, nv
            if cur_v > best_v:
                best, best_v = current, cur_v
        hist.append(cur_v)
        t += 1
    return LocalResult(best, best_v, evals, hist, "simulated-annealing")


def local_beam_search(k: int, random_state: Callable[[random.Random], S],
                      neighbours: Callable[[S], Sequence[S]], value: Callable[[S], float],
                      max_steps: int = 100, seed: int = 0) -> LocalResult[S]:
    rng = random.Random(seed)
    beam = [(value(s), s) for s in (random_state(rng) for _ in range(k))]
    evals, hist = k, []
    for _ in range(max_steps):
        best_v = max(v for v, _ in beam)
        hist.append(best_v)
        pool = {repr(s): (v, s) for v, s in beam}
        for _, s in beam:
            for n in neighbours(s):
                key = repr(n)
                if key not in pool:
                    pool[key] = (value(n), n)
                    evals += 1
        new = sorted(pool.values(), key=lambda x: -x[0])[:k]
        if max(v for v, _ in new) <= best_v:
            beam = new
            break
        beam = new
    v, s = max(beam, key=lambda x: x[0])
    return LocalResult(s, v, evals, hist, f"local-beam(k={k})")


def genetic_algorithm(random_state: Callable[[random.Random], Sequence], value: Callable[[Sequence], float],
                      gene_pool: Callable[[int, random.Random], object], pop_size: int = 30,
                      generations: int = 60, p_mutate: float = 0.1, elitism: int = 2,
                      seed: int = 0) -> LocalResult[tuple]:
    """Individuals are fixed-length sequences; gene_pool(i, rng) draws a value for gene i."""
    rng = random.Random(seed)
    pop = [tuple(random_state(rng)) for _ in range(pop_size)]
    cache = {}

    def fit(ind):
        if ind not in cache:
            cache[ind] = value(ind)
        return cache[ind]

    hist = []
    for _ in range(generations):
        scored = sorted(pop, key=fit, reverse=True)
        hist.append(fit(scored[0]))
        lo = min(fit(i) for i in scored)
        weights = [fit(i) - lo + 1e-6 for i in scored]          # fitness-proportional
        nxt = scored[:elitism]
        while len(nxt) < pop_size:
            x, y = rng.choices(scored, weights=weights, k=2)
            c = rng.randrange(1, len(x)) if len(x) > 1 else 0   # one-point crossover
            child = list(x[:c] + y[c:])
            for i in range(len(child)):
                if rng.random() < p_mutate:
                    child[i] = gene_pool(i, rng)
            nxt.append(tuple(child))
        pop = nxt
    best = max(pop, key=fit)
    return LocalResult(best, fit(best), len(cache), hist, "genetic-algorithm")


# --------------------------------------------------------------------------- 8-queens (lecture)
def queens_conflicts(board: Sequence[int]) -> int:
    """board[c] = row of the queen in column c; count attacking pairs."""
    n, c = len(board), 0
    for i in range(n):
        for j in range(i + 1, n):
            if board[i] == board[j] or abs(board[i] - board[j]) == j - i:
                c += 1
    return c


def queens_neighbours(board: Sequence[int]) -> List[tuple]:
    n = len(board)
    return [tuple(board[:c]) + (r,) + tuple(board[c + 1:]) for c in range(n) for r in range(n) if r != board[c]]
