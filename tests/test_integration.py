"""End-to-end checks on the real dataset (uses the cached store / models)."""
import numpy as np
import pandas as pd
import pytest

from flight_agent import config as C
from flight_agent.agent import FlightDecisionAgent, FlightSituation
from flight_agent.data.store import WeatherStore
from flight_agent.w01_agents.agents import SimpleReflexAgent
from flight_agent.w01_agents.environment import FlightEnvironment, Scenario


class FakeJev:
    """Stands in for the JEV API so the tests never touch the network (the real key may be in .env)."""
    enabled = True

    class cfg:
        model = "jev-fake"

    def __init__(self):
        self.seen = []

    def evaluate(self, state, questions):
        self.seen.append((state, questions))
        return {"model": "jev-fake", "usage": {}, "answers": {
            "action": {"type": "choice", "choice": "REROUTE", "confidence": 0.7,
                       "probabilities": {"REROUTE": 0.6, "WAIT": 0.3, "PROCEED": 0.1}},
            "weather_improves": {"type": "noul", "noul": 0.25},
            "approach_risk": {"type": "score", "score": 2.6, "confidence": 0.5,
                              "legend": {"0": "low", "1": "moderate", "2": "high", "3": "very high"},
                              "probabilities": {"0": 0.0, "1": 0.1, "2": 0.2, "3": 0.7}}}}


@pytest.fixture(scope="module")
def agent():
    a = FlightDecisionAgent(WeatherStore.load())
    a.jev = FakeJev()
    return a


def test_data_is_never_read_from_the_future(agent):
    s = agent.store
    m = s.latest_metar("KBOS", "2026-01-25 21:50")
    assert m["time"] <= np.datetime64("2026-01-25T21:50")
    taf = s.latest_taf("KBOS", "2026-01-25 21:50")
    assert taf.issued <= np.datetime64("2026-01-25T21:50")


def test_hmm_rows_are_distributions(agent):
    assert np.allclose(agent.hmm.T15.sum(axis=1), 1)
    assert np.allclose(agent.hmm.taf_emission.sum(axis=2), 1)


def test_below_minimums_bans_the_approach(agent):
    d = agent.decide(FlightSituation("KBOS", "2026-01-25 21:50", holding_fuel_min=60))
    assert d.details["percepts"]["below_minimums"]
    assert d.action in ("HOLD", "DIVERT") and not d.permitted["APPROACH"]


def test_low_fuel_diverts(agent):
    d = agent.decide(FlightSituation("KBOS", "2026-02-07 17:30", holding_fuel_min=10))
    assert d.action == "DIVERT"


def test_good_weather_proceeds(agent):
    d = agent.decide(FlightSituation("KBOS", "2026-01-15 12:00", holding_fuel_min=60))
    assert d.action == "APPROACH"


def test_full_mode_cross_checks_and_grounded_briefing(agent):
    d = agent.decide(FlightSituation("KBOS", "2026-02-07 17:30", holding_fuel_min=60), full=True, briefing=True)
    ic = d.details["inference_comparison"]
    assert abs(ic["enumeration"] - ic["variable_elimination"]) < 1e-9
    assert d.details["alternates"]["fc_agrees_with_bc"]
    assert all(v.startswith("entailed") for v in d.details["rules"]["model_check"].values())
    assert d.briefing["check"]["unknown_citations"] == []
    assert d.briefing["check"]["uncited_sentences"] == []
    op = d.details["jev_second_opinion"]
    assert op["recommendation"] == "REROUTE" and "JEV" in d.briefing["text"]
    state, _ = agent.jev.seen[-1]
    assert state["evidence"] and not any(r["source"].startswith("AGENT:") for r in state["evidence"])
    assert state["situation"]["destination"] == "KBOS"


