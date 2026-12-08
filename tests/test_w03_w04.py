"""Week 3 (beyond classical search) and Week 4 (games)."""
import random

import numpy as np

from flight_agent.config import CostModel
from flight_agent.planning.flight_model import FlightDecisionModel, FState
from flight_agent.w03_beyond.and_or import ErraticVacuum, FlightContingencyProblem, and_or_search
from flight_agent.w03_beyond.belief import observe, predict
from flight_agent.w03_beyond.local_search import (genetic_algorithm, hill_climbing, local_beam_search,
                                                  queens_conflicts, queens_neighbours,
                                                  random_restart_hill_climbing, simulated_annealing)
from flight_agent.w03_beyond.lrta import LRTAStarAgent, run_lrta
from flight_agent.w03_beyond.mcts import uct_search
from flight_agent.w04_games.games import (FlightGame, TreeGame, alphabeta_search, expectiminimax,
                                          minimax_search)
from flight_agent.w12_decisions.utility import risk_neutral


def q_value(b):
    return -queens_conflicts(b)


def rand_board(rng):
    return tuple(rng.randrange(8) for _ in range(8))


def test_hill_climbing_can_get_stuck_but_restarts_solve_8_queens():
    r = random_restart_hill_climbing(rand_board, queens_neighbours, q_value, restarts=40, seed=3)
    assert r.value == 0


def test_simulated_annealing_improves_8_queens():
    start = (0,) * 8
    r = simulated_annealing(start, lambda b, rng: rng.choice(queens_neighbours(b)), q_value, seed=1)
    assert r.value > q_value(start) and r.value >= -2


def test_local_beam_and_ga_improve():
    rng = random.Random(0)
    beam = local_beam_search(3, rand_board, queens_neighbours, q_value, seed=2)
    ga = genetic_algorithm(rand_board, q_value, lambda i, r: r.randrange(8), pop_size=60, generations=80, seed=2)
    avg_random = np.mean([q_value(rand_board(rng)) for _ in range(50)])
    assert beam.value > avg_random and ga.value > avg_random


def test_and_or_vacuum_plan_covers_every_outcome():
    prob = ErraticVacuum(("A", True, True))
    plan = and_or_search(prob)
    assert plan is not None and plan[0] == "Suck"

    def execute(state, plan):          # every branch must reach a goal
        if plan == []:
            return prob.is_goal(state)
        action, branches = plan
        return all(execute(s, branches[s]) for s in prob.results(state, action))
    assert execute(prob.initial, plan)


def test_belief_state_widens_then_narrows():
    b = predict({0}, lambda s: [s, s + 1])
    assert b == {0, 1}
    assert observe(b, lambda s: s == 1) == {1}


def test_lrta_reaches_goal_and_learns():
    graph = {"A": ["B"], "B": ["A", "C"], "C": ["B", "D"], "D": []}
    agent = LRTAStarAgent(lambda s: graph[s], lambda s: s == "D", lambda s: 0.0, lambda a, b: 1.0)
    out = run_lrta(agent, "A", true_cost=lambda a, b: 5.0 if (a, b) == ("B", "C") else 1.0)
    assert out["reached_goal"] and out["path"][-1] == "D"
    assert out["H"]["A"] > 0                       # estimates were raised from the optimistic 0


LECTURE_TREE = ("MAX", {"B": ("MIN", {"b1": 3, "b2": 12, "b3": 8}),
                        "C": ("MIN", {"c1": 2, "c2": 4, "c3": 6}),
                        "D": ("MIN", {"d1": 14, "d2": 5, "d3": 2})})


def test_minimax_lecture_tree_value_3():
    v, m = minimax_search(TreeGame(), LECTURE_TREE)
    assert v == 3 and m == "B"


def test_alphabeta_same_answer_fewer_nodes():
    s1, s2 = {}, {}
    v1, _ = minimax_search(TreeGame(), LECTURE_TREE, s1)
    v2, m2 = alphabeta_search(TreeGame(), LECTURE_TREE, s2)
    assert v1 == v2 == 3 and m2 == "B"
    assert s2["nodes"] < s1["nodes"] and s2["pruned"] == 2     # C's 4 and 6 are pruned


def test_expectiminimax_chance_node():
    tree = ("MAX", {"safe": ("CHANCE", [(1.0, 5)]),
                    "risky": ("CHANCE", [(0.5, 12), (0.5, 0)])})
    v, m = expectiminimax(TreeGame(), tree)
    assert v == 6 and m == "risky"


def small_model(p_land_lifr=0.3, fuel=45):
    T = np.array([[0.9, 0.1, 0, 0, 0], [0.1, 0.8, 0.1, 0, 0], [0, 0.1, 0.8, 0.1, 0],
                  [0, 0, 0.2, 0.7, 0.1], [0, 0, 0, 0.3, 0.7]])
    p_land = np.tile(np.array([0.99, 0.98, 0.95, p_land_lifr, 0.02]), (10, 1))
    return FlightDecisionModel([T], p_land, np.array([0, 0, 0, 0, 1.0]), fuel, 30.0, 0.9,
                               CostModel(), risk_neutral())


def test_expectimax_holds_with_fuel_and_diverts_without():
    m = small_model(fuel=60)
    assert m.best_action(FState(0, 4, 0, 60)) == "HOLD"
    m2 = small_model(fuel=0)
    assert m2.best_action(FState(0, 4, 0, 0)) == "DIVERT"


def test_flight_game_minimax_is_more_pessimistic_than_expectimax():
    m = small_model(fuel=60)
    root = FState(0, 4, 0, 60)
    v_exp, _ = expectiminimax(FlightGame(m, adversarial=False), ("AGENT", root))
    v_min, _ = alphabeta_search(FlightGame(m, adversarial=True, eps=0.05), ("AGENT", root))
    assert abs(v_exp - m.value(root)) < 1e-6
    assert v_min <= v_exp


def test_mcts_agrees_with_expectimax_on_clear_case():
    m = small_model(fuel=0)
    res = uct_search(m, FState(0, 4, 0, 0), iterations=600)
    assert res["action"] == m.best_action(FState(0, 4, 0, 0)) == "DIVERT"


def test_and_or_flight_plan_is_safe():
    m = small_model(fuel=45)
    plan = and_or_search(FlightContingencyProblem(m, FState(0, 4, 0, 45)), acyclic=True)
    assert plan is not None


def test_learned_eval_fn_reduces_to_hand_eval_with_one_hot_weights():
    from flight_agent.w04_games.games import FLIGHT_FEATURES, flight_eval_fn, learned_flight_eval_fn
    m = small_model(fuel=45)
    w = [1.0 if f == "u_divert_now" else 0.0 for f in FLIGHT_FEATURES]
    s = ("AGENT", FState(0, 4, 0, 45))
    assert abs(learned_flight_eval_fn(m, w)(s) - flight_eval_fn(m)(s)) < 1e-12
