"""Score every agent in one world on a fold's test flights (analysis plan: reports/world_eval/ANALYSIS_PLAN.md).

The test flights are exactly those of the final evaluation (reports/final_eval/<fold>/backtest_episodes.csv), so the
strict-world run doubles as a control: the utility-based agent must reproduce its stored costs there.

Agents
    simple reflex, model-based reflex, goal-based (TAF)        the original baselines (CAT I test only)
    rule-book reflex, rule-book goal-based (TAF)               fair baselines: the utility agent's own rule book
    utility-based (full agent)                                 this world's rules, knowledge and tuned settings
    realistic world only (ablations of the full agent):
      utility-based, strict rules (ablation)                   the original agent, unchanged, in the realistic world
      utility-based, expert BN below minimums (ablation)       realistic rules, but expert landing chances

The world is FLIGHT_WORLD; FLIGHT_WORLD_FALLBACK_SCALE scales the no-traffic availability (stress test).

    python -m flight_agent.evaluation.world_eval --fold 2022-23 --out reports/world_eval/realistic/2022-23
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd

from .. import config as C
from .. import world as W
from ..w01_agents.agents import (GoalBasedAgent, ModelBasedReflexAgent, RuleBookGoalAgent, RuleBookReflexAgent,
                                 SimpleReflexAgent, UtilityBasedAgent)
from ..w01_agents.environment import Scenario
from .backtest import run_agent, summarise

FINAL = C.ROOT / "reports" / "final_eval"


def scenarios_of(fold: str):
    eps = pd.read_csv(FINAL / fold / "backtest_episodes.csv")
    ref = eps[eps["agent"] == SimpleReflexAgent.name].reset_index(drop=True)
    return [Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel)) for r in ref.itertuples()], eps


def agents_for(world: str, ablations: bool = True):
    from ..agent import FlightDecisionAgent
    full = FlightDecisionAgent()                           # world from FLIGHT_WORLD, tuned settings of that world
    out = [SimpleReflexAgent(), ModelBasedReflexAgent(), GoalBasedAgent(), RuleBookReflexAgent(), RuleBookGoalAgent()]
    if world == "realistic" and ablations:
        strict = FlightDecisionAgent(full.store, hmm=full.hmm, bn=full.bn, blm_hazard=full.blm_hazard,
                                     tuned_policy=False, world="strict")
        strict.freezing = full.freezing
        a = UtilityBasedAgent(strict); a.name = "utility-based, strict rules (ablation)"; out.append(a)
        expert = FlightDecisionAgent(full.store, full.cfg, full.hmm, full.bn, blm_hazard=full.blm_hazard)
        expert.freezing, expert.real_rates = full.freezing, None
        a = UtilityBasedAgent(expert); a.name = "utility-based, expert BN below minimums (ablation)"; out.append(a)
    out.append(UtilityBasedAgent(full))
    return full, out


def main(argv=None) -> None:
    from .accuracy import oracle
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-ablations", action="store_true")
    a = ap.parse_args(argv)
    world, out = W.name(), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    scs, stored = scenarios_of(a.fold)
    full, agents = agents_for(world, not a.no_ablations)
    store = full.store
    print(f"{a.fold}: world {world} (fallback x{W.fallback_scale():g}), {len(scs)} test flights, "
          f"settings R={full.cfg.costs.risk_tolerance:,.0f} pen={full.cfg.costs.hold_penalty_per_min:g}", flush=True)
    from .harness import log_test_look
    log_test_look("world_eval", {"fold": a.fold, "world": world, "fallback_scale": W.fallback_scale()})
    t = time.perf_counter()
    orc = [oracle(store, s) for s in scs]
    print(f"  oracle {time.perf_counter() - t:.0f}s", flush=True)
    frames, results = [], {}
    for ag in agents:
        t = time.perf_counter()
        df = run_agent(store, ag, scs)
        df["start"] = [str(s.start) for s in scs]
        df["oracle_cost"] = [o["cost"] for o in orc]
        df["oracle_plan"] = [o["plan"] for o in orc]
        df["day"] = [str(s.start.date()) for s in scs]
        results[ag.name] = {**summarise(df), "mean_regret_usd": round(float((df["cost"] - df["oracle_cost"]).mean())),
                            "seconds": round(time.perf_counter() - t, 1)}
        frames.append(df.assign(agent=ag.name))
        print(f"  {ag.name:52s} cost ${results[ag.name]['mean_cost_usd']:>9,.0f}  regret "
              f"${results[ag.name]['mean_regret_usd']:>8,}  ({results[ag.name]['seconds']}s)", flush=True)
    eps = pd.concat(frames, ignore_index=True)
    eps.to_csv(out / "episodes.csv", index=False)
    control = None
    if world == "strict":
        # control: the strict-world agents must reproduce the stored final evaluation
        control = {}
        for name in ("simple reflex", "goal-based (TAF)", "utility-based (full agent)"):
            old = stored[stored["agent"] == name]["cost"].to_numpy()
            new = eps[eps["agent"] == name]["cost"].to_numpy()
            control[name] = bool(len(old) == len(new) and (abs(old - new) < 0.5).all())
        print("  control (reproduces final_eval):", control, flush=True)
    (out / "summary.json").write_text(json.dumps({
        "fold": a.fold, "world": world, "fallback_scale": W.fallback_scale(), "train_end": C.TRAIN_END,
        "test_end": C.TEST_END, "settings": {"risk_tolerance": full.cfg.costs.risk_tolerance,
                                             "hold_penalty_per_min": full.cfg.costs.hold_penalty_per_min,
                                             "tuned": full.policy is not None},
        "oracle_mean_cost_usd": round(float(pd.Series([o["cost"] for o in orc]).mean())),
        "results": results, "control_reproduces_final_eval": control}, indent=1))


if __name__ == "__main__":
    main()
