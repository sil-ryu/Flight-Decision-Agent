"""Week 1 (agents) and Week 2 (search) - textbook examples + the airspace problem."""
import math

import pytest

from flight_agent.w01_agents.agents import ENVIRONMENT_PROPERTIES, PEAS
from flight_agent.w02_search.airspace import Airspace, DiversionProblem, plan_diversion
from flight_agent.w02_search.algorithms import (GraphProblem, astar_search, breadth_first_search,
                                                check_admissible, check_consistent,
                                                depth_first_search, greedy_best_first_search,
                                                iterative_deepening_search, uniform_cost_search)

ROMANIA = {
    "Arad": {"Zerind": 75, "Sibiu": 140, "Timisoara": 118},
    "Zerind": {"Arad": 75, "Oradea": 71},
    "Oradea": {"Zerind": 71, "Sibiu": 151},
    "Sibiu": {"Arad": 140, "Oradea": 151, "Fagaras": 99, "Rimnicu": 80},
    "Timisoara": {"Arad": 118, "Lugoj": 111},
    "Lugoj": {"Timisoara": 111, "Mehadia": 70},
    "Mehadia": {"Lugoj": 70, "Drobeta": 75},
    "Drobeta": {"Mehadia": 75, "Craiova": 120},
    "Craiova": {"Drobeta": 120, "Rimnicu": 146, "Pitesti": 138},
    "Rimnicu": {"Sibiu": 80, "Craiova": 146, "Pitesti": 97},
    "Fagaras": {"Sibiu": 99, "Bucharest": 211},
    "Pitesti": {"Rimnicu": 97, "Craiova": 138, "Bucharest": 101},
    "Bucharest": {"Fagaras": 211, "Pitesti": 101},
}
SLD = {"Arad": 366, "Bucharest": 0, "Craiova": 160, "Drobeta": 242, "Fagaras": 176, "Lugoj": 244,
       "Mehadia": 241, "Oradea": 380, "Pitesti": 100, "Rimnicu": 193, "Sibiu": 253, "Timisoara": 329,
       "Zerind": 374}


def romania():
    return GraphProblem("Arad", "Bucharest", ROMANIA, heuristic=SLD.get)


def test_peas_and_environment_are_complete():
    assert set(PEAS) == {"agent", "performance", "environment", "actuators", "sensors"}
    assert "partially observable" in ENVIRONMENT_PROPERTIES["observable"]
    assert "sequential" in ENVIRONMENT_PROPERTIES["episodic"]


def test_astar_and_ucs_find_optimal_418():
    for algo in (astar_search, uniform_cost_search):
        r = algo(romania())
        assert r.cost == 418
        assert r.path == ["Arad", "Sibiu", "Rimnicu", "Pitesti", "Bucharest"]


def test_greedy_finds_the_attractive_but_costlier_route():
    r = greedy_best_first_search(romania())
    assert r.path == ["Arad", "Sibiu", "Fagaras", "Bucharest"] and r.cost == 450


def test_bfs_minimises_edges_not_cost():
    r = breadth_first_search(romania())
    assert len(r.path) == 4 and r.cost == 450


def test_dfs_and_ids_find_a_path():
    assert depth_first_search(romania()).found
    r = iterative_deepening_search(romania())
    assert r.found and len(r.path) == 4


def test_astar_expands_fewer_nodes_than_ucs():
    assert astar_search(romania()).expanded < uniform_cost_search(romania()).expanded


def test_sld_is_admissible_and_consistent():
    p = romania()
    true_cost = {s: GraphProblem(s, "Bucharest", ROMANIA).__class__ for s in ROMANIA}
    costs = {s: uniform_cost_search(GraphProblem(s, "Bucharest", ROMANIA)).cost for s in ROMANIA}
    assert check_admissible(p, costs.get) == []
    assert check_consistent(p) == []


COORDS = {"KBOS": (42.36, -71.01), "KPVD": (41.72, -71.43), "KBDL": (41.94, -72.68),
          "KJFK": (40.64, -73.78), "KALB": (42.75, -73.80), "KORH": (42.27, -71.88)}


def test_diversion_astar_matches_ucs_and_heuristic_is_consistent():
    air = Airspace(COORDS, 300, 150)
    risk = {"KPVD": 30.0, "KBDL": 2.0, "KJFK": 1.0}
    prob = DiversionProblem(air, "KBOS", risk)
    assert check_consistent(prob) == []
    a = plan_diversion(air, "KBOS", risk, "A*")
    u = plan_diversion(air, "KBOS", risk, "UCS")
    assert math.isclose(a.minutes, u.minutes)
    assert a.alternate == "KBDL"          # PVD is closer but its landing risk is high


def test_pirep_hazard_penalty_raises_leg_cost():
    import pandas as pd
    air = Airspace(COORDS, 300, 150)
    base = air.legs()["KBOS"]["KPVD"]
    pireps = pd.DataFrame({"lat": [42.04], "lon": [-71.22], "icing": [3.0], "turb": [0.0],
                           "llws": [False], "source_id": ["PIREP:test"]})
    air.add_pirep_hazards(pireps)
    assert air.legs()["KBOS"]["KPVD"] > base


def test_dfs_gives_up_after_its_expansion_budget():
    from flight_agent.w02_search.algorithms import depth_first_search
    # complete graph without a goal: tree-search DFS would enumerate every simple path
    g = {i: {j: 1.0 for j in range(9) if j != i} for i in range(9)}
    r = depth_first_search(GraphProblem(0, {"none"}, g), max_expansions=500)
    assert not r.found and r.expanded == 500


def test_model_based_reflex_trend_sees_improvement_below_minimums():
    """Below minimums the category is always BLM, so the trend must come from ceiling and visibility."""
    import numpy as np
    import pandas as pd
    from flight_agent.w01_agents.agents import improving_trend
    blm = lambda ceil, vis: {"category": 4, "ceiling": ceil, "vis": vis}
    improving = pd.DataFrame([blm(100, 0.25), blm(100, 0.25), blm(100, 0.4)])
    assert improving_trend(improving)
    worsening = pd.DataFrame([blm(200, 0.4), blm(100, 0.25)])
    assert not improving_trend(worsening)
    steady = pd.DataFrame([blm(100, 0.25), blm(100, 0.25)])
    assert not improving_trend(steady)
    assert not improving_trend(pd.DataFrame([blm(100, 0.25)]))      # one report is no trend
    lifted = pd.DataFrame([blm(100, 0.25), blm(np.nan, 0.25)])       # ceiling gone = unlimited
    assert improving_trend(lifted)
