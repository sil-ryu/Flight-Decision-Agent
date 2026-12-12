"""Week 1 - Intelligent agents: PEAS, environment properties and the agent-type spectrum.

Acting rationally: for each percept sequence, choose the action expected to maximise the
performance measure, given the evidence and built-in knowledge.

The spectrum, from simple to complex, all implemented against the same environment:
  SimpleReflexAgent      condition-action rules on the CURRENT percept only
  ModelBasedReflexAgent  keeps internal state (recent trend of the weather)
  GoalBasedAgent         goal "land at the destination"; looks ahead with the TAF
  UtilityBasedAgent      maximises expected utility (the full FlightDecisionAgent)
  LearningAgent          performance element = threshold policy; critic = replayed cost;
                         learning element = local search (Week 3); problem generator =
                         random training scenarios
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from .. import config as C
from ..data.weather import UNLIMITED_CEILING

PEAS = {
    "agent": "Flight Decision Agent (airline dispatch / flight-deck decision support)",
    "performance": ["safety: never land below final fuel reserve, never start an approach below minimums",
                    "cost: airborne minutes, passenger delay, missed approaches, diversions",
                    "service: land at the scheduled destination when it is reasonable"],
    "environment": ["12 US-Northeast airports, winter 2025-26", "weather (METAR, TAF, PIREP)",
                    "airway network", "aircraft fuel state", "air traffic / runway conditions"],
    "actuators": ["APPROACH (proceed)", "HOLD 15 min (wait)", "DIVERT to an alternate (reroute)",
                  "briefing text to crew and dispatcher"],
    "sensors": ["METAR observations", "TAF forecasts (incl. amendments)", "pilot reports",
                "fuel gauge / flight plan", "airport & runway database"],
}

ENVIRONMENT_PROPERTIES = {
    "observable": "partially observable - future weather is hidden; reports are noisy and stale",
    "agents": "single agent + nature (modelled as chance, or as an adversary for robustness)",
    "deterministic": "stochastic - weather evolves randomly; approach outcome uncertain",
    "episodic": "sequential - holding now reduces the fuel and options later",
    "static": "dynamic - weather changes while the agent deliberates/holds",
    "discrete": "continuous in reality; discretised into 15-min epochs and 5 categories",
    "known": "partially known - transition/sensor models are learned from data",
}

Action = Tuple[str, Optional[str]]


class Agent:
    name = "agent"

    def act(self, percept, env) -> Action:
        raise NotImplementedError

    def reset(self):
        pass


class SimpleReflexAgent(Agent):
    """if below minimums -> divert; otherwise -> approach.  Never waits."""
    name = "simple reflex"

    def act(self, p, env) -> Action:
        if p.metar is None or bool(p.metar["below_mins"]) or p.missed >= 2:
            return "DIVERT", None
        return "APPROACH", None


def improving_trend(recent: pd.DataFrame) -> bool:
    """True if the latest report's ceiling or visibility is above the lowest value of the earlier reports.

    Measured on ceiling and visibility rather than on the category: while the airport is below minimums the
    category is always the worst one (BLM), so a category trend could never show improvement there.
    Missing ceiling = no ceiling (unlimited), missing visibility = 10 SM."""
    if len(recent) < 2:
        return False
    ceil = recent["ceiling"].fillna(UNLIMITED_CEILING).to_numpy(float)
    vis = recent["vis"].fillna(10.0).to_numpy(float)
    return bool(ceil[-1] > ceil[:-1].min() or vis[-1] > vis[:-1].min())


class ModelBasedReflexAgent(Agent):
    """Internal state: the recent reports.  Holds while below minimums only if the ceiling or visibility
    is improving and fuel allows; otherwise behaves like the reflex agent."""
    name = "model-based reflex"

    def __init__(self):
        self.history = []

    def reset(self):
        self.history = []

    def act(self, p, env) -> Action:
        recent = env.store.metar_window(p.dest, p.time - pd.Timedelta(hours=2), p.time)
        cats = list(recent["category"]) if len(recent) else []
        self.history.append(cats[-1] if cats else 4)
        if p.missed >= 2:
            return "DIVERT", None
        if p.metar is not None and not bool(p.metar["below_mins"]):
            return "APPROACH", None
        if improving_trend(recent) and p.fuel_min >= 30:
            return "HOLD", None
        return "DIVERT", None


class GoalBasedAgent(Agent):
    """Goal: land at the destination.  Holds while the TAF says the destination will be at or
    above minimums before the holding fuel runs out; otherwise diverts."""
    name = "goal-based (TAF)"

    def act(self, p, env) -> Action:
        if p.missed >= 2:
            return "DIVERT", None
        if p.metar is not None and not bool(p.metar["below_mins"]):
            return "APPROACH", None
        for k in range(1, p.fuel_min // 15 + 1):
            cat = env.store.taf_category(p.dest, p.time, p.time + pd.Timedelta(minutes=15 * k))
            if cat is not None and cat <= 3:
                return "HOLD", None
        return "DIVERT", None


class UtilityBasedAgent(Agent):
    """Wraps the FlightDecisionAgent (expected-utility maximisation over a learned model)."""
    name = "utility-based (full agent)"

    def __init__(self, decision_agent, alternate_fuel_min: int = 45):
        self.da = decision_agent
        self.alt_fuel = alternate_fuel_min
        self.reset()

    def reset(self):
        self._prev = None            # (missed approaches, time of the latest report) at the previous decision
        self._miss_report = None     # report under which the last approach was missed

    def act(self, p, env) -> Action:
        from ..agent import FlightSituation
        if self._prev is not None and p.missed > self._prev[0]:
            self._miss_report = self._prev[1]
        self._prev = (p.missed, None if p.metar is None else pd.Timestamp(p.metar["time"]))
        d = self.da.decide(FlightSituation(p.dest, p.time, holding_fuel_min=int(p.fuel_min),
                                           alternate_fuel_min=self.alt_fuel, missed_so_far=p.missed,
                                           last_miss_report=self._miss_report))
        return d.action, d.alternate


@dataclass
class ThresholdParams:
    """Performance element of the learning agent (all probabilities in [0, 1])."""
    approach_min_p: float = 0.5        # approach if P(land now) >= this
    hold_min_p_improve: float = 0.3    # hold if P(at/above minimums within the hold) >= this
    max_hold_min: int = 45             # never plan to hold longer than this

    def as_tuple(self):
        return (round(self.approach_min_p, 2), round(self.hold_min_p_improve, 2), int(self.max_hold_min))


class LearningAgent(Agent):
    """Threshold policy on the HMM/BN probabilities; its parameters are learned by local search."""
    name = "learning (tuned thresholds)"

    def __init__(self, decision_agent, params: Optional[ThresholdParams] = None):
        self.da = decision_agent
        self.params = params or ThresholdParams()
        self._cache: Dict = {}

    def _probabilities(self, p) -> Tuple[float, float]:
        key = (p.dest, p.time)
        if key not in self._cache:
            fc = self.da.hmm.forecast(self.da.store, p.dest, p.time, horizon_steps=8,
                                      durations=getattr(self.da, "durations", "semi-markov"))
            pm = self.da.bn.p_missed_by_category({})
            p_land_now = 1 - float(fc.beliefs[0] @ pm)
            p_ok = [1 - fc.beliefs[k][-1] for k in range(1, 9)]       # P(not BLM) at each step
            self._cache[key] = (p_land_now, p_ok)
        return self._cache[key]

    def act(self, p, env) -> Action:
        prm = self.params
        if p.missed >= 2:
            return "DIVERT", None
        below = p.metar is None or bool(p.metar["below_mins"])
        p_land_now, p_ok = self._probabilities(p)
        if not below and p_land_now >= prm.approach_min_p:
            return "APPROACH", None
        horizon = min(p.fuel_min, prm.max_hold_min) // 15
        if horizon >= 1 and max(p_ok[:horizon]) >= prm.hold_min_p_improve and p.step * 15 < prm.max_hold_min:
            return "HOLD", None
        if not below:
            return "APPROACH", None
        return "DIVERT", None


class RuleBookReflexAgent(Agent):
    """Fair baseline 1: the utility agent's own rule book (the world's minimums, freezing rule, PIREP ban and
    missed-approach fuel),
    and nothing else - approach whenever the rules allow it, otherwise divert at once ("always divert when banned")."""
    name = "rule-book reflex"

    def act(self, p, env) -> Action:
        from ..world import approach_permitted
        if p.missed >= 2:
            return "DIVERT", None
        if approach_permitted(env.store, p.dest, p.time, fuel_min=p.fuel_min):
            return "APPROACH", None
        return "DIVERT", None


class RuleBookGoalAgent(Agent):
    """Fair baseline 2: the same rule book, plus the goal-based agent's look-ahead - while the approach is not
    allowed, hold if the TAF shows the destination at or above CAT I minimums before the holding fuel runs out."""
    name = "rule-book goal-based (TAF)"

    def act(self, p, env) -> Action:
        from ..world import approach_permitted
        if p.missed >= 2:
            return "DIVERT", None
        if approach_permitted(env.store, p.dest, p.time, fuel_min=p.fuel_min):
            return "APPROACH", None
        for k in range(1, p.fuel_min // 15 + 1):
            cat = env.store.taf_category(p.dest, p.time, p.time + pd.Timedelta(minutes=15 * k))
            if cat is not None and cat <= 3:
                return "HOLD", None
        return "DIVERT", None


ALL_BASELINES = [SimpleReflexAgent, ModelBasedReflexAgent, GoalBasedAgent]
FAIR_BASELINES = [RuleBookReflexAgent, RuleBookGoalAgent]
