"""Robustness analyses requested in review.  Run from the repository root:

    .venv/Scripts/python.exe paper/figures/robustness.py

Reads only committed reports (per-flight costs in reports/final_eval/*/backtest_episodes.csv, the pooled
summary, the JEV pilot rows) and writes paper/figures/robustness.json.  Storm day = calendar date of the
scenario start, as in flight_agent/evaluation/harness.py; intervals are storm-day block bootstraps with the
harness's own function.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from flight_agent.evaluation.harness import block_bootstrap  # noqa: E402

REP = ROOT / "reports"
FOLDS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25"]
FULL = "utility-based (full agent)"
BASE = ["simple reflex", "model-based reflex", "goal-based (TAF)", "learning (tuned thresholds)"]
EMERG_COST = 2_000_000


def episodes(fold: str) -> pd.DataFrame:
    e = pd.read_csv(REP / "final_eval" / fold / "backtest_episodes.csv")
    e["key"] = e["dest"] + "|" + e["start"].astype(str) + "|" + e["fuel"].astype(str)
    e["day"] = pd.to_datetime(e["start"]).dt.date.astype(str)
    e["fold"] = fold
    return e


def wide(e: pd.DataFrame, col: str) -> pd.DataFrame:
    return e[e["agent"].isin(BASE + [FULL])].pivot(index="key", columns="agent", values=col)


def paired(cost: pd.DataFrame, day: pd.Series, keys) -> dict:
    out = {}
    for b in BASE:
        d = (cost.loc[keys, b] - cost.loc[keys, FULL]).to_numpy(float)
        out[b] = block_bootstrap(d, day.loc[keys].to_numpy())
    return out


def main() -> None:
    res: dict = {"per_fold": {}, "pooled": {}}
    frames = []
    for f in FOLDS + ["headline"]:
        e = episodes(f)
        if f != "headline":
            frames.append(e)
        cost, outc = wide(e, "cost"), wide(e, "outcome")
        day = e.drop_duplicates("key").set_index("key")["day"]
        emerg = outc.eq("EMERGENCY").any(axis=1)
        common = cost.index[~emerg]
        res["per_fold"][f] = {"n": int(len(cost)), "emergency_scenarios": int(emerg.sum()),
                              "baseline_minus_agent_common": paired(cost, day, common)}
    # pooled rolling origin
    e = pd.concat(frames)
    e["key"] = e["fold"] + "|" + e["key"]
    cost, outc = wide(e, "cost"), wide(e, "outcome")
    day = e.drop_duplicates("key").set_index("key")["day"]
    emerg = outc.eq("EMERGENCY").any(axis=1)
    common = cost.index[~emerg]
    p = res["pooled"]
    p["n"] = int(len(cost))
    p["emergency_scenarios"] = int(emerg.sum())
    p["baseline_minus_agent_common"] = paired(cost, day, common)
    # trivial scenarios: every agent (baselines and the agent) has the same cost
    same = cost.nunique(axis=1).eq(1)
    p["scenarios_all_agents_same_cost"] = int(same.sum())
    p["scenarios_all_agents_zero_cost"] = int((cost == 0).all(axis=1).sum())
    p["scenarios_where_agents_differ"] = int((~same).sum())
    p["storm_days_where_agents_differ"] = int(day.loc[cost.index[~same]].nunique())
    # emergency-cost sensitivity: replace the $2M placeholder by X; at what X does each baseline tie the agent?
    em_keys = cost.index[emerg]
    sens = {}
    for b in BASE:
        d_common = (cost.loc[common, b] - cost.loc[common, FULL]).sum()
        is_em = outc.loc[em_keys, b].eq("EMERGENCY")
        resid = (cost.loc[em_keys, b] - EMERG_COST * is_em).sum()          # baseline cost without the placeholder
        agent_em = cost.loc[em_keys, FULL].sum()
        n_em = int(is_em.sum())
        # total diff(X) = d_common + resid + n_em*X - agent_em ; tie at X*
        x_star = (agent_em - resid - d_common) / n_em if n_em else None
        sens[b] = {"emergencies": n_em, "agent_cost_on_those_scenarios": round(float(agent_em / max(1, len(em_keys)))),
                   "break_even_emergency_cost_usd": round(float(x_star)) if x_star is not None else None}
    p["emergency_cost_sensitivity"] = sens
    # all 1,000 scenarios with the $2M placeholder removed (emergency scenarios keep their other costs)
    cost0 = cost.copy()
    for b in BASE + [FULL]:
        cost0[b] = cost0[b] - EMERG_COST * outc[b].eq("EMERGENCY")
    p["baseline_minus_agent_placeholder_zero"] = paired(cost0, day, cost0.index)
    # decisions that differ from the agent, per baseline (any difference in cost)
    p["scenarios_cost_differs_from_agent"] = {b: int((cost[b] != cost[FULL]).sum()) for b in BASE}
    # freezing precipitation at the start (latest destination METAR at the scenario start, precip class 3 =
    # FZRA/FZDZ/PL); needs the local weather store, so it is skipped if the store is missing
    store = ROOT / "dataset" / "data" / "processed" / "store_v7.pkl"
    if store.exists():
        import pickle
        metar = pickle.load(open(store, "rb"))[0]
        by = {s: g.sort_values("time") for s, g in metar.groupby("station")}
        sc = e.drop_duplicates("key").set_index("key").loc[cost.index]
        fz = pd.Series([int(by[r.dest][by[r.dest]["time"] <= pd.Timestamp(r.start)].iloc[-1]["precip"]) == 3
                        for r in sc.itertuples()], index=cost.index)
        no_fz = cost.index[~fz]
        share = {}
        for b in BASE:
            d = cost.loc[common, b] - cost.loc[common, FULL]
            share[b] = round(float(d[fz.loc[common]].sum() / d.sum()), 3)
        p["freezing_start"] = {"scenarios": int(fz.sum()), "of_which_emergency": int((fz & emerg).sum()),
                               "share_of_common_lead": share,
                               "baseline_minus_agent_without_freezing_start": paired(cost, day, no_fz),
                               "n_without": int(len(no_fz))}
    # agent outcomes on the emergency scenarios
    p["agent_on_emergency_scenarios"] = outc.loc[em_keys, FULL].value_counts().to_dict()

    # multiplicity: Holm over the four pooled decision ablations
    summ = json.loads((REP / "rolling_origin" / "summary.json").read_text())["pooled_rolling"]
    abl = {q["agent"]: q["regret_diff_usd"] for q in summ["paired_vs_reference"] if "ablation" in q["agent"]}
    names = sorted(abl, key=lambda k: abl[k]["p_bootstrap"])
    m = len(names)
    holm, running = {}, 0.0
    for i, k in enumerate(names):
        running = max(running, min(1.0, (m - i) * abl[k]["p_bootstrap"]))
        holm[k] = {"p": abl[k]["p_bootstrap"], "holm_p": round(running, 4)}
    res["ablation_multiplicity_pooled"] = holm

    # JEV pilot: uncertainty on the probability comparison (decisions grouped by day)
    d = pd.read_csv(REP / "jev_pilot" / "pilot_rows.csv")
    d["day"] = pd.to_datetime(d["start"]).dt.date.astype(str)
    y = d["truth_landable"].astype(int).to_numpy()
    pa = np.clip(d["agent_p_land_if_hold"].to_numpy(float), 1e-4, 1 - 1e-4)
    pj = np.clip(d["jev_p_improve"].to_numpy(float), 1e-4, 1 - 1e-4)

    def auc(p, t):
        pos, neg = p[t == 1], p[t == 0]
        if len(pos) == 0 or len(neg) == 0:
            return np.nan
        gt = (pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()
        return float(gt)

    def ll(p, t):
        return float(-np.mean(t * np.log(p) + (1 - t) * np.log(1 - p)))

    rng = np.random.default_rng(0)
    days = d["day"].to_numpy()
    uniq = np.unique(days)
    idx = {u: np.flatnonzero(days == u) for u in uniq}
    da, dl = [], []
    for _ in range(5000):
        s = np.concatenate([idx[u] for u in rng.choice(uniq, len(uniq))])
        a_j, a_a = auc(pj[s], y[s]), auc(pa[s], y[s])
        if not np.isnan(a_j) and not np.isnan(a_a):
            da.append(a_j - a_a)
        dl.append(ll(pj[s], y[s]) - ll(pa[s], y[s]))
    res["jev_pilot"] = {
        "n": int(len(d)), "days": int(len(uniq)),
        "auc_agent": round(auc(pa, y), 3), "auc_jev": round(auc(pj, y), 3),
        "auc_diff_jev_minus_agent_ci95": [round(float(x), 3) for x in np.percentile(da, [2.5, 97.5])],
        "logloss_agent": round(ll(pa, y), 3), "logloss_jev": round(ll(pj, y), 3),
        "logloss_diff_jev_minus_agent_ci95": [round(float(x), 3) for x in np.percentile(dl, [2.5, 97.5])],
        "agent_p_below_1pct": int((d["agent_p_land_if_hold"] < 0.01).sum()),
        "agent_p_below_1pct_landable": int(((d["agent_p_land_if_hold"] < 0.01) & (y == 1)).sum()),
    }
    out = Path(__file__).resolve().parent / "robustness.json"
    out.write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
