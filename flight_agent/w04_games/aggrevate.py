"""Week 4 (with W12 imitation of an expert) - an AggreVaTe-style learned evaluation function (review item 9).

The W4 training stage fits the cutoff evaluation of depth-limited expectiminimax by least squares
on *every* state the exact planner solved.  It explains the exact values well yet chooses no better
than the hand-written "divert now" evaluation, because the fit spends its accuracy on states the
shallow search never cuts off at, and weighs a $50 error where nothing is at stake the same as one
that flips a $40,000 decision.

AggreVaTe (Ross & Bagnell 2014: "Reinforcement and imitation learning via interactive no-regret
learning") fixes both, with the exact expectimax solution as the expert:

  1. roll in with the current learned search (depth d) through the planner's own model, sampling
     nature's outcomes, so the data come from the states the learner actually reaches;
  2. at each visited state record the frontier states the search evaluated, labelled with their
     exact values (the expert's cost-to-go), weighted by what the decision there is worth:
     max_a Q*(s, a) - min_a Q*(s, a) (cost-sensitive: errors only matter where actions differ);
  3. aggregate with all earlier data and refit (weighted least squares); repeat.

Iteration 0 is the W4 stage's fit.  Scored on held-out situations (whole storm days) by agreement
with the exact action and by regret in certainty-equivalent dollars, at depths 2, 4 and 6, against
the hand-written evaluation and the W4 fit.  Situations are training-month decisions only.  The
agent itself plans exactly, so this changes the course study, not the agent's decisions.

    python -m flight_agent.w04_games.aggrevate --n 300 --workers 8     # writes REPORTS/aggrevate.md
"""
from __future__ import annotations

import argparse
import json
from multiprocessing import get_context
from typing import Dict, List

import numpy as np
import pandas as pd

from .. import config as C
from .games import (FLIGHT_FEATURES, FlightGame, expectiminimax, flight_eval_fn, flight_features,
                    learned_flight_eval_fn)

ITERATIONS = 4
ROLLIN_DEPTH = 2
ROLLINS = 3
MAX_STEPS = 24
DEPTHS = (2, 4, 6)
P_MIN = 0.05

_AGENT = None


def _init_worker():
    global _AGENT
    from ..agent import FlightDecisionAgent
    _AGENT = FlightDecisionAgent()


def _model(job):
    from ..agent import FlightSituation
    dest, start, fuel = job
    d = _AGENT.decide(FlightSituation(dest, pd.Timestamp(start), holding_fuel_min=int(fuel)))
    return d.model


def _roots(m):
    return [s for p, s in m.initial_states() if p >= P_MIN]


# --------------------------------------------------------------------------- data
def _solved_states(job):
    """Iteration 0: every non-terminal state the exact planner solved (the W4 stage's data)."""
    m = _model(job)
    if m is None:
        return None
    X, y = [], []
    for r in _roots(m):
        m.value(r)
    for s, (v, _) in list(m._memo.items()):
        if not s.terminal and np.isfinite(v):
            X.append(flight_features(m, s))
            y.append(v)
    return np.array(X), np.array(y), np.ones(len(y))


def _rollin(args):
    """Roll in with the learned depth-limited search; label its frontier states with exact values."""
    job, w, seed = args
    m = _model(job)
    if m is None:
        return None
    rng = np.random.default_rng(seed)
    game = FlightGame(m)
    base = learned_flight_eval_fn(m, w)
    X, y, wt = [], [], []
    for root in _roots(m):
        for _ in range(ROLLINS):
            s, steps = root, 0
            while not s.terminal and steps < MAX_STEPS:
                frontier = []

                def ev(node, frontier=frontier):
                    frontier.append(node[1])
                    return base(node)
                _, a = expectiminimax(game, ("AGENT", s), depth_limit=ROLLIN_DEPTH, eval_fn=ev)
                qs = [m.q_value(s, b) for b in m.actions(s)]
                stake = max(qs) - min(qs) if len(qs) > 1 else 0.0
                for f in set(frontier):
                    if not f.terminal:
                        v = m.value(f)
                        if np.isfinite(v):
                            X.append(flight_features(m, f))
                            y.append(v)
                            wt.append(stake)
                if a is None:
                    break
                s = m.sample(s, a, rng)
                steps += 1
    if not X:
        return np.zeros((0, len(FLIGHT_FEATURES))), np.zeros(0), np.zeros(0)
    return np.array(X), np.array(y), np.array(wt)


