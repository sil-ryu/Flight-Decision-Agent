"""Week 2 applied: the diversion route as a search problem.

* States: airports of the network (+ a virtual node LANDED that is the goal).
* Actions: fly an airway leg to a neighbouring airport (legs <= max_leg_nm), or, at a
  suitable alternate, land (edge to LANDED).
* Action cost (minutes): leg distance / cruise speed + hazard penalty from PIREPs
  near the leg (icing, turbulence, wind shear) + at the landing edge the expected
  extra minutes caused by the alternate's weather risk.
* Heuristic: great-circle distance to the nearest suitable alternate / cruise speed.
  Every leg costs at least its great-circle time and great-circle distance obeys the
  triangle inequality, so h is admissible *and* consistent -> A* is optimal.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

import numpy as np

from ..data.weather import haversine_nm
from .algorithms import ALGORITHMS, GraphProblem, SearchResult, astar_search

LANDED = "LANDED"


@dataclass
class Airspace:
    coords: Dict[str, tuple]                     # icao -> (lat, lon)
    speed_kt: float = 300.0
    max_leg_nm: float = 150.0
    leg_penalty_min: Dict[tuple, float] = field(default_factory=dict)
    leg_penalty_why: Dict[tuple, List[str]] = field(default_factory=dict)

    def dist(self, a, b) -> float:
        return haversine_nm(*self.coords[a], *self.coords[b])

    def minutes(self, a, b) -> float:
        return self.dist(a, b) / self.speed_kt * 60.0

    def legs(self) -> Dict[str, Dict[str, float]]:
        g: Dict[str, Dict[str, float]] = {a: {} for a in self.coords}
        for a in self.coords:
            for b in self.coords:
                if a != b and self.dist(a, b) <= self.max_leg_nm:
                    g[a][b] = self.minutes(a, b) + self.leg_penalty_min.get(tuple(sorted((a, b))), 0.0)
        return g

    def add_pirep_hazards(self, pireps, window_label: str = "") -> None:
        """Penalise legs whose midpoint is within 40 nm of a moderate+ icing / turbulence
        or wind-shear PIREP.  Penalty grows with severity (minutes of re-routing/altitude change)."""
        if pireps is None or len(pireps) == 0:
            return
        lat = pireps["lat"].values
        lon = pireps["lon"].values
        sev = np.nanmax(np.vstack([pireps["icing"].fillna(0).values,
                                   pireps["turb"].fillna(0).values,
                                   pireps["llws"].astype(float).values * 2]), axis=0)
        ids = pireps["source_id"].values
        names = list(self.coords)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if self.dist(a, b) > self.max_leg_nm:
                    continue
                mlat = (self.coords[a][0] + self.coords[b][0]) / 2
                mlon = (self.coords[a][1] + self.coords[b][1]) / 2
                d = np.array([haversine_nm(mlat, mlon, x, y) for x, y in zip(lat, lon)])
                mask = (d <= 40) & (sev >= 2)
                if mask.any():
                    key = tuple(sorted((a, b)))
                    self.leg_penalty_min[key] = float(4.0 * sev[mask].max() + 1.0 * mask.sum())
                    self.leg_penalty_why[key] = list(ids[mask][:5])


class DiversionProblem(GraphProblem):
    def __init__(self, airspace: Airspace, origin: str, landing_risk_min: Dict[str, float]):
        graph = airspace.legs()
        for alt, risk in landing_risk_min.items():
            if alt != origin:
                graph[alt][LANDED] = float(risk)
        graph[LANDED] = {}
        self.alternates = {a for a in landing_risk_min if a != origin}
        self.airspace = airspace
        super().__init__(origin, {LANDED}, graph, heuristic=self._heuristic)

    def _heuristic(self, s) -> float:
        if s == LANDED or not self.alternates:
            return 0.0
        return min(self.airspace.minutes(s, a) if s != a else 0.0 for a in self.alternates)


@dataclass
class Route:
    alternate: Optional[str]
    path: List[str]
    minutes: float               # total incl. landing-risk minutes
    flight_minutes: float        # airborne time only
    expanded: int
    algorithm: str

    def describe(self) -> str:
        if not self.alternate:
            return "no reachable suitable alternate"
        legs = " -> ".join(self.path)
        return f"{legs} ({self.flight_minutes:.0f} min flight, cost {self.minutes:.0f} min)"


DFS_BUDGET = 50_000          # expansions before depth-first search gives up


def plan_diversion(airspace: Airspace, origin: str, landing_risk_min: Dict[str, float],
                   algorithm: str = "A*", dfs_budget: int = DFS_BUDGET) -> Route:
    problem = DiversionProblem(airspace, origin, landing_risk_min)
    if algorithm == "A*":
        result: SearchResult = astar_search(problem)
    elif algorithm == "DFS":
        result = ALGORITHMS["DFS"](problem, max_expansions=dfs_budget)
    else:
        result = ALGORITHMS[algorithm](problem)
    if not result.found:
        return Route(None, [], float("inf"), float("inf"), result.expanded, result.algorithm)
    path = [s for s in result.path if s != LANDED]
    flight = sum(airspace.minutes(a, b) for a, b in zip(path, path[1:]))
    flight += sum(airspace.leg_penalty_min.get(tuple(sorted((a, b))), 0.0) for a, b in zip(path, path[1:]))
    return Route(path[-1], path, result.cost, flight, result.expanded, result.algorithm)


def compare_algorithms(airspace: Airspace, origin: str, landing_risk_min: Dict[str, float],
                       algorithms: Iterable[str] = ("BFS", "DFS", "IDS", "UCS", "Greedy", "A*")):
    """Week-2 comparison table: cost found and nodes expanded per frontier rule."""
    rows = []
    for name in algorithms:
        r = plan_diversion(airspace, origin, landing_risk_min, name)
        rows.append({"algorithm": name, "alternate": r.alternate, "path": " -> ".join(r.path),
                     "cost_min": round(r.minutes, 1), "expanded": r.expanded})
    return rows
