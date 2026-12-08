"""Pilot: does JEV add information that would make the agent decide better?

Training months only (before config.TRAIN_END).  Only *hard* decisions are used: the
approach is banned right now and the flight can still hold, so the choice is WAIT vs
REROUTE.  (When the approach is allowed the agent already matches the hindsight answer.)

For each hard decision we record, without look-ahead:
  * the agent's choice and its own estimate P(land at the destination | hold now)
  * JEV's answers to the same three questions the briefing asks (cached on disk, so a
    rerun never spends credits twice)
and then, from the weather that actually happened:
  * truth  = did the destination become landable within the holding fuel?
  * label  = the hindsight oracle's first action (accuracy.py), HOLD or DIVERT

Questions answered:
  1. Forecast skill: AUC / Brier / log-loss of JEV's "weather improves in time" vs the agent's estimate.
  2. Added information: leave-one-out logistic regression, agent-only vs agent + JEV.
  3. Decisions: accuracy and replayed cost of (a) the agent, (b) JEV's recommendation at the
     first decision, then the agent, (c) a blend learned leave-one-out.

    python -m flight_agent.evaluation.jev_pilot --n 100
"""
from __future__ import annotations

import argparse
import json
import time
from typing import Dict, List

import numpy as np
import pandas as pd

from .. import config as C
from ..w01_agents.environment import FlightEnvironment, Scenario
from .accuracy import approach_banned, oracle
from .backtest import make_scenarios

OUT = C.ROOT / "reports" / "jev_pilot"
CACHE = OUT / "jev_answers.jsonl"
EPS = 1e-4


# --------------------------------------------------------------------------- collection
def _key(sc) -> str:
    return f"{sc.dest}|{pd.Timestamp(sc.start):%Y-%m-%d %H:%M}|{sc.holding_fuel_min}"


def _load_cache() -> Dict[str, dict]:
    if not CACHE.exists():
        return {}
    return {r["key"]: r for r in map(json.loads, CACHE.read_text(encoding="utf-8").splitlines()) if r.get("key")}


def collect(agent, n: int = 100, seed: int = 21, pool: int = 900, echo=print) -> List[dict]:
    """Ask JEV at up to n hard training-month decisions (cached)."""
    from ..agent import FlightSituation
    OUT.mkdir(parents=True, exist_ok=True)
    cache = _load_cache()
    store = agent.store
    rows, calls, tokens = [], 0, 0
    for sc in make_scenarios(store, pool, store.period[0], C.TRAIN_END, seed):
        if len(rows) >= n:
            break
        sit = FlightSituation(sc.dest, sc.start, holding_fuel_min=sc.holding_fuel_min)
        d = agent.decide(sit)
        if d.permitted.get("APPROACH", True) or not d.permitted.get("HOLD", False) or "HOLD" not in d.q_values:
            continue                                            # not a wait-vs-reroute decision
        k = _key(sc)
        if k not in cache:
            d = agent.decide(sit, briefing=True)                # the briefing asks JEV (real API)
            op = d.briefing.get("jev")
            if not op or "error" in op:
                echo(f"JEV failed at {k}: {op}")
                continue
            calls += 1
            tokens += sum((op.get("usage") or {}).values())
            cache[k] = {"key": k, "opinion": op}
            with open(CACHE, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(cache[k], default=str) + "\n")
        out = d.details["decision_model"]["outcomes"]
        rows.append({"key": k, "dest": sc.dest, "start": str(sc.start), "fuel": sc.holding_fuel_min,
                     "agent": d.action, "ce_hold": d.certainty_equivalent_cost["HOLD"],
                     "ce_divert": d.certainty_equivalent_cost["DIVERT"],
                     "agent_p_land_if_hold": out["HOLD"]["p_land_destination"],
                     "freezing": "freezing_precip" in d.details, "opinion": cache[k]["opinion"]})
        if len(rows) % 10 == 0:
            echo(f"{len(rows)} hard decisions ({calls} new JEV calls, {tokens:,} tokens)")
    echo(f"collected {len(rows)} hard decisions; new JEV calls {calls}, tokens {tokens:,}")
    return rows


