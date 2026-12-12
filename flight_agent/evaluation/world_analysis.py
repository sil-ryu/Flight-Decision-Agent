"""Apply the committed analysis plan (reports/world_eval/ANALYSIS_PLAN.md) to the world_eval runs.

Reads reports/world_eval/<run>/<fold>/episodes.csv for the runs strict, realistic, realistic_x0.8 and realistic_x1.2,
and writes reports/world_eval/summary.json and summary.md.

    python -m flight_agent.evaluation.world_analysis
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from .. import config as C
from .harness import block_bootstrap, cvar

ROOT = C.ROOT / "reports" / "world_eval" / os.getenv("WORLD_EVAL_SUBDIR", "")
FOLDS = ["headline", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25"]
AGENT = "utility-based (full agent)"
PRIMARY = "rule-book goal-based (TAF)"
SECONDARY = [("realistic", "rule-book reflex"), ("realistic", "simple reflex"), ("realistic", "model-based reflex"),
             ("realistic", "goal-based (TAF)"), ("realistic", "utility-based, strict rules (ablation)"),
             ("realistic", "utility-based, expert BN below minimums (ablation)"),
             ("strict", "rule-book goal-based (TAF)"), ("strict", "rule-book reflex")]
KEY = ["fold", "dest", "start", "fuel"]


def load(run: str) -> pd.DataFrame:
    frames = []
    for f in FOLDS:
        p = ROOT / run / f / "episodes.csv"
        if p.exists():
            frames.append(pd.read_csv(p).assign(fold=f))
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["regret"] = df["cost"] - df["oracle_cost"]
    df["block"] = df["fold"] + "|" + df["day"]
    return df


def paired(df: pd.DataFrame, baseline: str, mask=None) -> dict:
    a = df[df["agent"] == AGENT].set_index(KEY)
    b = df[df["agent"] == baseline].set_index(KEY)
    j = a[["regret", "block"]].join(b[["regret"]], rsuffix="_b", how="inner")
    if mask is not None:
        j = j[mask.reindex(j.index).fillna(False).to_numpy()]
    diff = (j["regret_b"] - j["regret"]).to_numpy()
    if len(diff) == 0:
        return {"n": 0}
    return {"n": int(len(diff)), **block_bootstrap(diff, j["block"].to_numpy())}


def holm(ps: list) -> list:
    order = np.argsort(ps)
    m, adj, running = len(ps), [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))
        adj[i] = running
    return adj


def fallback_touched(df: pd.DataFrame) -> pd.Series:
    """Flights whose destination had a below-CAT-I or freezing report with no scheduled traffic during the flight,
    not decided by persistence either: the simulator's table decided it."""
    av = pd.read_parquet(C.PROCESSED / "airport_availability.parquet",
                         columns=["station", "time", "below_mins", "freezing", "n_due", "open_inferred"])
    av = av[(av["below_mins"].astype(bool) | av["freezing"]) & (av["n_due"] == 0) & av["open_inferred"].isna()]
    by = {s: np.sort(g["time"].to_numpy()) for s, g in av.groupby("station")}
    sc = df.drop_duplicates(KEY)[KEY].copy()
    t0 = pd.to_datetime(sc["start"]).to_numpy()
    t1 = (pd.to_datetime(sc["start"]) + pd.to_timedelta(sc["fuel"] + 60, unit="m")).to_numpy()
    hit = []
    for d, a, b in zip(sc["dest"], t0, t1):
        ts = by.get(d, np.array([], dtype="datetime64[ns]"))
        hit.append(np.searchsorted(ts, b) > np.searchsorted(ts, a - np.timedelta64(90, "m")))
    return pd.Series(hit, index=pd.MultiIndex.from_frame(sc))


def describe(df: pd.DataFrame) -> dict:
    out = {}
    for (fold, ag), g in df.groupby(["fold", "agent"]):
        out.setdefault(fold, {})[ag] = {
            "mean_regret_usd": round(float(g["regret"].mean())), "cvar95_regret_usd": round(float(cvar(g["regret"].to_numpy()))),
            "emergencies": int((g["outcome"] == "EMERGENCY").sum()), "second_diversions": int((g["outcome"] == "DIVERTED2").sum()),
            "landed_%": round(100 * float((g["outcome"] == "LANDED").mean()), 1)}
    pooled = {}
    for ag, g in df.groupby("agent"):
        pooled[ag] = {"n": int(len(g)), "mean_regret_usd": round(float(g["regret"].mean())),
                      "cvar95_regret_usd": round(float(cvar(g["regret"].to_numpy()))),
                      "emergencies": int((g["outcome"] == "EMERGENCY").sum()),
                      "second_diversions": int((g["outcome"] == "DIVERTED2").sum()),
                      "landed_%": round(100 * float((g["outcome"] == "LANDED").mean()), 1),
                      "mean_held_min": round(float(g["held_min"].mean()), 1)}
    return {"pooled": pooled, "by_fold": out}


