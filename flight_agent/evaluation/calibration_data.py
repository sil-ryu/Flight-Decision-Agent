"""Training data for the W12 hold calibration (training months only, parallel).

For every training-month scenario in which holding is allowed, record what the
*uncalibrated* agent believes and what actually happened:

    p_hold      planner's P(land at the destination | hold now, then follow its policy)
    landed      replay: force HOLD now, let the agent fly the rest -> did it land there?
    cost_hold / cost_divert / cost_agent   replayed costs of HOLD-first, DIVERT-now, and the
                agent's own first action (each followed by the agent), for offline checks
    day         storm day (UTC date) - the grouping unit for cross-validation

This is the expensive part of the calibration (several agent decisions per scenario),
so it runs in a process pool: `--workers` on the HPC compute node.

    python -m flight_agent.evaluation.calibration_data --n 1200 --workers 12
"""
from __future__ import annotations

import argparse
import os
import time
from multiprocessing import get_context
from typing import Dict, List, Optional

import pandas as pd

from .. import config as C

_AGENT = None


def _init_worker(model_file: Optional[str] = None):
    """Each worker builds its own agent.  model_file: pickled {hmm, bn, freezing} from the
    running training pipeline (whose models are not on disk until every stage succeeds)."""
    global _AGENT
    import pickle
    from ..agent import FlightDecisionAgent
    from ..w12_decisions.calibration import HoldCalibration
    models = {}
    if model_file:
        with open(model_file, "rb") as fh:
            models = pickle.load(fh)
    _AGENT = FlightDecisionAgent(hmm=models.get("hmm"), bn=models.get("bn"), blm_hazard=models.get("blm_hazard"))
    if models.get("freezing") is not None:
        _AGENT.freezing = models["freezing"]
    _AGENT.hold_calibration = HoldCalibration()          # always learn from the raw probability


def _one(args) -> Optional[Dict]:
    dest, start, fuel = args
    from ..agent import FlightSituation
    from ..planning.flight_model import HOLD
    from ..w01_agents.agents import UtilityBasedAgent
    from ..w01_agents.environment import FlightEnvironment, Scenario
    from .jev_pilot import _FirstThen
    a = _AGENT
    d = a.decide(FlightSituation(dest, pd.Timestamp(start), holding_fuel_min=fuel))
    if HOLD not in d.q_values or not d.permitted.get(HOLD, False):
        return None
    program = UtilityBasedAgent(a)
    sc = Scenario(dest, start, fuel)
    ep_hold = FlightEnvironment(a.store, sc).run(_FirstThen(HOLD, program))
    cost_divert = FlightEnvironment(a.store, sc).run(_FirstThen("DIVERT", program)).cost
    cost_agent = (ep_hold.cost if d.action == HOLD else cost_divert if d.action == "DIVERT"
                  else FlightEnvironment(a.store, sc).run(_FirstThen(d.action, program)).cost)
    out = d.details["decision_model"]["outcomes"]
    return {"dest": dest, "start": str(start), "fuel": fuel, "day": str(pd.Timestamp(start).date()),
            "agent": d.action, "approach_banned": not d.permitted.get("APPROACH", True),
            "category": d.details["percepts"]["metar_category"],
            "freezing": "freezing_precip" in d.details,
            "p_hold": out[HOLD]["p_land_destination"],
            "ce_hold": d.certainty_equivalent_cost[HOLD], "ce_divert": d.certainty_equivalent_cost.get("DIVERT"),
            "landed": int(ep_hold.outcome == "LANDED"), "hold_outcome": ep_hold.outcome,
            "cost_hold": ep_hold.cost, "cost_divert": cost_divert, "cost_agent": cost_agent}


def collect(n: int = 1200, seed: int = 41, workers: int = 1, progress=None, stage: str = "w12_calibration",
            echo=print, model_file: Optional[str] = None) -> pd.DataFrame:
    from ..data.store import WeatherStore
    from ..progress import emit
    from .backtest import make_scenarios
    store = WeatherStore.load()
    scs = make_scenarios(store, n, store.period[0], C.TRAIN_END, seed)
    jobs = [(s.dest, str(s.start), int(s.holding_fuel_min)) for s in scs]
    rows: List[Dict] = []
    t = time.time()
    if workers > 1:
        with get_context("spawn").Pool(workers, initializer=_init_worker, initargs=(model_file,)) as pool:
            for i, r in enumerate(pool.imap_unordered(_one, jobs, chunksize=4), 1):
                if r:
                    rows.append(r)
                if i % 25 == 0 or i == len(jobs):
                    emit(progress, "step", stage, done=i, total=len(jobs), item=f"{len(rows)} usable")
                    if echo and i % 100 == 0:
                        echo(f"  {i}/{len(jobs)} scenarios, {len(rows)} usable, {time.time() - t:.0f} s")
    else:
        _init_worker(model_file)
        for i, j in enumerate(jobs, 1):
            r = _one(j)
            if r:
                rows.append(r)
            if i % 25 == 0 or i == len(jobs):
                emit(progress, "step", stage, done=i, total=len(jobs), item=f"{len(rows)} usable")
    df = pd.DataFrame(rows).sort_values(["start", "dest"]).reset_index(drop=True)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1200)
    ap.add_argument("--seed", type=int, default=41)
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 1)))
    ap.add_argument("--out", default=str(C.MODEL_DIR / "calibration_data.csv"))
    a = ap.parse_args(argv)
    df = collect(a.n, a.seed, a.workers)
    df.to_csv(a.out, index=False)
    print(f"{len(df)} usable scenarios -> {a.out}; landed after HOLD: {df['landed'].mean():.3f}")


if __name__ == "__main__":
    main()