# --------------------------------------------------------------------------- ground truth
def landable_within(store, sc, cfg) -> bool:
    env = FlightEnvironment(store, sc)
    for k in range(1, sc.holding_fuel_min // cfg.hold_step_min + 1):
        t = pd.Timestamp(sc.start) + pd.Timedelta(minutes=cfg.hold_step_min * k)
        if env._approach_succeeds(sc.dest, t) and not approach_banned(store, sc.dest, t, cfg):
            return True
    return False


class _FirstThen:
    """Take a forced first action, then let the agent decide (no JEV involved)."""
    def __init__(self, first, agent):
        self.first, self.agent, self.i = first, agent, 0

    def act(self, p, env):
        self.i += 1
        if self.i == 1:
            return self.first, None
        return self.agent.act(p, env)


def replay_cost(store, sc, first, agent_program) -> float:
    return FlightEnvironment(store, sc).run(_FirstThen(first, agent_program)).cost


# --------------------------------------------------------------------------- statistics
def _logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def fit_logistic(X, y, l2: float = 1.0, iters: int = 50) -> np.ndarray:
    """L2-regularised logistic regression by Newton's method (intercept not penalised)."""
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    R = np.eye(X.shape[1]) * l2
    R[0, 0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + R @ w
        H = X.T @ (X * (p * (1 - p))[:, None]) + R + 1e-9 * np.eye(len(w))
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict(w, X) -> np.ndarray:
    return 1 / (1 + np.exp(-np.column_stack([np.ones(len(X)), X]) @ w))


def loo_predictions(X, y, l2: float = 1.0) -> np.ndarray:
    out = np.zeros(len(y))
    for i in range(len(y)):
        m = np.arange(len(y)) != i
        out[i] = predict(fit_logistic(X[m], y[m], l2), X[i:i + 1])[0]
    return out


def auc(score, y) -> float:
    score, y = np.asarray(score, float), np.asarray(y, int)
    pos, neg = score[y == 1], score[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum())
                 / (len(pos) * len(neg)))


def scores(p, y) -> Dict[str, float]:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return {"auc": round(auc(p, y), 3), "brier": round(float(np.mean((p - y) ** 2)), 4),
            "log_loss": round(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 4)}


# --------------------------------------------------------------------------- analysis
def analyse(agent, rows: List[dict]) -> Dict:
    from ..w01_agents.agents import UtilityBasedAgent
    store, cfg = agent.store, agent.cfg
    program = UtilityBasedAgent(agent)
    df = pd.DataFrame(rows)
    scs = [Scenario(r.dest, r.start, int(r.fuel)) for r in df.itertuples()]
    df["truth_landable"] = [landable_within(store, s, cfg) for s in scs]
    orc = [oracle(store, s, cfg) for s in scs]
    df["label"] = [o["first"] for o in orc]
    df["oracle_cost"] = [o["cost"] for o in orc]
    op = df["opinion"]
    df["jev_rec"] = [o["recommended_action"] for o in op]
    df["jev_p_improve"] = [o["p_weather_improves"] for o in op]
    df["jev_p_wait"] = [o["probabilities"].get("WAIT", 0) / max(EPS, o["probabilities"].get("WAIT", 0)
                                                                  + o["probabilities"].get("REROUTE", 0)) for o in op]
    # JEV may say PROCEED, which is banned here: then its legal preference is the likelier of WAIT / REROUTE
    df["jev_action"] = np.where(df["jev_p_wait"] >= 0.5, "HOLD", "DIVERT")

    y_land = df["truth_landable"].astype(int).to_numpy()
    y_hold = (df["label"] == "HOLD").astype(int).to_numpy()
    a_logit = _logit(df["agent_p_land_if_hold"])
    j_logit = _logit(df["jev_p_improve"])
    margin = ((df["ce_divert"] - df["ce_hold"]) / 10_000).to_numpy()
    jw_logit = _logit(df["jev_p_wait"])

    forecast = {
        "base_rate_landable_within_fuel": round(float(y_land.mean()), 3),
        "agent P(land | hold now)": scores(df["agent_p_land_if_hold"], y_land),
        "JEV P(weather improves in time)": scores(df["jev_p_improve"], y_land),
        "LOO blend: agent only": scores(loo_predictions(a_logit[:, None], y_land), y_land),
        "LOO blend: agent + JEV": scores(loo_predictions(np.column_stack([a_logit, j_logit]), y_land), y_land),
    }
    p_a = loo_predictions(margin[:, None], y_hold)
    p_aj = loo_predictions(np.column_stack([margin, jw_logit]), y_hold)
    df["blend_action"] = np.where(p_aj >= 0.5, "HOLD", "DIVERT")
    decision_fit = {"LOO agent margin only": scores(p_a, y_hold), "LOO agent margin + JEV": scores(p_aj, y_hold)}

    # replayed costs: the first action is forced, every later decision is the agent's own (no JEV calls)
    cost = {"agent": [], "JEV first, then agent": [], "LOO blend first, then agent": []}
    for s, r in zip(scs, df.itertuples()):
        base = replay_cost(store, s, r.agent, program)
        cost["agent"].append(base)
        cost["JEV first, then agent"].append(base if r.jev_action == r.agent else replay_cost(store, s, r.jev_action, program))
        cost["LOO blend first, then agent"].append(base if r.blend_action == r.agent
                                                  else replay_cost(store, s, r.blend_action, program))
    policies = {}
    for name, col in (("agent", "agent"), ("JEV first, then agent", "jev_action"),
                      ("LOO blend first, then agent", "blend_action")):
        c = np.array(cost[name])
        policies[name] = {"accuracy_%": round(100 * float((df[col] == df["label"]).mean()), 1),
                          "mean_cost_usd": round(float(c.mean())),
                          "mean_regret_usd": round(float((c - df["oracle_cost"]).mean()))}
    agree = df["jev_action"] == df["agent"]
    dis = df[~agree]
    res = {
        "n_hard_decisions": len(df), "labels": df["label"].value_counts().to_dict(),
        "jev_model": sorted({str(o.get("model")) for o in op}),
        "agreement_%": round(100 * float(agree.mean()), 1),
        "disagreements": {"n": int(len(dis)), "agent_right": int((dis["agent"] == dis["label"]).sum()),
                          "jev_right": int((dis["jev_action"] == dis["label"]).sum())},
        "jev_recommended_PROCEED_while_banned": int((df["jev_rec"] == "APPROACH").sum()),
        "forecast_skill": forecast, "decision_fit": decision_fit, "policies": policies,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    df.drop(columns=["opinion"]).to_csv(OUT / "pilot_rows.csv", index=False)
    (OUT / "pilot_summary.json").write_text(json.dumps(res, indent=2, default=str))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=21)
    a = ap.parse_args(argv)
    from ..agent import FlightDecisionAgent
    agent = FlightDecisionAgent()
    t = time.time()
    rows = collect(agent, a.n, a.seed)
    res = analyse(agent, rows)
    print(json.dumps(res, indent=1, default=str))
    print(f"done in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