def main() -> None:
    runs = {r: load(r) for r in ("strict", "realistic", "realistic_x0.8", "realistic_x1.2")}
    real, strict = runs["realistic"], runs["strict"]
    res = {"plan": "reports/world_eval/ANALYSIS_PLAN.md", "folds_present": {r: sorted(d["fold"].unique().tolist()) if len(d) else []
                                                                          for r, d in runs.items()}}
    res["primary"] = {"world": "realistic", "baseline": PRIMARY, **paired(real, PRIMARY)}
    sec = []
    for world, base in SECONDARY:
        d = runs[world]
        sec.append({"world": world, "baseline": base, **(paired(d, base) if len(d) else {"n": 0})})
    ps = [s.get("p_bootstrap", 1.0) for s in sec]
    for s, p in zip(sec, holm(ps)):
        s["p_holm"] = round(p, 4)
        s["significant"] = bool(s.get("n", 0) and p < 0.05)
    res["secondary"] = sec
    res["descriptive"] = {r: describe(d) for r, d in runs.items() if len(d)}
    res["stress_test"] = {r: paired(runs[r], PRIMARY) for r in ("realistic_x0.8", "realistic_x1.2") if len(runs[r])}
    if len(real):
        fb = fallback_touched(real)
        res["split_by_fallback"] = {"fallback_touched": paired(real, PRIMARY, fb),
                                    "observed_only": paired(real, PRIMARY, ~fb),
                                    "share_fallback_touched": round(float(fb.mean()), 3)}
        emerg = real[real["outcome"] == "EMERGENCY"].set_index(KEY).index.unique()
        keep = pd.Series(True, index=pd.MultiIndex.from_frame(real.drop_duplicates(KEY)[KEY]))
        keep[keep.index.isin(emerg)] = False
        res["primary_without_emergency_flights"] = {**paired(real, PRIMARY, keep), "flights_dropped": int((~keep).sum())}
    (ROOT / "summary.json").write_text(json.dumps(res, indent=1))
    (ROOT / "summary.md").write_text(to_markdown(res), encoding="utf-8")
    print(to_markdown(res))


def _ci(r: dict) -> str:
    if not r.get("n"):
        return "not run"
    return f"${r['mean']:,.0f} [{r['ci95'][0]:,.0f}, {r['ci95'][1]:,.0f}] (n={r['n']})"


def to_markdown(res: dict) -> str:
    L = ["# The realistic world: results under the committed analysis plan", "",
         f"Plan: `{res['plan']}`. Differences are baseline regret minus the full agent's regret per flight "
         "(positive = the agent is cheaper), with a 95% storm-day block-bootstrap interval.", "",
         "## Primary", "", f"Realistic world, full agent vs {res['primary']['baseline']}: {_ci(res['primary'])}", "",
         "## Secondary (Holm)", "", "| World | Baseline | Difference | p (bootstrap) | p (Holm) |", "|---|---|---|---|---|"]
    for s in res["secondary"]:
        L.append(f"| {s['world']} | {s['baseline']} | {_ci(s)} | {s.get('p_bootstrap', '-')} | {s['p_holm']} |")
    for r, d in res["descriptive"].items():
        L += ["", f"## {r}: pooled", "", "| Agent | Flights | Mean regret | CVaR95 | Emergencies | 2nd diversions | Landed % | Held min |",
              "|---|---|---|---|---|---|---|---|"]
        for ag, v in sorted(d["pooled"].items(), key=lambda kv: kv[1]["mean_regret_usd"]):
            L.append(f"| {ag} | {v['n']} | ${v['mean_regret_usd']:,} | ${v['cvar95_regret_usd']:,} | {v['emergencies']} | "
                     f"{v['second_diversions']} | {v['landed_%']} | {v['mean_held_min']} |")
    if res.get("stress_test"):
        L += ["", "## Stress test (primary comparison, no-traffic availability scaled)", ""]
        L += [f"- {r}: {_ci(v)}" for r, v in res["stress_test"].items()]
    if res.get("split_by_fallback"):
        s = res["split_by_fallback"]
        L += ["", "## Split by how outcomes were decided", "",
              f"- Flights touched by the fallback table ({100 * s['share_fallback_touched']:.1f}%): {_ci(s['fallback_touched'])}",
              f"- Observed windows only: {_ci(s['observed_only'])}",
              f"- Primary without flights where any agent had a fuel emergency "
              f"({res['primary_without_emergency_flights']['flights_dropped']} dropped): {_ci(res['primary_without_emergency_flights'])}"]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