def _evaluate(args):
    """Per root state: exact action and value, and each evaluation's choice and regret by depth."""
    job, weight_sets = args
    m = _model(job)
    if m is None:
        return []
    game, inv = FlightGame(m), m.utility_fn.inverse
    out = []
    for root in _roots(m):
        best = m.best_action(root)
        v_star = m.value(root)
        q = {a: m.q_value(root, a) for a in m.actions(root)}
        for name, w in weight_sets.items():
            ev = flight_eval_fn(m) if w is None else learned_flight_eval_fn(m, w)
            for d in DEPTHS:
                _, a = expectiminimax(game, ("AGENT", root), depth_limit=d, eval_fn=ev)
                out.append({"evaluation": name, "depth": d, "agrees": a == best,
                            "regret_usd": float(inv(v_star) - inv(q[a])) if a in q else np.nan,
                            "stake_usd": float(inv(max(q.values())) - inv(min(q.values())))})
    return out


def _fit(X, y, wt, floor: float = 0.05) -> np.ndarray:
    """Weighted least squares; every row keeps a small weight so the fit stays defined."""
    w = np.maximum(wt / max(wt.mean(), 1e-12), floor)
    sw = np.sqrt(w)[:, None]
    coef, *_ = np.linalg.lstsq(X * sw, y * sw[:, 0], rcond=None)
    return coef


