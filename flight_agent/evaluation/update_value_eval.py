"""Evaluate the information-gathering action (wait for the next weather update) on held-out real weather.

For the first decision of every test scenario of a fold (the scenarios of reports/final_eval/<fold>), with that
fold's models:
  * the agent's forecast of the update (P(next report at or above minimums)), against the real next report,
    compared with a report-to-report baseline learned from the training winters;
  * the value of perfect information about the update (VPI), its cost, and the action chosen;
  * the realized cost, replayed on the real weather, of
      WAIT_FOR_UPDATE: hold until the next report is visible, then approach if it allows an approach
                       (at or above minimums, no freezing precipitation), else divert (also after a miss);
      the best action without information (PROCEED / REROUTE / WAIT, WAIT replayed like the above).

    python -m flight_agent.evaluation.update_value_eval run        (one fold, FLIGHT_* environment as rolling env)
    python -m flight_agent.evaluation.update_value_eval summarize  (all folds -> reports/update_value/summary.*)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config as C

OUT = C.ROOT / "reports" / "update_value"
FOLDS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "headline"]
BLM = C.CATEGORIES.index("BLM")


def _legal(m) -> bool:
    return m is not None and not bool(m["below_mins"]) and int(m["precip"]) != 3


class _Script:
    """Replays a fixed first move: hold until a report newer than `since` is visible, then approach if it
    allows, else divert; or approach / divert at once.  After a missed approach: divert."""

    def __init__(self, first: str, since, alternate: str):
        self.first, self.since, self.alt = first, pd.Timestamp(since), alternate

    def act(self, p, env):
        if p.missed:
            return "DIVERT", self.alt
        if self.first == "PROCEED":
            return ("APPROACH", None) if p.step == 0 else ("DIVERT", self.alt)
        if self.first == "REROUTE":
            return "DIVERT", self.alt
        new = p.metar is not None and pd.Timestamp(p.metar["time"]) > self.since
        if new:
            return ("APPROACH", None) if _legal(p.metar) else ("DIVERT", self.alt)
        if p.fuel_min >= env.cfg.hold_step_min:
            return "HOLD", None
        return "DIVERT", self.alt


def _replay(store, sc, first, since, alt):
    from ..w01_agents.environment import FlightEnvironment
    env = FlightEnvironment(store, sc)
    ep = env.run(_Script(first, since, alt))
    return ep.cost, ep.outcome, len(ep.actions)


def report_transition(metar: pd.DataFrame, before) -> np.ndarray:
    """P(next report at or above minimums | category of the current report), training winters only."""
    m = metar[metar["time"] < pd.Timestamp(before)].sort_values(["station", "time"])
    nxt = m.groupby("station")["category"].shift(-1)
    ok = nxt.notna()
    return np.array([float((nxt[ok & (m["category"] == c)] != BLM).mean()) for c in range(len(C.CATEGORIES))])


def run() -> None:
    from ..agent import FlightDecisionAgent, FlightSituation
    from ..data.store import WeatherStore
    from ..w01_agents.environment import Scenario
    fold = C.REPORTS.name
    eps = pd.read_csv(C.ROOT / "reports" / "final_eval" / fold / "backtest_episodes.csv")
    full = eps[eps["agent"] == "utility-based (full agent)"].reset_index(drop=True)
    store = WeatherStore.load()
    agent = FlightDecisionAgent(store)
    base = report_transition(store.metar, C.TRAIN_END)
    rows, t0 = [], time.perf_counter()
    for r in full.itertuples():
        sc = Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel))
        d = agent.decide(FlightSituation(r.dest, sc.start, holding_fuel_min=int(r.fuel)))
        u = d.details["week12"]["wait_for_update"]
        now = store.latest_metar(r.dest, sc.start)
        since = now["time"] if now is not None else sc.start - pd.Timedelta(hours=2)
        later = store.metar_window(r.dest, pd.Timestamp(since) + pd.Timedelta(seconds=1), sc.start + pd.Timedelta(hours=3))
        nxt = later.iloc[0] if len(later) else None
        alt = d.alternate or d.details.get("route", {}).get("alternate")
        c_wfu, o_wfu, n_wfu = _replay(store, sc, "WAIT", since, alt)
        best = u["best_without_information"]
        c_best, o_best, _ = _replay(store, sc, best, since, alt)
        ce = u["certainty_equivalent_cost"]
        now_opts = [a for a in ("PROCEED", "REROUTE") if a in ce]
        best_now = min(now_opts, key=ce.get)                      # best action taken at once, by the model
        c_now, o_now, _ = _replay(store, sc, best_now, since, alt)
        ce_hold = min(v for k, v in [("WAIT", ce.get("WAIT")), ("WFU", u["wait_for_update_ce_cost"])] if v is not None) \
            if ("WAIT" in ce or u["wait_for_update_ce_cost"] is not None) else None
        rows.append({
            "fold": fold, "dest": r.dest, "start": r.start, "fuel": int(r.fuel), "day": str(sc.start.date()),
            "agent_action": d.action, "agent_cost": float(r.cost), "agent_outcome": r.outcome,
            "now_category": None if now is None else int(now["category"]),
            "now_legal": _legal(now),
            "next_report_minutes": None if nxt is None else (pd.Timestamp(nxt["time"]) - sc.start).total_seconds() / 60,
            "next_category": None if nxt is None else int(nxt["category"]),
            "next_at_or_above_minimums": None if nxt is None else bool(int(nxt["category"]) != BLM),
            "next_legal": _legal(nxt),
            "p_update_ok": u["p_update_at_or_above_minimums"],
            "p_baseline_ok": float(base[int(now["category"])]) if now is not None else np.nan,
            "expected_wait_min": u["expected_wait_min"], "vpi_usd": u["vpi_usd"],
            "information_cost_usd": u["information_cost_usd"], "net_value_usd": u["net_value_of_waiting_usd"],
            "best_without_information": best, "myopic_choice": u["myopic_choice"], "choice": u["choice"],
            "cost_wait_for_update": c_wfu, "outcome_wait_for_update": o_wfu,
            "cost_best_now": c_best, "outcome_best_now": o_best,
            "best_immediate": best_now, "cost_immediate": c_now, "outcome_immediate": o_now,
            "predicted_gain_of_holding_usd": None if ce_hold is None else ce[best_now] - ce_hold,
            **{f"ce_{a.lower()}": v for a, v in ce.items()}, "ce_wait_for_update": u["wait_for_update_ce_cost"],
        })
    out = OUT / fold
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out / "rows.csv", index=False)
    from .harness import log_test_look
    log_test_look("wait-for-update value of information on test-month first decisions",
                  {"episodes": str(out / "rows.csv"), "agents": ["utility-based (full agent)"],
                   "note": f"fold {fold}, W12 information-gathering analysis"})
    print(f"{fold}: {len(rows)} decisions in {time.perf_counter() - t0:.0f}s -> {out / 'rows.csv'}")


# ------------------------------------------------------------------ pooled summary
def _brier(p, y):
    return float(np.mean((p - y) ** 2))


def _logloss(p, y, eps=1e-3):
    p = np.clip(p, eps, 1 - eps)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def summarize() -> None:
    from .harness import block_bootstrap
    df = pd.concat([pd.read_csv(OUT / f / "rows.csv") for f in FOLDS if (OUT / f / "rows.csv").exists()])
    res: dict = {"n": int(len(df)), "by_period": {}}
    for name, g in [("pooled_rolling", df[df["fold"] != "headline"]), ("headline", df[df["fold"] == "headline"])]:
        g = g[g["next_at_or_above_minimums"].notna()]
        y = g["next_at_or_above_minimums"].astype(float).to_numpy()
        pa, pb = g["p_update_ok"].to_numpy(float), g["p_baseline_ok"].to_numpy(float)
        pp = g["now_category"].ne(BLM).astype(float).to_numpy()            # persistence: next = now
        day = g["day"].to_numpy()
        gain = (g["cost_immediate"] - g["cost_wait_for_update"]).to_numpy(float)    # realized gain of holding for the update
        wfu = g["choice"].isin(["WAIT_FOR_UPDATE", "WAIT"]).to_numpy()              # the model prefers to hold for it
        pred = g["predicted_gain_of_holding_usd"].to_numpy(float)
        pb_ = np.array([-np.inf, -20000, -5000, 0, np.inf])
        calib = []
        for lo, hi in zip(pb_[:-1], pb_[1:]):
            k = (pred > lo) & (pred <= hi)
            if k.sum() >= 5:
                calib.append({"predicted": f"{lo:,.0f} to {hi:,.0f}", "n": int(k.sum()),
                              "mean_predicted": round(float(pred[k].mean()), 0), "mean_realized": round(float(gain[k].mean()), 0)})
        myo = g["myopic_choice"].eq("WAIT_FOR_UPDATE").to_numpy()
        bins = np.array([0, .2, .4, .6, .8, 1.0001])
        idx = np.digitize(pa, bins) - 1
        rel = [{"bin": f"{bins[i]:.1f}-{min(bins[i + 1], 1):.1f}", "n": int((idx == i).sum()),
                "mean_p": round(float(pa[idx == i].mean()), 3), "observed": round(float(y[idx == i].mean()), 3)}
               for i in range(5) if (idx == i).sum() >= 5]
        res["by_period"][name] = {
            "n": int(len(g)), "base_rate_next_at_or_above_minimums": round(float(y.mean()), 3),
            "now_below_minimums": int((g["now_category"] == BLM).sum()),
            "forecast_of_update": {
                "agent": {"brier": round(_brier(pa, y), 4), "log_loss": round(_logloss(pa, y), 4)},
                "report_to_report_baseline": {"brier": round(_brier(pb, y), 4), "log_loss": round(_logloss(pb, y), 4)},
                "persistence": {"brier": round(_brier(pp, y), 4), "log_loss": round(_logloss(pp, y), 4)},
                "agent_minus_baseline_brier": block_bootstrap((pa - y) ** 2 - (pb - y) ** 2, day),
                "reliability": rel},
            "next_report_minutes_median": float(np.nanmedian(g["next_report_minutes"])),
            "expected_wait_min_mean": round(float(g["expected_wait_min"].mean()), 1),
            "vpi_positive": int((g["vpi_usd"] > 1).sum()),
            "vpi_usd_mean_when_positive": round(float(g.loc[g["vpi_usd"] > 1, "vpi_usd"].mean()), 0) if (g["vpi_usd"] > 1).any() else None,
            "information_cost_usd_mean": round(float(g["information_cost_usd"].mean()), 0),
            "hold_for_update_preferred": int(wfu.sum()),
            "wait_for_update_chosen": int(g["choice"].eq("WAIT_FOR_UPDATE").sum()), "myopic_rule_chooses_it": int(myo.sum()),
            "predicted_vs_realized_gain_of_holding": calib,
            "choices": g["choice"].value_counts().to_dict(),
            "realized_gain_of_waiting_when_chosen": (block_bootstrap(gain[wfu], day[wfu]) if wfu.sum() >= 5 else
                                                     {"n": int(wfu.sum()), "values": gain[wfu].round(0).tolist()}),
            "realized_gain_of_waiting_when_not_chosen": block_bootstrap(gain[~wfu], day[~wfu]),
            "agent_action_when_chosen": g.loc[wfu, "agent_action"].value_counts().to_dict(),
            "cost_if_following_choice_minus_agent": block_bootstrap(
                (np.where(wfu, g["cost_wait_for_update"], g["cost_best_now"]) - g["agent_cost"]).to_numpy(float), day),
        }
    (OUT / "summary.json").write_text(json.dumps(res, indent=2, default=str))
    (OUT / "summary.md").write_text(to_markdown(res), encoding="utf-8")
    print(to_markdown(res))


def to_markdown(res: dict) -> str:
    L = ["# Waiting for the next weather update: value of information on held-out winters", "",
         f"{res['n']} first decisions (the test scenarios of reports/final_eval).", ""]
    for name, r in res["by_period"].items():
        f = r["forecast_of_update"]
        L += [f"## {name} ({r['n']} decisions)", "",
              f"- Next report at or above minimums in {100 * r['base_rate_next_at_or_above_minimums']:.1f}% of cases; "
              f"median {r['next_report_minutes_median']:.0f} min until it was issued; expected wait in the model "
              f"{r['expected_wait_min_mean']} min.",
              f"- Forecast of the update, Brier (log-loss): agent {f['agent']['brier']} ({f['agent']['log_loss']}), "
              f"report-to-report baseline {f['report_to_report_baseline']['brier']} "
              f"({f['report_to_report_baseline']['log_loss']}), persistence {f['persistence']['brier']} "
              f"({f['persistence']['log_loss']}). Agent minus baseline Brier: "
              f"{f['agent_minus_baseline_brier']['mean']:.4f} {f['agent_minus_baseline_brier']['ci95']}.",
              f"- Reliability (agent): " + "; ".join(f"{b['bin']}: p {b['mean_p']} vs {b['observed']} (n {b['n']})" for b in f["reliability"]),
              f"- VPI of the update > $1 in {r['vpi_positive']} decisions (mean ${r['vpi_usd_mean_when_positive']}); "
              f"mean cost of waiting ${r['information_cost_usd_mean']}.",
              f"- Choices: {r['choices']}; the myopic rule VPI > cost picks waiting in {r['myopic_rule_chooses_it']}.",
              f"- The model prefers holding for the update (WAIT or WAIT_FOR_UPDATE) in {r['hold_for_update_preferred']} decisions. "
              f"Predicted vs realized gain of holding (cost of the best immediate action minus cost of holding for the update): "
              + "; ".join(f"{b['predicted']}: {b['mean_predicted']:,.0f} vs {b['mean_realized']:,.0f} (n {b['n']})" for b in r["predicted_vs_realized_gain_of_holding"]),
              f"- Realized gain of holding for the update, "
              f"when chosen: {r['realized_gain_of_waiting_when_chosen']}; when not chosen: "
              f"{r['realized_gain_of_waiting_when_not_chosen']}.",
              f"- Following the update analysis at the first decision, minus the full agent: "
              f"{r['cost_if_following_choice_minus_agent']}.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    {"run": run, "summarize": summarize}[sys.argv[1]]()
