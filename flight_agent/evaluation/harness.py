"""Decision-grade evaluation harness (Weeks 1 and 12).

Item 1 of the literature review's action plan: before trying to improve the agent, make
sure a real improvement can be told apart from noise.  Reads the backtest episodes
(reports/backtest_episodes.csv) and reports, per agent:

  * regret in dollars against the lawful hindsight oracle (evaluation/accuracy.py), its
    mean and CVaR95 (mean of the worst 5% of flights - the tail a $2M emergency lives in)
  * first-action agreement with the oracle, and the misses broken down by type
    (e.g. "held, should have diverted") with the regret each type costs
  * paired comparisons against the reference agent: block bootstrap that resamples whole
    storm days (flights on the same day share the weather), for cost, regret and
    agreement; exact McNemar test for agreement
  * the "learning (tuned thresholds)" agent as the non-clairvoyant benchmark: a policy of
    the "hold while P >= c, at most T minutes" kind, tuned on training months

The oracle sees the future, so no agent can reach 100% / $0; the benchmark and the paired
intervals are what to compare against.  Every run on test-month episodes is appended to
reports/test_set_looks.jsonl (time, git commit, what was looked at), so the number of
looks at the test months is on record (optimizer's curse, W12).

    python -m flight_agent evaluate
"""
from __future__ import annotations

import json
import math
import subprocess
from datetime import datetime, timezone
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from ..w01_agents.environment import Scenario
from .accuracy import oracle

FIRST = {"A": "APPROACH", "H": "HOLD", "D": "DIVERT"}
REFERENCE = "utility-based (full agent)"
BENCHMARK = "learning (tuned thresholds)"
LOOKS = C.ROOT / "reports" / "test_set_looks.jsonl"     # one register for every fold
ERROR_NAMES = {("HOLD", "DIVERT"): "held, should have diverted at once",
               ("DIVERT", "HOLD"): "diverted, holding would have landed",
               ("HOLD", "APPROACH"): "held, could have landed now",
               ("DIVERT", "APPROACH"): "diverted, could have landed now",
               ("APPROACH", "DIVERT"): "approached, should have diverted",
               ("APPROACH", "HOLD"): "approached, should have held"}


def cvar(x, alpha: float = 0.95) -> float:
    """Mean of the worst (1 - alpha) share of values (at least one)."""
    x = np.sort(np.asarray(x, float))[::-1]
    k = max(1, int(math.ceil((1 - alpha) * len(x))))
    return float(x[:k].mean())


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return float(min(1.0, 2 * tail))


def block_bootstrap(diff: np.ndarray, blocks: np.ndarray, n_boot: int = 10_000, seed: int = 0) -> Dict:
    """Mean of a paired per-flight difference with a CI from resampling whole blocks."""
    rng = np.random.default_rng(seed)
    uniq = np.unique(blocks)
    idx = {b: np.flatnonzero(blocks == b) for b in uniq}
    sums = np.array([diff[idx[b]].sum() for b in uniq])
    counts = np.array([len(idx[b]) for b in uniq])
    draws = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
    means = sums[draws].sum(1) / counts[draws].sum(1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    p = 2 * min((means <= 0).mean(), (means >= 0).mean())
    return {"mean": round(float(diff.mean()), 3), "ci95": [round(float(lo), 3), round(float(hi), 3)],
            "p_bootstrap": round(float(min(1.0, p)), 4)}


def label_scenarios(store, episodes: pd.DataFrame) -> pd.DataFrame:
    scen = episodes.drop_duplicates(["dest", "start", "fuel"])[["dest", "start", "fuel"]].copy()
    orc = [oracle(store, Scenario(r.dest, r.start, int(r.fuel))) for r in scen.itertuples()]
    scen["label"] = [o["first"] for o in orc]
    scen["oracle_plan"] = [o["plan"] for o in orc]
    scen["oracle_cost"] = [o["cost"] for o in orc]
    return scen


def evaluate(store, episodes: pd.DataFrame, reference: str = REFERENCE, n_boot: int = 10_000) -> Dict:
    ep = episodes.copy()
    ep["start"] = ep["start"].astype(str)
    lab = label_scenarios(store, ep)
    lab["start"] = lab["start"].astype(str)
    ep = ep.merge(lab, on=["dest", "start", "fuel"], how="left")
    ep["first"] = ep["actions"].str[0].map(FIRST)
    ep["regret"] = ep["cost"] - ep["oracle_cost"]
    ep["correct"] = (ep["first"] == ep["label"]).astype(int)
    ep["day"] = pd.to_datetime(ep["start"]).dt.date.astype(str)
    agents = list(dict.fromkeys(ep["agent"]))

    per_agent = []
    for a in agents:
        g = ep[ep["agent"] == a]
        errs = g[g["correct"] == 0]
        breakdown = [{"error": ERROR_NAMES.get(k, f"{k[0]} instead of {k[1]}"), "n": int(len(e)),
                      "regret_usd": round(float(e["regret"].sum()))}
                     for k, e in errs.groupby(["first", "label"])]
        per_agent.append({
            "agent": a, "n": int(len(g)), "agreement_%": round(100 * g["correct"].mean(), 1),
            "mean_cost_usd": round(float(g["cost"].mean())), "mean_regret_usd": round(float(g["regret"].mean())),
            "cvar95_regret_usd": round(cvar(g["regret"])), "emergencies": int((g["outcome"] == "EMERGENCY").sum()),
            "mean_regret_excl_emergencies_usd": round(float(g.loc[g["outcome"] != "EMERGENCY", "regret"].sum() / len(g))),
            "misses": sorted(breakdown, key=lambda r: -r["regret_usd"]),
            "role": "reference" if a == reference else "non-clairvoyant benchmark" if a == BENCHMARK else ""})

    ref = ep[ep["agent"] == reference].set_index(["dest", "start", "fuel"]).sort_index()
    paired = []
    for a in agents:
        if a == reference:
            continue
        g = ep[ep["agent"] == a].set_index(["dest", "start", "fuel"]).sort_index().loc[ref.index]
        blocks = ref["day"].to_numpy()
        b = int(((ref["correct"] == 1) & (g["correct"] == 0)).sum())
        c = int(((ref["correct"] == 0) & (g["correct"] == 1)).sum())
        paired.append({
            "agent": a, "vs": reference,
            "cost_diff_usd (agent - reference)": block_bootstrap((g["cost"] - ref["cost"]).to_numpy(), blocks, n_boot),
            "regret_diff_usd": block_bootstrap((g["regret"] - ref["regret"]).to_numpy(), blocks, n_boot),
            "agreement_diff_points": block_bootstrap(100 * (g["correct"] - ref["correct"]).to_numpy(), blocks, n_boot),
            "mcnemar": {"reference_right_only": b, "agent_right_only": c, "p_exact": round(mcnemar_exact(b, c), 4)},
            "decisions_that_differ": int((g["actions"] != ref["actions"]).sum())})
    return {"n_flights": int(ep[ep["agent"] == reference].shape[0]),
            "n_storm_days": int(ep["day"].nunique()),
            "oracle_labels": lab["label"].value_counts().to_dict(),
            "oracle_mean_cost_usd": round(float(lab["oracle_cost"].mean())),
            "agents": per_agent, "paired_vs_reference": paired}


def _git_commit() -> Optional[str]:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=C.ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def log_test_look(what: str, detail: Dict) -> None:
    LOOKS.parent.mkdir(parents=True, exist_ok=True)
    with open(LOOKS, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "git_commit": _git_commit(), "what": what, "train_end": C.TRAIN_END,
                             "test_end": C.TEST_END, "train_start": C.TRAIN_START, **detail}) + "\n")


