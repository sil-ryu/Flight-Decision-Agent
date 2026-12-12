"""Week 11 (temporal models) and Week 12 (decisions) - lecture numbers reproduced."""
import numpy as np

from flight_agent.w10_bayes.bayesnet import BOOL, BayesNode, BayesNet
from flight_agent.w11_temporal.flight_hmm import CategoryForecast
from flight_agent.w11_temporal.hmm import HMM
from flight_agent.w11_temporal.kalman import kalman_trend
from flight_agent.w11_temporal.particle import particle_filter
from flight_agent.w12_decisions.decision_network import (DecisionNetwork, decision_root,
                                                         myopic_information_gathering,
                                                         sensitivity_threshold)
from flight_agent.w12_decisions.utility import (additive_value, certainty_equivalent, expected_utility,
                                                find_preference_cycle, optimizers_curse_demo,
                                                prune_dominated, risk_neutral, risk_premium,
                                                shrink_estimate, sqrt_wealth,
                                                stochastically_dominates_cost)

# state 0 = rain, 1 = dry
UMBRELLA = HMM(np.array([[0.7, 0.3], [0.3, 0.7]]), np.array([0.5, 0.5]))
U_YES, U_NO = np.array([0.9, 0.2]), np.array([0.1, 0.8])


def test_umbrella_filtering_818_and_883():
    f = UMBRELLA.forward([U_YES, U_YES])
    assert abs(f[0][0] - 0.818) < 1e-3 and abs(f[1][0] - 0.883) < 1e-3


def test_umbrella_smoothing_day1_883():
    s = UMBRELLA.smooth([U_YES, U_YES])
    assert abs(s[0][0] - 0.883) < 1e-3


def test_prediction_converges_to_stationary():
    f = UMBRELLA.forward([U_YES])[-1]
    assert np.allclose(UMBRELLA.predict(f, 50), [0.5, 0.5], atol=1e-6)


def test_exit_problem_dry_day_three_reverses_answer():
    f = UMBRELLA.forward([U_YES, U_YES, U_NO])
    assert f[2][0] < 0.5 < f[1][0]


def test_viterbi_umbrella_sequence():
    path, _ = UMBRELLA.viterbi([U_YES, U_YES, U_NO, U_YES, U_YES])
    assert path == [0, 0, 1, 0, 0]


def test_particle_filter_approximates_exact():
    ev = [U_YES, U_YES, U_NO, U_YES]
    pf = particle_filter(UMBRELLA, ev, n=20_000, seed=0)
    assert np.allclose(pf, UMBRELLA.forward(ev), atol=0.02)


def test_conditioned_transitions_are_stochastic():
    for M in UMBRELLA.conditioned_transitions([U_YES, None, U_NO]):
        assert np.allclose(M.sum(axis=1), 1)


def test_meets_minimums_at_any_future_checkpoint():
    transition = np.eye(5)
    transition[4, [3, 4]] = [0.25, 0.75]
    transition[3, [3, 4]] = [0.0, 1.0]
    current = np.array([[0.0, 0.0, 0.0, 0.0, 1.0]])
    forecast = CategoryForecast("KBOS", None, [], current[0], current, current,
                                [transition, transition], [], [], joint_beliefs=current)

    assert forecast.p_meets_minimums_within(0) == 0.0
    assert forecast.p_meets_minimums_within(1) == 0.25
    assert forecast.p_meets_minimums_within(2) == 1 - 0.75 ** 2


def test_kalman_tracks_trend_and_flags_fault():
    z = [0.0, 0.1, 0.2, 0.3, 0.4, 3.0, 0.6, 0.7]          # one wild reading
    r = kalman_trend(z, [1.0] * len(z), r=0.01)
    assert 5 in r.faults and 0.05 < r.slope[-1] < 0.2


