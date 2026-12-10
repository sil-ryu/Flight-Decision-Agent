"""W3/W12 policy tuning: CVaR objective, one-standard-error rule, planning-only hold penalty."""
import json

import numpy as np
import pandas as pd

from flight_agent import config as C
from flight_agent.evaluation import policy_tuning as P
from flight_agent.planning.flight_model import FlightDecisionModel, FState
from flight_agent.w12_decisions.utility import risk_neutral


def test_cvar_is_mean_of_worst_tail():
    x = np.arange(100.0)
    assert np.isclose(P.cvar(x), np.mean([95, 96, 97, 98, 99]))
    assert np.isclose(P.cvar(np.array([3.0])), 3.0)


def _regret(shifts, n=400, seed=0):
    rng = np.random.default_rng(seed)
    base = rng.exponential(1000, n)
    return np.array([base + s for s in shifts])


def test_one_se_rule_keeps_defaults_when_the_gain_is_noise():
    configs = [(75_000.0, 0.0), P.DEFAULT, (400_000.0, 100.0)]
    days = np.repeat(np.arange(100), 4)
    sel = P.select(_regret([-5.0, 0.0, 30.0]), configs, days, n_boot=300)
    assert sel["best"] == (75_000.0, 0.0) and sel["chosen"] == P.DEFAULT and not sel["adopted"]


def test_one_se_rule_adopts_a_clear_improvement():
    configs = [(75_000.0, 0.0), P.DEFAULT]
    days = np.repeat(np.arange(100), 4)
    sel = P.select(_regret([-2000.0, 0.0]), configs, days, n_boot=300)
    assert sel["chosen"] == (75_000.0, 0.0) and sel["adopted"]


def _model(penalty):
    T = np.array([[0.9, 0.1, 0, 0, 0], [0.1, 0.8, 0.1, 0, 0], [0, 0.1, 0.8, 0.1, 0],
                  [0, 0, 0.2, 0.7, 0.1], [0, 0, 0, 0.3, 0.7]])
    p_land = np.tile(np.array([0.99, 0.98, 0.95, 0.3, 0.02]), (10, 1))
    return FlightDecisionModel([T], p_land, np.array([0, 0, 0, 0, 1.0]), 60, 30.0, 0.9,
                               C.CostModel(hold_penalty_per_min=penalty), risk_neutral())


def test_hold_penalty_only_charges_planned_holding():
    base, pen = _model(0.0), _model(500.0)
    landed = FState(4, 2, 0, 0, "LANDED")
    assert np.isclose(pen.cost(landed) - base.cost(landed), 500.0 * 4 * 15)
    assert np.isclose(pen.cost(FState(0, 4, 0, 60, "DIVERTED")), base.cost(FState(0, 4, 0, 60, "DIVERTED")))
    assert base.best_action(FState(0, 4, 0, 60)) == "HOLD"
    assert _model(10_000.0).best_action(FState(0, 4, 0, 60)) == "DIVERT"
    assert C.CostModel().hold_penalty_per_min == 0.0                 # the performance measure never has it


def test_policy_file_must_match_the_training_cut(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "MODEL_DIR", tmp_path)
    assert P.load_policy() is None
    pol = {"train_end": str(pd.Timestamp(C.TRAIN_END)), "adopted": True,
           "risk_tolerance": 75_000.0, "hold_penalty_per_min": 50.0}
    (tmp_path / P.FILE).write_text(json.dumps(pol))
    assert P.load_policy()["risk_tolerance"] == 75_000.0
    (tmp_path / P.FILE).write_text(json.dumps({**pol, "train_end": "2020-01-01 00:00:00"}))
    assert P.load_policy() is None


def test_agent_applies_an_adopted_policy_only_to_its_default_config(monkeypatch):
    from flight_agent.agent import FlightDecisionAgent
    pol = {"adopted": True, "risk_tolerance": 75_000.0, "hold_penalty_per_min": 50.0}
    monkeypatch.setattr(P, "load_policy", lambda: pol)
    monkeypatch.setattr(C, "APPLY_POLICY_TUNING", True)
    a = FlightDecisionAgent()
    assert a.policy is pol and a.cfg.costs.risk_tolerance == 75_000.0 and a.cfg.costs.hold_penalty_per_min == 50.0
    b = FlightDecisionAgent(a.store, tuned_policy=False, hmm=a.hmm, bn=a.bn, blm_hazard=a.blm_hazard)
    assert b.policy is None and b.cfg.costs == C.CostModel()
    c = FlightDecisionAgent(a.store, C.AgentConfig(), a.hmm, a.bn, blm_hazard=a.blm_hazard)
    assert c.policy is None and c.cfg.costs.hold_penalty_per_min == 0.0
