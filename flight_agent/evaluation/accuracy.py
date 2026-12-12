"""Accuracy on the held-out test months (Feb-Mar 2026), in the classification sense.

1. Decision accuracy.  For every backtest flight, a hindsight oracle that knows the weather
   that actually happened tries every simple plan (hold k x 15 min then approach, diverting
   if the approach is missed; or hold k x 15 min then divert), with every alternate airport
   in diversion range, and keeps the cheapest.
   The oracle obeys the same regulations as the agents: it may not start an approach the
   rule book bans at that moment (below minimums, freezing precipitation, severe icing).  Its
   first action (APPROACH / HOLD / DIVERT) is the "correct label".  An agent's accuracy is
   how often its first action matches; regret is its cost minus the oracle's cost.
   The oracle is an upper bound nobody can reach: it sees the future.

2. Forecast accuracy.  At test-month LIFR / below-minimums situations, the weather model's
   most likely category 1 h and 2 h ahead vs what was observed, and "landable or not"
   (P(at or above minimums) > 0.5), compared with persistence ("it stays as it is now").

    python -m flight_agent.evaluation.accuracy
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from ..world import approach_permitted
from ..w01_agents.environment import FlightEnvironment, Scenario
from .backtest import make_scenarios

FIRST = {"A": "APPROACH", "H": "HOLD", "D": "DIVERT"}
LIFR = C.CATEGORIES.index("LIFR")


def approach_banned(store, station: str, t, cfg: C.AgentConfig, fuel_min=None) -> bool:
    """The rule book's approach ban at time t (W6): ApproachPermitted <=> ObsAboveMins & no severe hazard.
    The minimums and the freezing-precipitation rule depend on the world (flight_agent/world.py)."""
    return not approach_permitted(store, station, t, cfg, fuel_min=fuel_min)


class Scripted:
    def __init__(self, plan: List[str], store=None, cfg=None, alternate: Optional[str] = None):
        self.plan, self.i, self.store, self.cfg, self.illegal = plan, 0, store, cfg, False
        self.alternate = alternate          # None: the environment's nearest usable airport

    def act(self, p, env):
        a = self.plan[min(self.i, len(self.plan) - 1)]
        self.i += 1
        if a == "APPROACH" and self.store is not None and approach_banned(self.store, p.dest, p.time, self.cfg,
                                                                           fuel_min=p.fuel_min):
            self.illegal = True
        return a, (self.alternate if a == "DIVERT" else None)


def oracle_alternates(store, sc: Scenario, cfg: C.AgentConfig) -> List[Optional[str]]:
    """Airports the oracle may divert to: the environment's default (nearest usable), then every
    airport within diversion range, the same range the utility-based agent searches."""
    max_range = sc.alternate_fuel_min / 60 * cfg.cruise_speed_kt
    return [None] + [s for s in C.STATIONS if s != sc.dest and store.distance_nm(sc.dest, s) <= max_range]


def oracle(store, sc: Scenario, cfg: C.AgentConfig = None) -> Dict:
    """Cheapest legal open-loop plan in hindsight: hold k x 15 min, then approach (diverting if it is
    missed) or divert; a diversion may go to any airport in range, not only the nearest usable one.
    Before 2026-12-10 it always diverted to the nearest usable airport, so an agent that chose a
    better alternate could beat it (negative regret)."""
    cfg = cfg or C.AgentConfig()
    alternates = oracle_alternates(store, sc, cfg)
    best = None
    for k in range(sc.holding_fuel_min // 15 + 1):
        for tail in (["APPROACH", "DIVERT"], ["DIVERT"]):
            plan = ["HOLD"] * k + tail
            for alt in alternates:
                runner = Scripted(plan, store, cfg, alt)
                ep = FlightEnvironment(store, Scenario(sc.dest, sc.start, sc.holding_fuel_min,
                                                       sc.alternate_fuel_min)).run(runner)
                if runner.illegal:
                    break                   # the approach ban does not depend on the alternate
                if best is None or ep.cost < best["cost"]:
                    best = {"cost": ep.cost, "first": plan[0], "plan": "-".join(a[0] for a in plan),
                            "outcome": ep.outcome, "alternate": ep.alternate}
                if ep.outcome not in ("DIVERTED", "DIVERTED2"):
                    break                   # landed (or ran out of fuel) before diverting
    return best


def decision_accuracy(store, episodes: pd.DataFrame) -> Dict:
    scen = episodes.drop_duplicates(["dest", "start", "fuel"])[["dest", "start", "fuel"]]
    orc = {}
    for r in scen.itertuples():
        orc[(r.dest, str(r.start), int(r.fuel))] = oracle(store, Scenario(r.dest, r.start, int(r.fuel)))
    labels = pd.Series([o["first"] for o in orc.values()])
    rows = []
    for agent, g in episodes.groupby("agent", sort=False):
        o = [orc[(r.dest, str(r.start), int(r.fuel))] for r in g.itertuples()]
        first = g["actions"].str[0].map(FIRST).to_numpy()
        truth = np.array([x["first"] for x in o])
        regret = g["cost"].to_numpy() - np.array([x["cost"] for x in o])
        rows.append({"agent": agent, "n": len(g), "accuracy_%": round(100 * float((first == truth).mean()), 1),
                     "mean_regret_usd": round(float(regret.mean())),
                     "median_regret_usd": round(float(np.median(regret))),
                     "zero_regret_%": round(100 * float((regret <= 1).mean()), 1),
                     "per_class_recall_%": {c: round(100 * float((first[truth == c] == c).mean()), 1)
                                            for c in ("APPROACH", "HOLD", "DIVERT") if (truth == c).any()}})
    return {"oracle_label_counts": labels.value_counts().to_dict(),
            "majority_class_accuracy_%": round(100 * float(labels.value_counts(normalize=True).iloc[0]), 1),
            "oracle_mean_cost_usd": round(float(np.mean([o["cost"] for o in orc.values()]))),
            "agents": rows}


def forecast_accuracy(store, hmm, n: int = 400, seed: int = 11) -> Dict:
    pts = make_scenarios(store, n, C.TRAIN_END, C.TEST_END, seed)
    rec = []
    for sc in pts:
        now = store.latest_metar(sc.dest, sc.start)
        if now is None:
            continue
        fcs = {dm: hmm.forecast(store, sc.dest, sc.start, horizon_steps=8, durations=dm)
               for dm in ("semi-markov", "markov")}
        for k, lead in ((4, "1 h"), (8, "2 h")):
            actual = store.actual_category(sc.dest, fcs["markov"].times[k])
            if actual is None:
                continue
            r = {"lead": lead, "actual": actual, "persistence": int(now["category"])}
            for dm, fc in fcs.items():
                b = np.asarray(fc.beliefs[k])
                r[dm] = int(np.argmax(b))
                r[dm + "_p_ok"] = float(b[: LIFR + 1].sum())
            rec.append(r)
    df = pd.DataFrame(rec)
    out = {}
    for lead, g in df.groupby("lead"):
        ok = g["actual"] <= LIFR
        row = {"n": len(g), "base_rate_landable_%": round(100 * ok.mean(), 1)}
        for name in ("persistence", "markov", "semi-markov"):
            row[f"{name}_category_acc_%"] = round(100 * float((g[name] == g["actual"]).mean()), 1)
            pred_ok = (g[name] <= LIFR) if name == "persistence" else (g[name + "_p_ok"] > 0.5)
            row[f"{name}_landable_acc_%"] = round(100 * float((pred_ok == ok).mean()), 1)
        row["always_landable_acc_%"] = round(100 * float(ok.mean()), 1)
        out[lead] = row
    return out


def main():
    from ..data.store import WeatherStore
    from ..w11_temporal.flight_hmm import WeatherHMM
    store = WeatherStore.load()
    episodes = pd.read_csv(C.REPORTS / "backtest_episodes.csv")
    res = {"decision": decision_accuracy(store, episodes)}
    print(json.dumps(res["decision"], indent=1))
    res["forecast"] = forecast_accuracy(store, WeatherHMM.load_or_fit(store))
    print(json.dumps(res["forecast"], indent=1))
    (C.REPORTS / "accuracy.json").write_text(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
