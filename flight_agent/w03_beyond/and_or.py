"""Week 3 - Search with nondeterministic actions: AND-OR search -> conditional plans.

OR nodes: the agent chooses ONE action.  AND nodes: the plan must cover EVERY outcome
of that action.  A solution is a contingency plan "[a, if s1: plan1, if s2: plan2]".
Cycles along the current path are failures (the textbook version without loops).

Applied: outcomes of APPROACH are {landed, missed}; outcomes of HOLD are every
plausible weather category.  A plan that reaches a safe landing in *every* plausible
outcome is a guaranteed-safe contingency plan - the fallback the briefing quotes.
"""
from __future__ import annotations

from typing import Callable, Dict, Hashable, Iterable, List, Optional, Tuple, Union

FAILURE = None
Plan = Union[list, None]


class NondeterministicProblem:
    def __init__(self, initial):
        self.initial = initial

    def actions(self, state) -> Iterable:
        raise NotImplementedError

    def results(self, state, action) -> List[Hashable]:
        raise NotImplementedError

    def is_goal(self, state) -> bool:
        raise NotImplementedError


def and_or_search(problem: NondeterministicProblem, acyclic: bool = False) -> Plan:
    """acyclic=True enables a memo of solved / failed states (valid only when the state
    space has no cycles, as in the flight model where time always advances)."""
    memo: Optional[dict] = {} if acyclic else None
    return or_search(problem, problem.initial, [], memo)


def or_search(problem, state, path, memo=None) -> Plan:
    if problem.is_goal(state):
        return []
    if state in path:
        return FAILURE
    if memo is not None and state in memo:
        return memo[state]
    result = FAILURE
    for action in problem.actions(state):
        plan = and_search(problem, problem.results(state, action), [state] + path, memo)
        if plan is not FAILURE:
            result = [action, plan]
            break
    if memo is not None:
        memo[state] = result
    return result


def and_search(problem, states, path, memo=None) -> Optional[Dict]:
    plans = {}
    for s in states:
        plan = or_search(problem, s, path, memo)
        if plan is FAILURE:
            return FAILURE
        plans[s] = plan
    return plans


def plan_to_lines(plan: Plan, describe: Callable = str, indent: str = "") -> List[str]:
    if plan is FAILURE:
        return [indent + "FAILURE"]
    if plan == []:
        return [indent + "goal reached"]
    action, branches = plan
    lines = [f"{indent}{action}"]
    if len(branches) == 1:
        (s, sub), = branches.items()
        return lines + plan_to_lines(sub, describe, indent)
    for s, sub in branches.items():
        lines.append(f"{indent}  if {describe(s)}:")
        lines += plan_to_lines(sub, describe, indent + "    ")
    return lines


# --------------------------------------------------------------------------- erratic vacuum (lecture)
class ErraticVacuum(NondeterministicProblem):
    """State: (location, dirtA, dirtB).  Suck on a dirty square may also clean the other;
    Suck on a clean square may deposit dirt."""

    def __init__(self, initial=("A", True, True)):
        super().__init__(initial)

    def actions(self, s):
        return ["Suck", "Right", "Left"]

    def results(self, s, a):
        loc, da, db = s
        if a == "Right":
            return [("B", da, db)]
        if a == "Left":
            return [("A", da, db)]
        if loc == "A":
            return [("A", False, db), ("A", False, False)] if da else [("A", False, db), ("A", True, db)]
        return [("B", da, False), ("B", False, False)] if db else [("B", da, False), ("B", da, True)]

    def is_goal(self, s):
        return not s[1] and not s[2]


# --------------------------------------------------------------------------- flight adapter
class FlightContingencyProblem(NondeterministicProblem):
    """Nondeterministic view of the flight model: every outcome with p >= eps may happen.
    Goal: any safe terminal (landed at destination or at an alternate)."""

    def __init__(self, model, initial, preferred_first: Optional[Callable] = None, eps: float = 0.02):
        super().__init__(initial)
        self.m = model
        self.eps = eps
        self.preferred_first = preferred_first

    def actions(self, s):
        acts = self.m.actions(s)
        if self.preferred_first:
            pref = self.preferred_first(s)
            if pref in acts:
                acts = [pref] + [a for a in acts if a != pref]
        return acts

    def results(self, s, a):
        outs = [o for p, o in self.m.outcomes(s, a) if p >= self.eps]
        return outs or [max(self.m.outcomes(s, a), key=lambda x: x[0])[1]]

    def is_goal(self, s):
        from ..planning.flight_model import SAFE_TERMINALS
        return s.terminal in SAFE_TERMINALS
