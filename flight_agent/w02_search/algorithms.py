"""Week 2 - Solving problems by searching.

A search problem has five ingredients: initial state, actions, transition model,
goal test and action cost.  Graph search keeps an explored set so repeated states
are not expanded twice.  Frontier disciplines:
  BFS  - FIFO queue             (optimal for unit costs)
  DFS  - LIFO stack             (low memory, not optimal)
  IDS  - depth-limited DFS, deepening
  UCS  - priority g(n)          (optimal for positive costs)
  Greedy best-first - priority h(n)
  A*   - priority f(n) = g(n) + h(n) (optimal with an admissible / consistent h)
"""
from __future__ import annotations

import heapq
import itertools
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Hashable, Iterable, List, Optional, Tuple


class Problem:
    """Abstract formulation; subclass and override."""

    def __init__(self, initial: Hashable):
        self.initial = initial

    def actions(self, state) -> Iterable[Any]:
        raise NotImplementedError

    def result(self, state, action) -> Hashable:
        raise NotImplementedError

    def is_goal(self, state) -> bool:
        raise NotImplementedError

    def action_cost(self, state, action, next_state) -> float:
        return 1.0

    def h(self, state) -> float:
        return 0.0


@dataclass(order=False)
class Node:
    state: Hashable
    parent: Optional["Node"] = None
    action: Any = None
    path_cost: float = 0.0
    depth: int = 0

    def path(self) -> List["Node"]:
        n, out = self, []
        while n is not None:
            out.append(n)
            n = n.parent
        return out[::-1]

    def states(self) -> list:
        return [n.state for n in self.path()]

    def actions(self) -> list:
        return [n.action for n in self.path()[1:]]


def expand(problem: Problem, node: Node):
    for a in problem.actions(node.state):
        s2 = problem.result(node.state, a)
        cost = node.path_cost + problem.action_cost(node.state, a, s2)
        yield Node(s2, node, a, cost, node.depth + 1)


@dataclass
class SearchResult:
    node: Optional[Node]
    expanded: int
    algorithm: str
    trace: List[Hashable] = field(default_factory=list)   # expansion order (for teaching)

    @property
    def found(self) -> bool:
        return self.node is not None

    @property
    def cost(self) -> float:
        return self.node.path_cost if self.node else float("inf")

    @property
    def path(self) -> list:
        return self.node.states() if self.node else []


def breadth_first_search(problem: Problem) -> SearchResult:
    node = Node(problem.initial)
    if problem.is_goal(node.state):
        return SearchResult(node, 0, "BFS", [node.state])
    frontier, reached, trace = deque([node]), {node.state}, []
    while frontier:
        node = frontier.popleft()
        trace.append(node.state)
        for child in expand(problem, node):
            if problem.is_goal(child.state):           # early goal test
                return SearchResult(child, len(trace), "BFS", trace)
            if child.state not in reached:
                reached.add(child.state)
                frontier.append(child)
    return SearchResult(None, len(trace), "BFS", trace)


def depth_first_search(problem: Problem, limit: Optional[int] = None,
                       max_expansions: Optional[int] = None) -> SearchResult:
    """Tree-search DFS that only avoids cycles along the current path.  It can enumerate
    exponentially many paths before reaching a goal, so `max_expansions` (if given) makes
    it give up and report "not found" - DFS is not complete in any practical sense."""
    frontier, trace = [Node(problem.initial)], []
    while frontier:
        if max_expansions is not None and len(trace) >= max_expansions:
            break
        node = frontier.pop()
        trace.append(node.state)
        if problem.is_goal(node.state):
            return SearchResult(node, len(trace), "DFS", trace)
        if limit is not None and node.depth >= limit:
            continue
        on_path = set(node.states())                  # avoid cycles along the path
        children = [c for c in expand(problem, node) if c.state not in on_path]
        frontier.extend(reversed(children))
    return SearchResult(None, len(trace), "DFS", trace)


def iterative_deepening_search(problem: Problem, max_depth: int = 50) -> SearchResult:
    total = 0
    for depth in range(max_depth + 1):
        r = depth_first_search(problem, limit=depth)
        total += r.expanded
        if r.found:
            return SearchResult(r.node, total, "IDS", r.trace)
    return SearchResult(None, total, "IDS")


def best_first_search(problem: Problem, f: Callable[[Node], float], name: str) -> SearchResult:
    node = Node(problem.initial)
    counter = itertools.count()                       # tie-breaker keeps heap stable
    frontier = [(f(node), next(counter), node)]
    reached = {node.state: node}
    trace = []
    while frontier:
        _, _, node = heapq.heappop(frontier)
        if node.path_cost > reached[node.state].path_cost:
            continue                                  # stale entry: a cheaper path was found
        trace.append(node.state)
        if problem.is_goal(node.state):               # late goal test -> optimality
            return SearchResult(node, len(trace), name, trace)
        for child in expand(problem, node):
            s = child.state
            if s not in reached or child.path_cost < reached[s].path_cost:
                reached[s] = child
                heapq.heappush(frontier, (f(child), next(counter), child))
    return SearchResult(None, len(trace), name, trace)


def uniform_cost_search(problem: Problem) -> SearchResult:
    return best_first_search(problem, lambda n: n.path_cost, "UCS")


def greedy_best_first_search(problem: Problem) -> SearchResult:
    return best_first_search(problem, lambda n: problem.h(n.state), "Greedy")


def astar_search(problem: Problem, weight: float = 1.0) -> SearchResult:
    """weight > 1 gives weighted A* (faster, bounded-suboptimal)."""
    return best_first_search(problem, lambda n: n.path_cost + weight * problem.h(n.state),
                             "A*" if weight == 1 else f"wA*({weight})")


ALGORITHMS = {
    "BFS": breadth_first_search,
    "DFS": depth_first_search,
    "IDS": iterative_deepening_search,
    "UCS": uniform_cost_search,
    "Greedy": greedy_best_first_search,
    "A*": astar_search,
}


# --------------------------------------------------------------------------- graphs
class GraphProblem(Problem):
    """Route finding on an explicit weighted graph {u: {v: cost}} with optional coordinates."""

    def __init__(self, initial, goals, graph: dict, heuristic: Optional[Callable] = None):
        super().__init__(initial)
        self.goals = set(goals) if not isinstance(goals, str) else {goals}
        self.graph = graph
        self._h = heuristic

    def actions(self, state):
        return list(self.graph.get(state, {}).keys())

    def result(self, state, action):
        return action

    def is_goal(self, state):
        return state in self.goals

    def action_cost(self, s, a, s2):
        return self.graph[s][a]

    def h(self, state):
        return self._h(state) if self._h else 0.0


def check_admissible(problem: GraphProblem, true_cost: Callable[[Hashable], float]) -> List[Tuple]:
    """Return states where h overestimates the true cost-to-goal (empty list = admissible)."""
    bad = []
    for s in problem.graph:
        if problem.h(s) > true_cost(s) + 1e-9:
            bad.append((s, problem.h(s), true_cost(s)))
    return bad


def check_consistent(problem: GraphProblem) -> List[Tuple]:
    """h(n) <= c(n, n') + h(n') for every edge (triangle inequality)."""
    bad = []
    for u, nbrs in problem.graph.items():
        for v, c in nbrs.items():
            if problem.h(u) > c + problem.h(v) + 1e-9:
                bad.append((u, v, problem.h(u), c, problem.h(v)))
    return bad
