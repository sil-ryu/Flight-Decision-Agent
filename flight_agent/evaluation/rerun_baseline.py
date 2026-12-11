"""Re-run one baseline agent on the scenarios of an existing backtest, and re-score it.

Used after fixing a baseline: the baselines read only the weather store (no fitted models), so a fixed
baseline can be re-run on exactly the scenarios of a finished evaluation without re-running the other agents.
Before replacing anything, the simple-reflex agent is re-run as a control and must reproduce its stored rows
exactly; otherwise nothing is written.

Updates, in C.REPORTS (FLIGHT_REPORTS_DIR): backtest_episodes.csv (that agent's rows), backtest_summary.json
and backtest_report.md (that agent's summary and the holding analysis), the "decision" part of accuracy.json,
and evaluation_harness.json/.md (re-run in full; this logs a test look like any harness run).

    python -m flight_agent.evaluation.rerun_baseline --agent "model-based reflex" --note "..."
"""
from __future__ import annotations

import argparse
import json
import time

import pandas as pd

from .. import config as C
from ..w01_agents.agents import GoalBasedAgent, ModelBasedReflexAgent, SimpleReflexAgent
from ..w01_agents.environment import Scenario
from .backtest import holding_analysis, render_markdown, run_agent, summarise

BASELINES = {a.name: a for a in (SimpleReflexAgent, ModelBasedReflexAgent, GoalBasedAgent)}
CONTROL = SimpleReflexAgent.name


def main(argv=None) -> None:
    from ..data.store import WeatherStore
    from . import accuracy, harness
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True, choices=sorted(BASELINES))
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)

    path = C.REPORTS / "backtest_episodes.csv"
    eps = pd.read_csv(path)
    agents_order = list(dict.fromkeys(eps["agent"]))
    ref = eps[eps["agent"] == CONTROL].reset_index(drop=True)
    scenarios = [Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel)) for r in ref.itertuples()]
    store = WeatherStore.load()
    print(f"{path}: {len(scenarios)} scenarios")

    def rerun(name):
        t = time.perf_counter()
        df = run_agent(store, BASELINES[name](), scenarios)
        df["start"] = ref["start"].to_numpy()          # keep the stored timestamp text, so keys still match
        return df.assign(agent=name), round(time.perf_counter() - t, 1)

    ctrl, _ = rerun(CONTROL)
    cols = ["dest", "start", "fuel", "actions", "outcome", "alternate", "held_min", "missed", "cost"]
    norm = lambda d: d[cols].astype(object).where(d[cols].notna(), "").astype(str)   # None and NaN alike
    same = (norm(ctrl).to_numpy() == norm(ref).to_numpy()).all()
    if not same:
        raise SystemExit("control run of the simple-reflex agent does not reproduce the stored rows: nothing written")
    print("control reproduced exactly")

    new, secs = rerun(a.agent)
    old = eps[eps["agent"] == a.agent].reset_index(drop=True)
    changed = int((new["actions"].to_numpy() != old["actions"].to_numpy()).sum())
    print(f"{a.agent}: actions differ in {changed} scenarios; mean cost "
          f"{old['cost'].mean():,.0f} -> {new['cost'].mean():,.0f}")
    eps = pd.concat([eps[eps["agent"] != a.agent], new])
    eps["agent"] = pd.Categorical(eps["agent"], agents_order, ordered=True)
    eps = eps.sort_values("agent", kind="stable")
    eps["agent"] = eps["agent"].astype(str)
    eps.to_csv(path, index=False)

    summ_path = C.REPORTS / "backtest_summary.json"
    rep = json.loads(summ_path.read_text())
    rep["results"][a.agent] = {**summarise(new), "seconds": secs}
    rep["holding"] = holding_analysis(eps)
    rep.setdefault("reruns", []).append({"agent": a.agent, "time": str(pd.Timestamp.now()),
                                        "scenarios_with_changed_actions": changed, "note": a.note})
    summ_path.write_text(json.dumps(rep, indent=2, default=str))
    (C.REPORTS / "backtest_report.md").write_text(render_markdown(rep))

    acc_path = C.REPORTS / "accuracy.json"
    acc = json.loads(acc_path.read_text()) if acc_path.exists() else {}
    acc["decision"] = accuracy.decision_accuracy(store, eps)
    acc_path.write_text(json.dumps(acc, indent=2, default=str))

    harness.main(["--episodes", str(path), "--out", str(C.REPORTS / "evaluation_harness"), "--note", a.note])


if __name__ == "__main__":
    main()
