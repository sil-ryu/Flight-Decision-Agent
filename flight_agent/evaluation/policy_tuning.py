"""Weeks 3 and 12 - tune the utility-based agent's few settings on regret and tail risk (review item 6).

The agent decides by expectimax, so it has no hold threshold to tune; its free settings are:

  risk_tolerance         R of the exponential utility (W12): smaller = more risk averse
  hold_penalty_per_min   extra $ per planned holding minute, in the planning model only (the
                         performance measure is unchanged): a direct counterweight to holding optimism

Each setting on a small grid is replayed on training-month flights (never the test months) and scored
against the hindsight oracle by

    objective = mean regret + LAMBDA * CVaR95(regret)

so a policy cannot buy a lower average with a fatter $2M tail.  The grid is a W3 search in the
simplest form: exhaustive over nine points.  W12 optimizer's curse: the best of nine noisy estimates
is biased low, so the one-standard-error rule picks the setting closest to today's defaults among
those within one standard error (block bootstrap over storm days) of the best.  If the defaults are
within that band they are kept and nothing changes.

    python -m flight_agent.evaluation.policy_tuning --n 200 --workers 8    # writes MODEL_DIR/policy.json
    (with FLIGHT_WORLD=realistic: MODEL_DIR/policy_realistic.json, tuned in the realistic world)
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import replace
from multiprocessing import get_context
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C

GRID_R = (75_000.0, 150_000.0, 400_000.0)
GRID_PENALTY = (0.0, 50.0, 100.0)
DEFAULT = (150_000.0, 0.0)
LAMBDA = 0.1
FILE = "policy.json"


def policy_file() -> str:
    """Each world has its own tuned settings: policy.json (strict) or policy_realistic.json."""
    from ..world import name
    return FILE if name() == "strict" else "policy_realistic.json"

_AGENT = None
_BASE = None


def _init_worker():
    global _AGENT, _BASE
    from ..agent import FlightDecisionAgent
    _AGENT = FlightDecisionAgent(tuned_policy=False)
    _BASE = _AGENT.cfg


def _job(args):
    kind, dest, start, fuel, R, pen = args
    from ..w01_agents.agents import UtilityBasedAgent
    from ..w01_agents.environment import FlightEnvironment, Scenario
    from .accuracy import oracle
    sc = Scenario(dest, pd.Timestamp(start), int(fuel))
    if kind == "oracle":
        return args, float(oracle(_AGENT.store, sc)["cost"])
    _AGENT.cfg = replace(_BASE, costs=replace(_BASE.costs, risk_tolerance=R, hold_penalty_per_min=pen))
    ep = FlightEnvironment(_AGENT.store, sc).run(UtilityBasedAgent(_AGENT))
    return args, float(ep.cost)


def cvar(x: np.ndarray, alpha: float = 0.95) -> np.ndarray:
    """CVaR along the last axis."""
    x = np.sort(np.asarray(x, float), axis=-1)[..., ::-1]
    k = max(1, int(math.ceil(round((1 - alpha) * x.shape[-1], 9))))
    return x[..., :k].mean(axis=-1)


def _distance(cfg) -> float:
    return abs(math.log(cfg[0] / DEFAULT[0])) + cfg[1] / 50.0


def select(regret: np.ndarray, configs: List[tuple], days: np.ndarray, n_boot: int = 2000, seed: int = 0) -> Dict:
    """regret: configs x flights.  Objective per config, its block-bootstrap SE, and the 1-SE choice."""
    obj = regret.mean(1) + LAMBDA * cvar(regret)
    uniq = np.unique(days)
    idx = [np.flatnonzero(days == d) for d in uniq]
    rng = np.random.default_rng(seed)
    boots = np.empty((n_boot, len(configs)))
    for b in range(n_boot):
        pick = np.concatenate([idx[i] for i in rng.integers(0, len(uniq), len(uniq))])
        r = regret[:, pick]
        boots[b] = r.mean(1) + LAMBDA * cvar(r)
    se = boots.std(0)
    best = int(np.argmin(obj))
    band = [i for i in range(len(configs)) if obj[i] <= obj[best] + se[best]]
    chosen = min(band, key=lambda i: (_distance(configs[i]), obj[i]))
    table = [{"risk tolerance $": f"{configs[i][0]:,.0f}", "hold penalty $/min": f"{configs[i][1]:g}",
              "mean regret $": round(float(regret[i].mean())), "CVaR95 regret $": round(float(cvar(regret[i]))),
              "objective $": round(float(obj[i])), "SE $": round(float(se[i])),
              "note": ("best" if i == best else "") + (" chosen" if i == chosen else "") +
                      (" (defaults)" if configs[i] == DEFAULT else "")} for i in range(len(configs))]
    return {"best": configs[best], "chosen": configs[chosen], "table": table,
            "adopted": configs[chosen] != DEFAULT, "within_one_se": [configs[i] for i in band]}


def tune(n: int = 200, workers: int = 1, seed: int = 11, echo=print) -> Dict:
    from ..data.store import WeatherStore
    from .backtest import make_scenarios
    store = WeatherStore.load()
    scs = make_scenarios(store, n, store.period[0], C.TRAIN_END, seed)
    configs = [(R, p) for R in GRID_R for p in GRID_PENALTY]
    jobs = [("oracle", s.dest, str(s.start), s.holding_fuel_min, 0.0, 0.0) for s in scs]
    jobs += [("agent", s.dest, str(s.start), s.holding_fuel_min, R, p) for (R, p) in configs for s in scs]
    echo(f"{len(scs)} training flights x {len(configs)} settings ({len(jobs)} replays, {workers} workers)")
    results = {}
    if workers > 1:
        with get_context("spawn").Pool(workers, initializer=_init_worker) as pool:
            for i, (args, cost) in enumerate(pool.imap_unordered(_job, jobs, chunksize=4), 1):
                results[args] = cost
                if i % 200 == 0:
                    echo(f"  {i}/{len(jobs)}")
    else:
        _init_worker()
        for args in jobs:
            key, cost = _job(args)
            results[key] = cost
    oracle_cost = np.array([results[("oracle", s.dest, str(s.start), s.holding_fuel_min, 0.0, 0.0)] for s in scs])
    cost = np.array([[results[("agent", s.dest, str(s.start), s.holding_fuel_min, R, p)] for s in scs] for R, p in configs])
    regret = cost - oracle_cost
    days = np.array([str(s.start.date()) for s in scs])
    sel = select(regret, configs, days)
    out = {"train_end": str(pd.Timestamp(C.TRAIN_END)), "n_flights": len(scs), "storm_days": int(len(np.unique(days))),
           "lambda": LAMBDA, "risk_tolerance": sel["chosen"][0], "hold_penalty_per_min": sel["chosen"][1],
           "adopted": bool(sel["adopted"]), "best": list(sel["best"]), "table": sel["table"]}
    flights = pd.DataFrame({"dest": [s.dest for s in scs], "start": [str(s.start) for s in scs],
                            "holding_fuel_min": [s.holding_fuel_min for s in scs], "oracle_cost": oracle_cost})
    for (R, p), c in zip(configs, cost):
        flights[f"cost R={R:.0f} pen={p:g}"] = c
    out["_flights"] = flights
    echo(f"best {sel['best']}, chosen {sel['chosen']} ({'adopted' if out['adopted'] else 'defaults kept'})")
    return out


def load_policy() -> Optional[Dict]:
    path = C.MODEL_DIR / policy_file()
    if not path.exists():
        return None
    pol = json.loads(path.read_text())
    return pol if pol.get("train_end") == str(pd.Timestamp(C.TRAIN_END)) else None


def to_markdown(p: Dict) -> str:
    keys = list(p["table"][0].keys())
    L = ["# Tuning the utility-based agent's settings (Weeks 3 and 12)", "",
         f"{p['n_flights']} training-month flights on {p['storm_days']} storm days (before {p['train_end']}); "
         f"objective = mean regret + {p['lambda']} x CVaR95 regret against the hindsight oracle. "
         "The hold penalty is used in planning only. One-standard-error rule toward the defaults "
         "($150,000 risk tolerance, no hold penalty).", "",
         "| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    L += ["| " + " | ".join(str(r[k]) for k in keys) + " |" for r in p["table"]]
    L += ["", f"Chosen: risk tolerance ${p['risk_tolerance']:,.0f}, hold penalty ${p['hold_penalty_per_min']:g}/min -> "
              f"**{'adopted' if p['adopted'] else 'defaults kept'}**."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    p = tune(a.n, a.workers)
    flights = p.pop("_flights")
    C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    (C.MODEL_DIR / policy_file()).write_text(json.dumps(p, indent=1))
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    stem = policy_file().replace("policy", "policy_tuning").replace(".json", "")
    (C.REPORTS / f"{stem}.md").write_text(to_markdown(p), encoding="utf-8")
    flights.to_csv(C.REPORTS / f"{stem}_flights.csv", index=False)
    print(to_markdown(p))


if __name__ == "__main__":
    main()
