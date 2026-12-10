"""Historical backtest: every agent type replayed through the real winter 2025-26.

Protocol (no look-ahead):
  * models (HMM, BN) are learned on Nov-Jan only (config.TRAIN_END);
  * the learning agent's thresholds are tuned by local search on TRAINING scenarios;
  * all agents are compared on TEST scenarios from Feb-Mar;
  * ablation: the full agent is also run with first-order Markov weather durations, and both
    duration models' forecasts are scored on Feb-Mar (calibration by age of the bad weather);
  * a scenario = an aircraft at the approach fix of an airport whose latest report is
    LIFR or below minimums (the uncertain cases where wait-vs-reroute matters), with a
    random amount of discretionary holding fuel.

Run:  python -m flight_agent backtest --n-test 120 --n-train 100
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import asdict
from typing import Callable, Dict, List

import numpy as np
import pandas as pd

from .. import config as C
from ..progress import Progress, Throttle, emit
from ..w01_agents.agents import (GoalBasedAgent, LearningAgent, ModelBasedReflexAgent,
                                 SimpleReflexAgent, ThresholdParams, UtilityBasedAgent)
from ..w01_agents.environment import FlightEnvironment, Scenario
from ..w03_beyond.local_search import (genetic_algorithm, hill_climbing, local_beam_search,
                                       random_restart_hill_climbing, simulated_annealing, exp_schedule)

FUEL_CHOICES = [20, 30, 45, 60, 90]
GRID = {"approach_min_p": [round(float(x), 2) for x in np.arange(0.30, 0.96, 0.05)],
        "hold_min_p_improve": [round(float(x), 2) for x in np.arange(0.05, 0.96, 0.05)],
        "max_hold_min": [15, 30, 45, 60, 75, 90]}
KEYS = list(GRID)


def make_scenarios(store, n: int, start, end, seed: int = 0) -> List[Scenario]:
    rng = random.Random(seed)
    m = store.metar
    m = m[(m["time"] >= pd.Timestamp(start)) & (m["time"] < pd.Timestamp(end)) & (m["category"] >= 3)]
    # one candidate per station-hour so long fog events do not dominate
    m = m.assign(hour=m["time"].dt.floor("h")).drop_duplicates(["station", "hour"])
    idx = rng.sample(range(len(m)), min(n, len(m)))
    out = []
    for i in sorted(idx):
        r = m.iloc[i]
        out.append(Scenario(r["station"], r["time"] + pd.Timedelta(minutes=rng.choice([1, 5, 10])),
                            holding_fuel_min=rng.choice(FUEL_CHOICES)))
    return out


def run_agent(store, agent, scenarios: List[Scenario], on_episode: Callable[[int], None] = None) -> pd.DataFrame:
    rows = []
    for i_sc, sc in enumerate(scenarios):
        if on_episode is not None:
            on_episode(i_sc)
        if hasattr(agent, "reset"):
            agent.reset()
        ep = FlightEnvironment(store, sc).run(agent)
        rows.append({"dest": sc.dest, "start": sc.start, "fuel": sc.holding_fuel_min,
                     "actions": "-".join(a[0] for a in ep.actions), "outcome": ep.outcome,
                     "alternate": ep.alternate, "held_min": ep.held_min, "missed": ep.missed,
                     "cost": ep.cost})
    return pd.DataFrame(rows)


def summarise(df: pd.DataFrame) -> Dict:
    return {"scenarios": len(df),
            "mean_cost_usd": round(df["cost"].mean(), 0),
            "median_cost_usd": round(df["cost"].median(), 0),
            "landed_at_destination_%": round(100 * (df["outcome"] == "LANDED").mean(), 1),
            "diverted_%": round(100 * df["outcome"].str.startswith("DIVERTED").mean(), 1),
            "second_diversion_%": round(100 * (df["outcome"] == "DIVERTED2").mean(), 1),
            "emergency_%": round(100 * (df["outcome"] == "EMERGENCY").mean(), 2),
            "missed_approaches_per_flight": round(df["missed"].mean(), 2),
            "mean_hold_min": round(df["held_min"].mean(), 1)}


# --------------------------------------------------------------------------- learning element
def tune_thresholds(store, decision_agent, scenarios: List[Scenario], seed: int = 0,
                    progress: Progress = None) -> Dict:
    """Week 3 local search over the threshold policy; objective = mean replayed cost.
    With `progress`, every objective evaluation is reported (algorithm, cost, best so far)."""
    learner = LearningAgent(decision_agent)
    cache: Dict[tuple, float] = {}
    current = {"alg": None, "evals": 0, "best": -np.inf}

    def value(state: tuple) -> float:
        fresh = state not in cache
        if fresh:
            learner.params = ThresholdParams(*[GRID[k][i] for k, i in zip(KEYS, state)])
            cache[state] = -run_agent(store, learner, scenarios)["cost"].mean()
        if progress is not None:
            current["evals"] += 1
            current["best"] = max(current["best"], cache[state])
            emit(progress, "metric", "tuning", name="search_eval", algorithm=current["alg"],
                 eval=current["evals"], cost=-cache[state], best_cost=-current["best"], fresh=fresh,
                 params=ThresholdParams(*[GRID[k][i] for k, i in zip(KEYS, state)]).as_tuple(),
                 distinct=len(cache))
        return cache[state]

    def begin(name):
        current.update(alg=name, evals=0, best=-np.inf)
        emit(progress, "log", "tuning", msg=f"{name} started")

    def neighbours(state):
        out = []
        for d in range(len(KEYS)):
            for step in (-1, 1):
                j = state[d] + step
                if 0 <= j < len(GRID[KEYS[d]]):
                    out.append(state[:d] + (j,) + state[d + 1:])
        return out

    def random_state(rng):
        return tuple(rng.randrange(len(GRID[k])) for k in KEYS)

    def random_neighbour(state, rng):
        return rng.choice(neighbours(state))

    start = (GRID["approach_min_p"].index(0.5), GRID["hold_min_p_improve"].index(0.3), 2)
    runs = {
        "hill_climbing": lambda: hill_climbing(start, neighbours, value),
        "random_restart_hc": lambda: random_restart_hill_climbing(random_state, neighbours, value, restarts=4, seed=seed),
        "simulated_annealing": lambda: simulated_annealing(start, random_neighbour, value,
                                                           schedule=exp_schedule(k=2_000, lam=0.06, limit=120), seed=seed),
        "local_beam": lambda: local_beam_search(3, random_state, neighbours, value, max_steps=15, seed=seed),
        "genetic_algorithm": lambda: genetic_algorithm(random_state, value,
                                                       lambda i, rng: rng.randrange(len(GRID[KEYS[i]])),
                                                       pop_size=12, generations=10, seed=seed),
    }
    results = {}
    t = time.perf_counter()
    emit(progress, "start", "tuning", total=len(runs), algorithms=list(runs))
    for i, (name, run) in enumerate(runs.items()):
        begin(name)
        results[name] = run()
        emit(progress, "step", "tuning", done=i + 1, total=len(runs), item=name)
    best_name = max(results, key=lambda k: results[k].value)
    best = results[best_name]
    params = ThresholdParams(*[GRID[k][i] for k, i in zip(KEYS, best.state)])
    emit(progress, "metric", "tuning", name="tuning_result", best_algorithm=best_name, params=params.as_tuple(),
         train_cost=-best.value, distinct=len(cache))
    emit(progress, "end", "tuning")
    return {"best_algorithm": best_name, "params": params,
            "table": [{"algorithm": k, "params": ThresholdParams(*[GRID[kk][i] for kk, i in zip(KEYS, r.state)]).as_tuple(),
                       "train_mean_cost": round(-r.value, 0), "evaluations": r.evaluations}
                      for k, r in results.items()],
            "distinct_policies_evaluated": len(cache), "seconds": round(time.perf_counter() - t, 1),
            "all_policy_costs": [-v for v in cache.values()]}


# --------------------------------------------------------------------------- duration-model check
AGE_BINS = [(0, 60, "< 1 h"), (60, 120, "1-2 h"), (120, 10**6, ">= 2 h")]


def duration_model_check(store, hmm, n: int = 600, seed: int = 11, progress: Progress = None,
                         stage: str = "validation", start=None, end=None) -> Dict:
    """Score both duration models' forecasts on test-period LIFR/BLM situations.

    Target: the destination is at or above landing minimums (category <= LIFR) 1 h and 2 h
    later.  Reported per age of the current spell (from the METAR history), because the
    Markov chain's error is age-dependent: too pessimistic for fresh spells, too optimistic
    for old ones.  Log-loss over the 5 categories is the proper score used for calibration."""
    from ..w11_temporal.flight_hmm import DURATION_MODELS
    start, end = start or C.TRAIN_END, end or C.TEST_END
    pts = make_scenarios(store, n, start, end, seed)
    rows = []
    tick = Throttle(progress, stage, len(pts))
    for i_pt, sc in enumerate(pts):
        tick(i_pt + 1)
        fcs = {dm: hmm.forecast(store, sc.dest, sc.start, horizon_steps=8, durations=dm) for dm in DURATION_MODELS}
        age = fcs["semi-markov"].expected_dwell_min(0, int(np.argmax(fcs["semi-markov"].beliefs[0])))
        for k, lead in ((4, "1 h"), (8, "2 h")):
            a = store.actual_category(sc.dest, fcs["markov"].times[k])
            if a is None:
                continue
            for dm, fc in fcs.items():
                p_ok = float(fc.beliefs[k][: C.CATEGORIES.index("LIFR") + 1].sum())
                rows.append({"model": dm, "lead": lead, "age_min": age, "p_ok": p_ok, "ok": float(a <= 3),
                             "logloss": -np.log(fc.beliefs[k][a] + 1e-9)})
    df = pd.DataFrame(rows)
    df["age"] = pd.cut(df["age_min"], [b[0] for b in AGE_BINS] + [AGE_BINS[-1][1]],
                       labels=[b[2] for b in AGE_BINS], right=False)
    df["brier"] = (df["p_ok"] - df["ok"]) ** 2
    table = []
    for (lead, age), g in df.groupby(["lead", "age"], observed=True):
        row = {"lead": lead, "spell age": str(age), "n": int(len(g) / 2),
               "observed P(at/above mins)": round(g["ok"].mean(), 3)}
        for dm in DURATION_MODELS:
            gm = g[g["model"] == dm]
            row[f"{dm} predicted"] = round(gm["p_ok"].mean(), 3)
            row[f"{dm} log-loss"] = round(gm["logloss"].mean(), 3)
        table.append(row)
    overall = {dm: {"log_loss": round(float(df[df["model"] == dm]["logloss"].mean()), 4),
                    "brier_at_or_above_mins": round(float(df[df["model"] == dm]["brier"].mean()), 4)}
               for dm in DURATION_MODELS}
    return {"points": len(pts), "overall": overall, "by_age": table}


# --------------------------------------------------------------------------- main
def run_backtest(store, decision_agent, n_test: int = 120, n_train: int = 100, seed: int = 7,
                 out_dir=None, progress: Callable[[str], None] = print) -> Dict:
    out_dir = out_dir or (C.REPORTS)
    out_dir.mkdir(parents=True, exist_ok=True)
    start, end = store.period[0], C.TEST_END
    train = make_scenarios(store, n_train, start, C.TRAIN_END, seed)
    test = make_scenarios(store, n_test, C.TRAIN_END, end, seed + 1)
    progress(f"{len(train)} training / {len(test)} test scenarios")

    progress("tuning the learning agent with local search (hill climbing, SA, beam, GA)...")
    tuning = tune_thresholds(store, decision_agent, train, seed)
    progress(f"  best: {tuning['best_algorithm']} -> {tuning['params'].as_tuple()}")

    from ..agent import FlightDecisionAgent
    markov_da = FlightDecisionAgent(decision_agent.store, decision_agent.cfg, decision_agent.hmm,
                                    decision_agent.bn, durations="markov")
    markov_agent = UtilityBasedAgent(markov_da)
    markov_agent.name = "utility-based, Markov durations (ablation)"
    agents = [SimpleReflexAgent(), ModelBasedReflexAgent(), GoalBasedAgent(),
              LearningAgent(decision_agent, tuning["params"]), markov_agent]
    # W12 hold calibration ablation: the same agent with the calibration switched the other way
    from ..w12_decisions.calibration import HoldCalibration
    learned = getattr(decision_agent, "learned_hold_calibration", decision_agent.hold_calibration)
    if decision_agent.hold_calibration.active or learned.active:
        alt_da = FlightDecisionAgent(decision_agent.store, decision_agent.cfg, decision_agent.hmm, decision_agent.bn,
                                     blm_hazard=decision_agent.blm_hazard)
        alt_da.freezing = decision_agent.freezing
        if decision_agent.hold_calibration.active:
            alt_da.hold_calibration, label = HoldCalibration(), "uncalibrated"
        else:
            alt_da.hold_calibration, label = learned, "calibrated"
        alt_agent = UtilityBasedAgent(alt_da)
        alt_agent.name = f"utility-based, {label} (ablation)"
        agents.append(alt_agent)
    # W11 covariate hazard ablation: the same agent with the age-only hazard table
    if getattr(decision_agent, "use_covariate_hazard", False):
        age_da = FlightDecisionAgent(decision_agent.store, decision_agent.cfg, decision_agent.hmm, decision_agent.bn,
                                     blm_hazard=decision_agent.blm_hazard)
        age_da.freezing = decision_agent.freezing
        age_da.hold_calibration = decision_agent.hold_calibration
        age_da.use_covariate_hazard = False
        age_agent = UtilityBasedAgent(age_da)
        age_agent.name = "utility-based, age-only durations (ablation)"
        agents.append(age_agent)
    # W10-11 partial pooling ablation: the same agent with one weather model for all airports
    if decision_agent.hmm.use_station_models():
        pool_da = FlightDecisionAgent(decision_agent.store, decision_agent.cfg, decision_agent.hmm.without_station_models(),
                                      decision_agent.bn, blm_hazard=decision_agent.blm_hazard)
        pool_da.freezing = decision_agent.freezing
        pool_da.hold_calibration = decision_agent.hold_calibration
        pool_da.use_covariate_hazard = decision_agent.use_covariate_hazard
        pool_agent = UtilityBasedAgent(pool_da)
        pool_agent.name = "utility-based, pooled weather model (ablation)"
        agents.append(pool_agent)
    # W10-11 partial pooling, the other way: the airport models are fitted but switched off by default
    elif getattr(decision_agent.hmm, "station_T15", None):
        ap_da = FlightDecisionAgent(decision_agent.store, decision_agent.cfg, decision_agent.hmm.with_station_models(),
                                    decision_agent.bn, blm_hazard=decision_agent.blm_hazard)
        ap_da.freezing = decision_agent.freezing
        ap_da.hold_calibration = decision_agent.hold_calibration
        ap_da.use_covariate_hazard = decision_agent.use_covariate_hazard
        ap_agent = UtilityBasedAgent(ap_da)
        ap_agent.name = "utility-based, airport weather models (ablation)"
        agents.append(ap_agent)
    # W10-11 conditioned transitions ablation: the same agent with rows that ignore the current conditions
    if decision_agent.hmm.use_transition_model():
        ut_da = FlightDecisionAgent(decision_agent.store, decision_agent.cfg, decision_agent.hmm.without_transition_model(),
                                    decision_agent.bn, blm_hazard=decision_agent.blm_hazard)
        ut_da.freezing = decision_agent.freezing
        ut_da.hold_calibration = decision_agent.hold_calibration
        ut_da.use_covariate_hazard = decision_agent.use_covariate_hazard
        ut_agent = UtilityBasedAgent(ut_da)
        ut_agent.name = "utility-based, unconditioned transitions (ablation)"
        agents.append(ut_agent)
    # W3/W12 policy tuning ablation: the same agent with the default risk tolerance and no hold penalty
    if getattr(decision_agent, "policy", None):
        from dataclasses import replace
        untuned = replace(decision_agent.cfg, costs=C.CostModel())
        un_da = FlightDecisionAgent(decision_agent.store, untuned, decision_agent.hmm, decision_agent.bn,
                                    blm_hazard=decision_agent.blm_hazard)
        un_da.freezing = decision_agent.freezing
        un_da.hold_calibration = decision_agent.hold_calibration
        un_da.use_covariate_hazard = decision_agent.use_covariate_hazard
        un_agent = UtilityBasedAgent(un_da)
        un_agent.name = "utility-based, untuned settings (ablation)"
        agents.append(un_agent)
    agents.append(UtilityBasedAgent(decision_agent))
    results, frames = {}, []
    for ag in agents:
        t = time.perf_counter()
        df = run_agent(store, ag, test)
        results[ag.name] = {**summarise(df), "seconds": round(time.perf_counter() - t, 1)}
        frames.append(df.assign(agent=ag.name))
        progress(f"  {ag.name:28s} mean cost ${results[ag.name]['mean_cost_usd']:>9,.0f}  "
                 f"landed {results[ag.name]['landed_at_destination_%']:5.1f}%  "
                 f"emergency {results[ag.name]['emergency_%']:.2f}%")
    progress("scoring Markov vs semi-Markov forecasts on the test months...")
    dcheck = duration_model_check(store, decision_agent.hmm)
    progress(f"  log-loss {dcheck['overall']}")
    all_df = pd.concat(frames)
    all_df.to_csv(out_dir / "backtest_episodes.csv", index=False)
    report = {"generated": str(pd.Timestamp.now()), "train_period": [str(start), C.TRAIN_END],
              "test_period": [C.TRAIN_END, str(end)], "results": results,
              "tuning": {**tuning, "params": asdict(tuning["params"])},
              "duration_model_check": dcheck, "holding": holding_analysis(all_df),
              "hazard": {"categories": C.CATEGORIES, "dwell_buckets_min": ["<60", "60-120", "120-240", ">=240"],
                         "semi_markov": np.round(decision_agent.hmm.hazard, 4).tolist(),
                         "markov": np.round(decision_agent.hmm.markov_hazard(), 4).tolist()},
              "cost_model": asdict(C.CostModel())}
    (out_dir / "backtest_summary.json").write_text(json.dumps(report, indent=2, default=str))
    (out_dir / "backtest_report.md").write_text(render_markdown(report))
    return report


def holding_analysis(df: pd.DataFrame) -> Dict:
    """How often each agent held and then diverted anyway (the wasted-hold pattern)."""
    out = {}
    for name, g in df.groupby("agent"):
        held = g["held_min"] > 0
        wasted = held & g["outcome"].str.startswith("DIVERTED")
        out[name] = {"held_%": round(100 * held.mean(), 1),
                     "held_then_diverted_%": round(100 * wasted.mean(), 1),
                     "minutes_held_before_diverting": int(g.loc[wasted, "held_min"].sum())}
    return out


def render_markdown(rep: Dict) -> str:
    lines = ["# Backtest: wait-or-reroute agents on the real winter 2025-26", "",
             f"Train (models + tuning): {rep['train_period'][0]} to {rep['train_period'][1]}  ",
             f"Test (all numbers below): {rep['test_period'][0]} to {rep['test_period'][1]}", "",
             "Scenarios start at an airport whose latest report is LIFR or below minimums; outcomes are "
             "decided by the weather that was actually observed afterwards.", "",
             "| agent | mean cost $ | median $ | landed at dest % | diverted % | 2nd diversion % | "
             "emergency % | missed/flight | mean hold min |", "|---|---|---|---|---|---|---|---|---|"]
    for name, r in rep["results"].items():
        lines.append(f"| {name} | {r['mean_cost_usd']:,.0f} | {r['median_cost_usd']:,.0f} | "
                     f"{r['landed_at_destination_%']} | {r['diverted_%']} | {r['second_diversion_%']} | "
                     f"{r['emergency_%']} | {r['missed_approaches_per_flight']} | {r['mean_hold_min']} |")
    if "holding" in rep:
        lines += ["", "## Hold-then-divert (holding that did not pay off)", "",
                  "| agent | held % | held then diverted % | minutes held before diverting (all flights) |",
                  "|---|---|---|---|"]
        for name, r in rep["holding"].items():
            lines.append(f"| {name} | {r['held_%']} | {r['held_then_diverted_%']} | {r['minutes_held_before_diverting']} |")
    if "duration_model_check" in rep:
        dc = rep["duration_model_check"]
        hz = rep["hazard"]
        lines += ["", "## Weather durations: semi-Markov vs first-order Markov", "",
                  "Learned P(category changes in the next 15 min | how long it has lasted), training months:", "",
                  "| category | Markov (any age) | " + " | ".join(f"semi, {b} min" for b in hz["dwell_buckets_min"]) + " |",
                  "|---|---|" + "---|" * len(hz["dwell_buckets_min"])]
        for i, c in enumerate(hz["categories"]):
            lines.append(f"| {c} | {hz['markov'][i]:.3f} | " + " | ".join(f"{x:.3f}" for x in hz["semi_markov"][i]) + " |")
        lines += ["", f"Forecast check on {dc['points']} LIFR/BLM situations in the test months "
                  "(target: at or above landing minimums 1 h / 2 h later):", "",
                  "| lead | spell age | n | observed | Markov predicted | semi-Markov predicted | "
                  "Markov log-loss | semi-Markov log-loss |", "|---|---|---|---|---|---|---|---|"]
        for r in dc["by_age"]:
            lines.append(f"| {r['lead']} | {r['spell age']} | {r['n']} | {r['observed P(at/above mins)']} | "
                         f"{r['markov predicted']} | {r['semi-markov predicted']} | {r['markov log-loss']} | "
                         f"{r['semi-markov log-loss']} |")
        lines += ["", "Overall: " + "; ".join(f"{k}: log-loss {v['log_loss']}, Brier {v['brier_at_or_above_mins']}"
                                             for k, v in dc["overall"].items())]
    lines += ["", "## Learning agent: local search over threshold policies (training scenarios)", "",
              "| algorithm | (approach p, hold p, max hold) | train mean cost $ | evaluations |", "|---|---|---|---|"]
    for row in rep["tuning"]["table"]:
        lines.append(f"| {row['algorithm']} | {row['params']} | {row['train_mean_cost']:,.0f} | {row['evaluations']} |")
    lines += ["", f"Selected: **{rep['tuning']['best_algorithm']}** -> {rep['tuning']['params']}", "",
              "Cost model (assumptions, USD): " + ", ".join(f"{k}={v:,.0f}" for k, v in rep["cost_model"].items())]
    return "\n".join(lines) + "\n"
