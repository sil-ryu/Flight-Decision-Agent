"""Week 1 - The task environment, replayed from history.

An agent perceives the environment through sensors and acts through actuators; the
performance measure scores the sequence of environment states it causes.

FlightEnvironment replays the real winter 2025-26: every 15 minutes the agent receives a
percept (latest METAR, TAF, PIREPs, its own fuel and missed-approach count) and chooses
APPROACH / HOLD / DIVERT.  Outcomes are decided by what ACTUALLY happened:
  * an approach is missed if the real METAR at that time is below CAT I minimums, or the
    real crosswind gust exceeds the limit, or freezing rain is falling,
  * a diversion succeeds if the alternate's real weather on arrival is not below minimums.
With FLIGHT_WORLD=realistic, approaches below CAT I minimums or in freezing precipitation succeed when real
flights landed under that report (flight_agent/world.py); the default, strict world is the rule above.
The same CostModel as the agent's utility is the performance measure, so every agent
type (reflex ... utility-based ... learning) is scored on identical terms.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd

from .. import config as C
from ..w10_bayes.flight_bn import CROSSWIND_LIMIT_KT, crosswind_kt
from ..world import approach_allowed_by_weather


@dataclass
class Scenario:
    dest: str
    start: pd.Timestamp
    holding_fuel_min: int = 60
    alternate_fuel_min: int = 45

    def __post_init__(self):
        self.start = pd.Timestamp(self.start)


@dataclass
class Percept:
    time: pd.Timestamp
    dest: str
    fuel_min: int
    missed: int
    metar: Optional[pd.Series]
    step: int


@dataclass
class Episode:
    scenario: Scenario
    actions: List[str] = field(default_factory=list)
    outcome: str = ""
    alternate: Optional[str] = None
    held_min: int = 0
    missed: int = 0
    cost: float = 0.0
    divert_minutes: float = 0.0

    @property
    def landed_at_destination(self) -> bool:
        return self.outcome == "LANDED"


class FlightEnvironment:
    MAX_STEPS = 24

    def __init__(self, store, scenario: Scenario, costs: Optional[C.CostModel] = None,
                 cfg: Optional[C.AgentConfig] = None):
        self.store = store
        self.sc = scenario
        self.costs = costs or C.CostModel()
        self.cfg = cfg or C.AgentConfig()
        self.time = scenario.start
        self.fuel = scenario.holding_fuel_min
        self.episode = Episode(scenario)
        self.done = False

    # ------------------------------------------------------------------ sensors
    def percept(self) -> Percept:
        return Percept(self.time, self.sc.dest, self.fuel, self.episode.missed,
                       self.store.latest_metar(self.sc.dest, self.time), len(self.episode.actions))

    # ------------------------------------------------------------------ actuators
    def execute(self, action: str, alternate: Optional[str] = None) -> None:
        if self.done:
            return
        ep = self.episode
        ep.actions.append(action)
        step = self.cfg.hold_step_min
        if action == "APPROACH":
            if self._approach_succeeds(self.sc.dest, self.time):
                self._finish("LANDED")
                return
            ep.missed += 1
            self._advance(step)
            if self.fuel < 0:
                self._finish("EMERGENCY")
        elif action == "HOLD":
            self._advance(step)
            if self.fuel < 0:
                self._finish("EMERGENCY")
        elif action == "DIVERT":
            alt = alternate or self._nearest_usable()
            ep.alternate = alt
            ep.divert_minutes = self.store.distance_nm(self.sc.dest, alt) / self.cfg.cruise_speed_kt * 60
            if self.fuel < 0:
                self._finish("EMERGENCY")
                return
            arrival = self.time + pd.Timedelta(minutes=ep.divert_minutes)
            self._finish("DIVERTED" if self._approach_succeeds(alt, arrival) else "DIVERTED2")
        else:
            raise ValueError(action)
        if not self.done and len(ep.actions) >= self.MAX_STEPS:
            self._finish("EMERGENCY")

    def _advance(self, minutes: int) -> None:
        self.time += pd.Timedelta(minutes=minutes)
        self.fuel -= minutes
        self.episode.held_min += minutes

    def _approach_succeeds(self, station: str, t) -> bool:
        m = self.store.latest_metar(station, t, max_age_min=90)
        if not approach_allowed_by_weather(station, m):        # strict or realistic world (flight_agent/world.py)
            return False
        headings = self.store.airports.loc[station, "rwy_headings"]
        return crosswind_kt(m["drct"], m["gust_kt"], headings) < CROSSWIND_LIMIT_KT + 10

    def _nearest_usable(self) -> str:
        best = None
        for st in sorted(C.STATIONS, key=lambda s: self.store.distance_nm(self.sc.dest, s)):
            if st == self.sc.dest:
                continue
            m = self.store.latest_metar(st, self.time)
            if m is not None and bool(m["alt_mins_ok"]):
                return st
            best = best or st
        return best

    # ------------------------------------------------------------------ performance measure
    def _finish(self, outcome: str) -> None:
        ep, c = self.episode, self.costs
        ep.outcome = outcome
        self.done = True
        total = (c.airborne_per_min + c.delay_per_min) * ep.held_min + c.missed_approach * ep.missed
        if outcome in ("DIVERTED", "DIVERTED2", "EMERGENCY"):
            total += c.airborne_per_min * ep.divert_minutes + c.diversion_fixed
        if outcome == "DIVERTED2":
            total += c.second_diversion
        if outcome == "EMERGENCY":
            total += c.emergency
        ep.cost = total

    def run(self, agent) -> Episode:
        while not self.done:
            action, alt = agent.act(self.percept(), self)
            self.execute(action, alt)
        return self.episode