def to_markdown(res: Dict) -> str:
    L = [f"# Evaluation harness: {res['n_flights']} flights on {res['n_storm_days']} storm days", "",
         f"Hindsight-oracle labels: {res['oracle_labels']}; oracle mean cost ${res['oracle_mean_cost_usd']:,}.", "",
         "| agent | agreement % | mean cost $ | mean regret $ | CVaR95 regret $ | regret excl. emergencies $ | emergencies |",
         "|---|---|---|---|---|---|---|"]
    for r in res["agents"]:
        tag = f" ({r['role']})" if r["role"] else ""
        L.append(f"| {r['agent']}{tag} | {r['agreement_%']} | {r['mean_cost_usd']:,} | {r['mean_regret_usd']:,} | "
                 f"{r['cvar95_regret_usd']:,} | {r['mean_regret_excl_emergencies_usd']:,} | {r['emergencies']} |")
    L += ["", f"## Paired comparisons against {REFERENCE}",
          "Block bootstrap over storm days (10,000 resamples); exact McNemar test for agreement. "
          "Negative cost or regret differences favour the other agent.", "",
          "| agent | decisions differ | cost diff $ [95% CI] | regret diff $ [95% CI] | agreement diff pts [95% CI] | McNemar p |",
          "|---|---|---|---|---|---|"]
    for r in res["paired_vs_reference"]:
        c, g, a = r["cost_diff_usd (agent - reference)"], r["regret_diff_usd"], r["agreement_diff_points"]
        L.append(f"| {r['agent']} | {r['decisions_that_differ']} | {c['mean']:,.0f} [{c['ci95'][0]:,.0f}, {c['ci95'][1]:,.0f}] | "
                 f"{g['mean']:,.0f} [{g['ci95'][0]:,.0f}, {g['ci95'][1]:,.0f}] | "
                 f"{a['mean']:.1f} [{a['ci95'][0]:.1f}, {a['ci95'][1]:.1f}] | {r['mcnemar']['p_exact']} |")
    ref = next(r for r in res["agents"] if r["agent"] == REFERENCE)
    L += ["", f"## Where the reference agent's regret comes from", "", "| miss type | n | regret $ |", "|---|---|---|"]
    L += [f"| {m['error']} | {m['n']} | {m['regret_usd']:,} |" for m in ref["misses"]]
    return "\n".join(L) + "\n"


def main(argv=None):
    import argparse
    from ..data.store import WeatherStore
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", default=str(C.REPORTS / "backtest_episodes.csv"))
    ap.add_argument("--out", default=str(C.REPORTS / "evaluation_harness"))
    ap.add_argument("--note", default="", help="what is being evaluated (goes into the test-set log)")
    a = ap.parse_args(argv)
    store = WeatherStore.load()
    episodes = pd.read_csv(a.episodes)
    res = evaluate(store, episodes)
    on_test = pd.to_datetime(episodes["start"]).min() >= pd.Timestamp(C.TRAIN_END)
    if on_test:
        log_test_look("evaluation harness on test-month episodes",
                      {"episodes": a.episodes, "agents": [r["agent"] for r in res["agents"]], "note": a.note})
    with open(a.out + ".json", "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2, default=str)
    with open(a.out + ".md", "w", encoding="utf-8") as fh:
        fh.write(to_markdown(res))
    print(to_markdown(res))


if __name__ == "__main__":
    main()