def test_jev_can_be_asked_after_a_local_briefing(agent):
    previous_calls = len(agent.jev.seen)
    situation = FlightSituation("KBOS", "2026-02-07 17:30", holding_fuel_min=10)
    decision = agent.decide(situation, briefing=True, briefing_jev=False)
    assert decision.briefing["generator"] == "cited template"
    assert decision.briefing["jev"] is None
    assert len(agent.jev.seen) == previous_calls

    # Another analysis may run before this flight asks for its second opinion.
    agent.decide(FlightSituation("KBDL", "2026-01-07 06:52"))
    opinion = agent.ask_jev(decision)
    assert len(agent.jev.seen) == previous_calls + 1
    assert opinion["model"] == "jev-fake" and opinion["recommendation"] == "REROUTE"
    state, _ = agent.jev.seen[-1]
    assert state["situation"]["destination"] == "KBOS"
    assert state["situation"]["holding_fuel_min"] == 10
    assert state["evidence"] and not any(r["source"].startswith("AGENT:") for r in state["evidence"])
    assert decision.briefing["jev"] is None


def test_environment_replay_scores_an_agent(agent):
    ep = FlightEnvironment(agent.store, Scenario("KBOS", "2026-01-25 21:50", 30)).run(SimpleReflexAgent())
    assert ep.outcome in ("DIVERTED", "DIVERTED2") and ep.cost >= C.CostModel().diversion_fixed


def test_semi_markov_forecast_is_consistent(agent):
    import pandas as pd
    fc = agent.hmm.forecast(agent.store, "KBOS", pd.Timestamp("2026-01-25 21:50"), horizon_steps=8)
    assert fc.durations == "semi-markov" and fc.n_dwell > 1
    assert np.allclose(fc.joint_beliefs.sum(axis=1), 1) and np.allclose(fc.beliefs.sum(axis=1), 1)
    assert all(np.allclose(M.sum(axis=1), 1) for M in fc.transitions + fc.cat_transitions)
    # learned hazard of leaving BLM falls with the age of the spell (fog/snow persistence)
    hz = agent.hmm.hazard[4]
    assert hz[0] > hz[-1]


def test_oracle_tries_every_alternate_in_range(agent):
    """The hindsight oracle may divert to any airport in range, not only the nearest usable one.
    KORH 2026-02-23 15:55: the nearest usable airport (KPVD) is below minimums on arrival
    (second diversion, ~$96k) while KBDL is open; the oracle must find the cheap plan, or an
    agent that picks KBDL scores negative regret."""
    from flight_agent.evaluation.accuracy import Scripted, oracle, oracle_alternates
    store, cfg = agent.store, C.AgentConfig()
    sc = Scenario("KORH", "2026-02-23 15:55", 45)
    best = oracle(store, sc, cfg)
    nearest = FlightEnvironment(store, Scenario("KORH", "2026-02-23 15:55", 45)).run(
        Scripted(["DIVERT"], store, cfg))
    assert nearest.outcome == "DIVERTED2" and best["cost"] < nearest.cost - 50_000
    for alt in oracle_alternates(store, sc, cfg):
        for plan in (["DIVERT"], ["HOLD", "DIVERT"]):
            ep = FlightEnvironment(store, Scenario("KORH", "2026-02-23 15:55", 45)).run(
                Scripted(plan, store, cfg, alt))
            assert best["cost"] <= ep.cost + 1e-6


def test_covariate_hazard_feeds_the_forecast(agent):
    """The adopted below-minimums hazard replaces only the BLM row of the semi-Markov table, and only
    while the destination is below minimums (KACK 07:38 BLM; KBDL 06:52 LIFR with freezing drizzle)."""
    if not agent.use_covariate_hazard:
        pytest.skip("covariate hazard not adopted for this split")
    t = pd.Timestamp("2026-01-11 07:43")
    d = agent.decide(FlightSituation("KACK", t, holding_fuel_min=45))
    info = d.details["forecast"]["blm_hazard"]
    assert info["model"] == "covariates"
    table = agent.blm_hazard.hazard_table(agent.hmm.hazard, agent.store, "KACK", t)
    blm = C.CATEGORIES.index("BLM")
    assert np.allclose(np.delete(table, blm, axis=0), np.delete(agent.hmm.hazard, blm, axis=0))
    assert not np.allclose(table[blm], agent.hmm.hazard[blm])
    assert agent.blm_hazard.hazard_table(agent.hmm.hazard, agent.store, "KBDL", "2026-01-07 06:52") is None