# --------------------------------------------------------------------------- Week 12
def fair_dn(with_report=False):
    T, F = True, False
    bn = BayesNet([decision_root("Venue", ("courtyard", "hall")),
                   BayesNode("Rain", (), BOOL, {(): {T: 0.4, F: 0.6}})])
    if with_report:     # P(warning)=0.5, P(rain|warning)=0.7, P(rain|clear)=0.1
        bn.add(BayesNode("Report", ("Rain",), ("warning", "clear"),
                         {(T,): {"warning": 0.875, "clear": 0.125}, (F,): {"warning": 0.25, "clear": 0.75}}))
    util = {("courtyard", False): 100, ("courtyard", True): 0, ("hall", False): 65, ("hall", True): 65}
    return DecisionNetwork(bn, "Venue", ("courtyard", "hall"), ("Venue", "Rain"),
                           lambda Venue, Rain: util[(Venue, Rain)])


def test_fair_expected_utility_and_meu():
    best, eus = fair_dn().best_action()
    assert abs(eus["courtyard"] - 60) < 1e-9 and abs(eus["hall"] - 65) < 1e-9 and best == "hall"


def test_threshold_035():
    thr = sensitivity_threshold(lambda p: 100 * (1 - p), lambda p: 65, 0, 1)
    assert abs(thr - 0.35) < 1e-4


def test_vpi_perfect_21_and_noisy_forecast_12_5():
    assert abs(fair_dn().vpi("Rain") - 21) < 1e-9
    dn = fair_dn(with_report=True)
    assert abs(dn.vpi("Report") - 12.5) < 1e-9
    assert dn.policy_given("Report") == {"warning": "hall", "clear": "courtyard"}


def test_myopic_information_gathering_ratio():
    choice = myopic_information_gathering([("forecast", 12.5, 8.0), ("survey", 3.0, 5.0)])
    assert choice[0] == "forecast" and abs(choice[1] / choice[2] - 1.5625) < 1e-9
    assert myopic_information_gathering([("survey", 3.0, 5.0)]) is None


def test_certainty_equivalent_49_and_risk_premium_9():
    lottery = [(0.5, 16), (0.5, 100)]
    assert abs(certainty_equivalent(lottery, sqrt_wealth()) - 49) < 1e-9
    assert abs(risk_premium(lottery, sqrt_wealth()) - 9) < 1e-9


def test_game_show_eu():
    from flight_agent.w12_decisions.utility import UtilityFunction
    U = UtilityFunction("table", {0: 5, 1: 8, 2.5: 9}.get, None)
    assert expected_utility([(0.5, 0), (0.5, 2.5)], U) == 7 < U(1)


def test_optimizers_curse_75():
    r = optimizers_curse_demo()
    assert abs(r["mean_selected_estimate"] - 75) < 0.2 and abs(r["mean_estimate"] - 70) < 0.2
    assert shrink_estimate(80, 100, 70, 100) == 75


def test_dominance():
    sites = {"A": {"cost": 90, "trip": 25}, "B": {"cost": 100, "trip": 30}}
    kept, removed = prune_dominated(sites, lower_is_better=["cost", "trip"])
    assert kept == ["A"] and removed == {"B": "A"}
    assert stochastically_dominates_cost([(0.5, 2), (0.5, 4)], [(0.5, 3), (0.5, 5)])
    assert not stochastically_dominates_cost([(0.5, 3), (0.5, 5)], [(0.5, 2), (0.5, 4)])


def test_additive_value_74_vs_72():
    w = {"access": 0.6, "afford": 0.4}
    assert additive_value({"access": 90, "afford": 50}, w) == 74
    assert additive_value({"access": 60, "afford": 90}, w) == 72


def test_money_pump_cycle_detected():
    assert find_preference_cycle({"A": ["C"], "C": ["B"], "B": ["A"]})
    assert not find_preference_cycle({"A": ["B"], "B": ["C"], "C": []})


def test_exit_problem_site_survey_value_60():
    T, F = True, False
    bn = BayesNet([decision_root("Buy", ("site1", "site2", "none")),
                   BayesNode("ResourceAt1", (), BOOL, {(): {T: 0.5, F: 0.5}})])
    payoff = lambda Buy, ResourceAt1: {"none": 0, "site1": 60 if ResourceAt1 else -60,
                                       "site2": -60 if ResourceAt1 else 60}[Buy]
    dn = DecisionNetwork(bn, "Buy", ("site1", "site2", "none"), ("Buy", "ResourceAt1"), payoff)
    assert dn.best_action()[1]["none"] == 0 and abs(dn.vpi("ResourceAt1") - 60) < 1e-9