# --------------------------------------------------------------------------- driver
def run(n: int = 300, workers: int = 1, seed: int = 5, echo=print) -> Dict:
    from ..data.store import WeatherStore
    from ..evaluation.backtest import make_scenarios
    store = WeatherStore.load()
    scs = make_scenarios(store, n, store.period[0], C.TRAIN_END, seed)
    days = sorted({str(s.start.date()) for s in scs})
    rng = np.random.default_rng(seed)
    test_days = set(rng.choice(days, size=max(1, int(0.3 * len(days))), replace=False))
    jobs = [(s.dest, str(s.start), int(s.holding_fuel_min)) for s in scs]
    train = [j for j in jobs if str(pd.Timestamp(j[1]).date()) not in test_days]
    test = [j for j in jobs if str(pd.Timestamp(j[1]).date()) in test_days]
    echo(f"{len(train)} training and {len(test)} held-out situations ({len(test_days)} held-out storm days), {workers} workers")
    pool = get_context("spawn").Pool(workers, initializer=_init_worker) if workers > 1 else None
    if pool is None:
        _init_worker()
    pmap = pool.map if pool else (lambda f, xs: list(map(f, xs)))
    try:
        parts = [r for r in pmap(_solved_states, train) if r is not None]
        X0 = np.vstack([p[0] for p in parts]); y0 = np.concatenate([p[1] for p in parts])
        w_w4 = _fit(X0, y0, np.ones(len(y0)), floor=1.0)          # = ordinary least squares (the W4 stage)
        echo(f"iteration 0 (W4 fit): {len(y0):,} solved states")
        Xs, ys, ws = [X0], [y0], [np.full(len(y0), 0.0)]          # solved states keep only the floor weight
        weights, w = [w_w4], w_w4
        history = [{"iteration": 0, "new states": int(len(y0)), "total states": int(len(y0))}]
        for it in range(1, ITERATIONS + 1):
            parts = [r for r in pmap(_rollin, [(j, w, 1000 * it + k) for k, j in enumerate(train)]) if r is not None]
            Xn = np.vstack([p[0] for p in parts if len(p[1])]); yn = np.concatenate([p[1] for p in parts])
            wn = np.concatenate([p[2] for p in parts])
            Xs.append(Xn); ys.append(yn); ws.append(wn)
            w = _fit(np.vstack(Xs), np.concatenate(ys), np.concatenate(ws))
            weights.append(w)
            history.append({"iteration": it, "new states": int(len(yn)), "total states": int(sum(len(q) for q in ys)),
                            "mean stake of new states (utility)": round(float(wn.mean()), 1)})
            echo(f"iteration {it}: {len(yn):,} roll-in frontier states")
        sets = {"hand-written (divert now)": None, "learned, W4 fit (all solved states)": list(w_w4)}
        sets.update({f"AggreVaTe, iteration {i}": list(weights[i]) for i in range(1, len(weights))})
        rows = [r for rs in pmap(_evaluate, [(j, sets) for j in test]) for r in rs]
    finally:
        if pool:
            pool.close(); pool.join()
    df = pd.DataFrame(rows)
    table = (df.groupby(["evaluation", "depth"], sort=False)
               .agg(roots=("agrees", "size"), agrees_pct=("agrees", "mean"), mean_regret=("regret_usd", "mean"))
               .reset_index())
    table["agrees_pct"] = (100 * table["agrees_pct"]).round(1)
    table["mean_regret"] = table["mean_regret"].round(0)
    final = f"AggreVaTe, iteration {ITERATIONS}"
    by = {(r.evaluation, r.depth): r for r in table.itertuples()}
    hand = "hand-written (divert now)"
    adopted = all(by[(final, d)].mean_regret <= by[(hand, d)].mean_regret and
                  by[(final, d)].agrees_pct >= by[(hand, d)].agrees_pct for d in DEPTHS)
    return {"train_end": str(pd.Timestamp(C.TRAIN_END)), "n_train": len(train), "n_test": len(test),
            "test_days": len(test_days), "history": history,
            "table": [{"evaluation": r.evaluation, "depth": int(r.depth), "root states": int(r.roots),
                       "agrees with exact %": float(r.agrees_pct), "mean regret $ (CE)": float(r.mean_regret)}
                      for r in table.itertuples()],
            "weights": {"features": FLIGHT_FEATURES,
                        "w4": [float(x) for x in w_w4], "aggrevate": [float(x) for x in weights[-1]]},
            "adopted": bool(adopted)}


def to_markdown(r: Dict) -> str:
    def tab(rows):
        keys = list(rows[0].keys())
        return ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)] + \
               ["| " + " | ".join(str(x[k]) for k in keys) + " |" for x in rows]
    L = ["# AggreVaTe-style evaluation function for depth-limited game search (Week 4, item 9)", "",
         f"{r['n_train']} training situations; {r['n_test']} held-out situations on {r['test_days']} whole storm days "
         f"(training months before {r['train_end']}). Expert: the exact expectimax solution. Roll-in depth {ROLLIN_DEPTH}, "
         f"{ROLLINS} roll-ins per root state, {ITERATIONS} iterations, cost-sensitive weights = the action gap.", "",
         "## Data aggregation", ""] + tab(r["history"]) + ["", "## Held-out decisions", ""] + tab(r["table"]) + [
         "", f"AggreVaTe (final iteration) **{'beats or ties' if r['adopted'] else 'does not beat'}** the hand-written "
             "evaluation on both agreement and regret at every depth. The agent plans exactly either way; "
             "this is the Week-4 course comparison."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    r = run(a.n, a.workers)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    (C.REPORTS / "aggrevate.md").write_text(to_markdown(r), encoding="utf-8")
    (C.REPORTS / "aggrevate.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    print(to_markdown(r))


if __name__ == "__main__":
    main()