# --------------------------------------------------------------------------- Week 11: semi-Markov durations
from flight_agent.planning.flight_model import FlightDecisionModel, FState      # noqa: E402
from flight_agent.w11_temporal.flight_hmm import (D_MAX, DWELL_BUCKETS, N, count_dwell_hazard,  # noqa: E402
                                                  expand_transitions, project)

K = D_MAX + 1
T5 = np.full((N, N), 0.05) + np.eye(N) * 0.75          # rows: 0.8 stay, 0.05 to each other category


def test_dwell_hazard_ignores_left_censored_runs():
    # first run (unknown start) is ignored; then cat 4 lasts 2 steps, cat 3 then lasts 1 step
    seq = np.array([2, 2, 2, 4, 4, 4, 3, 3, 2], dtype=float)
    _, total = count_dwell_hazard([seq], T5, prior_weight=0)
    hz, _ = count_dwell_hazard([seq], T5, prior_weight=0)
    assert total[2].sum() == 0                          # censored run of category 2 not counted
    assert total[4, 0] == 3 and abs(hz[4, 0] - 1 / 3) < 1e-9
    assert total[3, 0] == 2 and abs(hz[3, 0] - 0.5) < 1e-9


def test_augmented_chain_with_constant_hazard_is_the_markov_chain():
    hazard = np.tile((1 - np.diag(T5))[:, None], (1, len(DWELL_BUCKETS)))
    M = expand_transitions(T5, hazard)
    assert np.allclose(M.sum(axis=1), 1)
    for c in range(N):
        for d in (0, 5, D_MAX):
            e = np.zeros(N * K)
            e[c * K + d] = 1
            assert np.allclose(project(e @ M, K), T5[c])  # any dwell -> the Markov row


def test_decreasing_hazard_makes_old_fog_persist():
    hazard = np.tile((1 - np.diag(T5))[:, None], (1, len(DWELL_BUCKETS)))
    hazard[4] = [0.4, 0.2, 0.1, 0.03]                   # BLM: fresh spells end fast, old ones linger
    M = expand_transitions(T5, hazard)
    fresh, old = np.zeros(N * K), np.zeros(N * K)
    fresh[4 * K], old[4 * K + D_MAX] = 1, 1
    assert project(fresh @ M, K)[4] < 0.61 < 0.96 < project(old @ M, K)[4]


def _semi_model(dwell, fuel=45, constant=False):
    hazard = np.tile((1 - np.diag(T5))[:, None], (1, len(DWELL_BUCKETS)))
    if not constant:
        hazard[4] = [0.4, 0.2, 0.1, 0.03]
    M = expand_transitions(T5, hazard)
    b0 = np.zeros(N * K)
    b0[4 * K + dwell] = 1
    p_land = np.tile([0.97, 0.95, 0.9, 0.85, 0.02], (8, 1))
    return FlightDecisionModel([M], p_land, b0, fuel0=fuel, divert_minutes=30, p_alt=0.95, n_dwell=K)


def test_planner_holds_for_fresh_fog_and_diverts_from_old_fog():
    assert _semi_model(0).best_action(FState(0, 4, 0, 45, dwell=0)) == "HOLD"
    assert _semi_model(D_MAX).best_action(FState(0, 4, 0, 45, dwell=D_MAX)) == "DIVERT"


def test_semi_markov_planner_with_constant_hazard_matches_markov_planner():
    semi = _semi_model(D_MAX, constant=True).root_q()
    b0 = np.zeros(N)
    b0[4] = 1
    markov = FlightDecisionModel([T5], np.tile([0.97, 0.95, 0.9, 0.85, 0.02], (8, 1)), b0, fuel0=45,
                                 divert_minutes=30, p_alt=0.95).root_q()
    assert all(abs(semi[a] - markov[a]) < 1e-6 for a in markov)


def test_freezing_persistence_is_a_learned_survival_curve():
    from flight_agent.data.store import WeatherStore
    from flight_agent.w11_temporal.freezing import FreezingPersistence
    store = WeatherStore.load()
    fp = FreezingPersistence.fit(store)
    s = fp.survival
    assert fp.n_reports > 100 and (s[:, 0] == 1).all()
    assert (np.diff(s, axis=1) <= 1e-12).all() and ((s >= 0) & (s <= 1)).all()
    assert s[2, 4] > 0.5                                  # a 2-4 h old spell usually outlasts the next hour
    assert np.allclose(FreezingPersistence.from_dict(fp.to_dict()).survival, s, atol=1e-4)
    # KBDL 2026-01-07: freezing drizzle in progress at decision time
    assert fp.current_age_min(store, "KBDL", "2026-01-07 06:52") is not None
    assert fp.current_age_min(store, "KBOS", "2026-01-15 12:00") is None


def test_freezing_rain_makes_holding_unattractive():
    from flight_agent.agent import FlightDecisionAgent, FlightSituation
    from flight_agent.data.store import WeatherStore
    agent = FlightDecisionAgent(WeatherStore.load())
    d = agent.decide(FlightSituation("KBDL", "2026-01-07 06:52", holding_fuel_min=90))
    assert "freezing_precip" in d.details and not d.permitted["APPROACH"]
    assert d.action == "DIVERT"                           # held into hours of freezing drizzle before


# ---------------------------------------------------------------- W12: waiting for the next weather update
def _update_case(belief, p_alt=0.9, fuel=60):
    from flight_agent.config import CostModel
    from flight_agent.w12_decisions.update_value import analyse_update
    from flight_agent.w12_decisions.utility import exponential
    stay = np.eye(5)
    lift = np.zeros((5, 5)); lift[:, 2] = 0.5; lift[:, 4] = 0.5          # update: IFR or BLM, 50/50
    p_land = np.array([0.99, 0.98, 0.95, 0.9, 0.02])
    costs = CostModel()
    return analyse_update(np.asarray(belief, float), np.array([1.0]), [lift if belief[4] else stay],
                          p_land, [p_land], p_alt, 40.0, costs, exponential(costs.risk_tolerance),
                          approach_allowed=not belief[4], fuel_min=fuel)


def test_update_vpi_is_zero_when_nothing_is_uncertain():
    r = _update_case([1, 0, 0, 0, 0])           # VFR now and in the update: the decision cannot change
    assert abs(r["vpi_usd"]) < 1e-6 and r["choice"] == "PROCEED"


def test_update_vpi_positive_and_waiting_pays_when_a_coin_flip_decides():
    r = _update_case([0, 0, 0, 0, 1])           # below minimums now; 50/50 the update allows an approach
    assert r["vpi_usd"] > 0
    assert r["decision_given_update_now"]["BLM"] == "REROUTE"
    assert r["decision_given_update_now"]["IFR"] == "WAIT"
    assert r["choice"] in ("WAIT", "WAIT_FOR_UPDATE")
    assert r["net_value_of_waiting_usd"] is not None


def test_update_not_possible_without_fuel():
    r = _update_case([0, 0, 0, 0, 1], fuel=5)
    assert r["choice"] == "REROUTE" and r["wait_for_update_ce_cost"] is None


def test_wait_distribution_is_a_distribution_and_ends_at_the_routine_report():
    from flight_agent.w12_decisions.update_value import minutes_to_routine, wait_distribution
    gaps = np.r_[np.full(50, 10.0), np.full(50, 40.0)]
    q = wait_distribution(gaps, elapsed_min=5, routine_wait_min=50)
    assert len(q) == 4 and abs(q.sum() - 1) < 1e-9 and q[0] > 0.4
    assert wait_distribution(np.array([]), 5, 50)[-1] == 1.0
    import pandas as pd
    assert minutes_to_routine(pd.Timestamp("2026-01-01 10:52"), 54) == 2
    assert minutes_to_routine(pd.Timestamp("2026-01-01 10:55"), 54) == 59
