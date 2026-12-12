"""JEV and the agent on the same held-out decisions: wait, wait for the update, or reroute (professor's pointer).

The same decision is put to JEV (TypeSafe's decision model) as a typed question:

    action            choice  PROCEED / WAIT / WAIT_FOR_UPDATE / REROUTE
    next_report_ok    noul    will the next weather report be at or above landing minimums?
    landable_in_time  noul    will the destination be landable before the holding fuel runs out?

JEV sees what the agent's briefing would send it (METARs, TAFs, PIREPs, runway facts; the agent's own
computations are left out), plus the cost assumptions the agent uses and the time of the next routine
report.  Every calendar year in its input is masked, so it cannot look up how a historical storm went.

Cases, each a first decision of a held-out test scenario (reports/update_value/<fold>/rows.csv):
  * all 120 of the headline period (Feb-Mar 2026), and
  * every first decision of the five rolling folds at which an approach is banned (the hard cases).
Answers are cached in reports/jev_update/jev_answers.jsonl, so a rerun never spends credits twice.
(A first run whose input did not state the landing minimums is kept in reports/jev_update/minimums_not_stated/:
JEV then read LIFR as below minimums.)

Compared against the real outcomes:
  * agreement of JEV's first move with the agent's (approach / hold / divert), and where they differ;
  * calibration of P(next report at or above minimums) and of P(landable in time), JEV vs the agent;
  * the realized cost of JEV's first move, replayed on the real weather, vs the agent's.

    python -m flight_agent.evaluation.jev_update_eval run        (one fold, FLIGHT_* environment as rolling env)
    python -m flight_agent.evaluation.jev_update_eval summarize  (all folds -> reports/jev_update/summary.*)
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd

from .. import config as C
from .update_value_eval import FOLDS, _legal, _replay

OUT = C.ROOT / "reports" / "jev_update"
CACHE = OUT / "jev_answers.jsonl"
COARSE = {"PROCEED": "APPROACH", "WAIT": "HOLD", "WAIT_FOR_UPDATE": "HOLD", "REROUTE": "DIVERT"}


class _Capture:
    """Stands in for the JEV client inside agent.decide(briefing=True): keeps the state, calls nothing."""
    enabled = True

    def __init__(self):
        self.state = None

    def evaluate(self, state, questions):
        from ..llm.jev_client import LLMError
        self.state = state
        raise LLMError("captured")


class _Commit:
    """WAIT as JEV is told it: hold, approach as soon as the latest report allows; divert when the fuel runs out
    (or after a missed approach)."""

    def __init__(self, alternate: str):
        self.alt = alternate

    def act(self, p, env):
        if p.missed:
            return "DIVERT", self.alt
        if _legal(p.metar):
            return "APPROACH", None
        if p.fuel_min >= env.cfg.hold_step_min:
            return "HOLD", None
        return "DIVERT", self.alt


def _load_cache() -> dict:
    if not CACHE.exists():
        return {}
    return {r["key"]: r for r in map(json.loads, CACHE.read_text(encoding="utf-8").splitlines()) if r.get("key")}


def run(max_calls: int = 400) -> None:
    from ..agent import FlightDecisionAgent, FlightSituation
    from ..data.store import WeatherStore
    from ..llm.jev_advisor import cost_facts, landing_minimums, mask_years, update_opinion
    from ..llm.jev_client import JevClient, LLMError
    from ..w01_agents.environment import FlightEnvironment, Scenario
    from ..w12_decisions.update_value import minutes_to_routine
    from .jev_pilot import landable_within
    fold = C.REPORTS.name
    base = pd.read_csv(C.ROOT / "reports" / "update_value" / fold / "rows.csv")
    cases = base if fold == "headline" else base[~base["now_legal"].astype(bool)]
    store = WeatherStore.load()
    agent = FlightDecisionAgent(store)
    client, cache = JevClient(), _load_cache()
    if not client.enabled:
        raise SystemExit("JEV is not configured (JEV_API_KEY)")
    OUT.mkdir(parents=True, exist_ok=True)
    rows, calls, tokens, t0 = [], 0, 0, time.perf_counter()
    for r in cases.itertuples():
        sc = Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel))
        sit = FlightSituation(r.dest, sc.start, holding_fuel_min=int(r.fuel))
        cap = _Capture()
        agent.jev = cap
        d = agent.decide(sit, briefing=True)
        key = f"{fold}|{r.dest}|{sc.start:%Y-%m-%d %H:%M}|{int(r.fuel)}"
        if key not in cache:
            if calls >= max_calls:
                print(f"stopping: {max_calls} new calls reached")
                break
            state = dict(cap.state)
            situation = dict(state["situation"])
            nxt = sc.start + pd.Timedelta(minutes=minutes_to_routine(sc.start, agent.routine_minute(r.dest)))
            now = store.latest_metar(r.dest, sc.start)
            situation.update(landing_minimums=landing_minimums(), cost_assumptions=cost_facts(agent.cfg.costs),
                             next_routine_weather_report_utc=f"{nxt:%Y-%m-%d %H:%MZ}",
                             minutes_since_latest_report=None if now is None else
                             int((sc.start - pd.Timestamp(now["time"])).total_seconds() // 60),
                             note_on_reports="routine reports come once an hour; a special report can come "
                                             "sooner when conditions change")
            state["situation"] = situation
            state = mask_years(state)
            try:
                op = update_opinion(client, state, situation, d.permitted)
            except LLMError as exc:
                print(f"JEV failed at {key}: {exc}")
                continue
            calls += 1
            tokens += sum(v for v in (op.get("usage") or {}).values() if isinstance(v, (int, float)))
            cache[key] = {"key": key, "opinion": op}
            with open(CACHE, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(cache[key], default=str) + "\n")
        op = cache[key]["opinion"]
        now = store.latest_metar(r.dest, sc.start)
        since = now["time"] if now is not None else sc.start - pd.Timedelta(hours=2)
        alt = d.alternate or d.details.get("route", {}).get("alternate")
        jev_move = op["legal_recommendation"]
        if jev_move == "WAIT":
            ep = FlightEnvironment(store, sc).run(_Commit(alt))
            c_jev, o_jev = ep.cost, ep.outcome
        else:
            c_jev, o_jev, _ = _replay(store, sc, "WAIT" if jev_move == "WAIT_FOR_UPDATE" else jev_move, since, alt)
        out = d.details["decision_model"]["outcomes"]
        rows.append({
            "fold": fold, "dest": r.dest, "start": r.start, "fuel": int(r.fuel), "day": r.day,
            "now_legal": bool(r.now_legal), "freezing": "freezing_precip" in d.details,
            "agent_action": r.agent_action, "agent_cost": r.agent_cost, "agent_outcome": r.agent_outcome,
            "agent_update_choice": r.choice,
            "agent_update_choice_cost": r.cost_wait_for_update if r.choice in ("WAIT", "WAIT_FOR_UPDATE") else r.cost_best_now,
            "agent_p_next_ok": r.p_update_ok, "baseline_p_next_ok": r.p_baseline_ok,
            "agent_p_land_if_hold": out.get("HOLD", {}).get("p_land_destination"),
            "next_ok": r.next_at_or_above_minimums, "landable_in_time": landable_within(store, sc, agent.cfg),
            "jev_recommendation": op["recommendation"], "jev_move": jev_move,
            "jev_chose_banned": op["chose_banned_action"], "jev_confidence": op["confidence"],
            **{f"jev_p_{k.lower()}": v for k, v in op["probabilities"].items()},
            "jev_p_next_ok": op["p_next_report_ok"], "jev_p_landable": op["p_landable_in_time"],
            "jev_cost": c_jev, "jev_outcome": o_jev, "jev_model": op["model"],
        })
        if len(rows) % 20 == 0:
            print(f"{fold}: {len(rows)}/{len(cases)} ({calls} new JEV calls, {tokens:,} tokens, "
                  f"{time.perf_counter() - t0:.0f}s)", flush=True)
    (OUT / fold).mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / fold / "rows.csv", index=False)
    from .harness import log_test_look
    log_test_look("JEV vs agent on wait / wait-for-update / reroute, test-month first decisions",
                  {"episodes": str(OUT / fold / "rows.csv"), "agents": ["utility-based (full agent)", "JEV"],
                   "note": f"fold {fold}; {calls} new JEV calls"})
    print(f"{fold}: {len(rows)} cases, {calls} new JEV calls, {tokens:,} tokens, {time.perf_counter() - t0:.0f}s")


# ------------------------------------------------------------------ summary
EPS = 1e-3


def _scores(p, y) -> dict:
    from .jev_pilot import auc
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return {"n": int(len(y)), "brier": round(float(np.mean((p - y) ** 2)), 4),
            "log_loss": round(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 4),
            "auc": round(auc(p, y), 3), "mean_p": round(float(p.mean()), 3), "observed": round(float(y.mean()), 3)}


def _reliability(p, y, bins=(0, .2, .4, .6, .8, 1.0001)) -> list:
    p, y, b = np.asarray(p, float), np.asarray(y, float), np.array(bins)
    idx = np.digitize(p, b) - 1
    return [{"bin": f"{b[i]:.1f}-{min(b[i + 1], 1):.1f}", "n": int((idx == i).sum()),
             "mean_p": round(float(p[idx == i].mean()), 3), "observed": round(float(y[idx == i].mean()), 3)}
            for i in range(len(b) - 1) if (idx == i).sum() >= 3]


def _block(g: pd.DataFrame) -> dict:
    from .harness import block_bootstrap
    day = g["day"].to_numpy()
    jev = g["jev_move"].map(COARSE)
    upd = g["agent_update_choice"].map(COARSE)
    res: dict = {"n": int(len(g)), "jev_choices": g["jev_recommendation"].value_counts().to_dict(),
                 "jev_chose_banned_action": int(g["jev_chose_banned"].sum()),
                 "agent_first_actions": g["agent_action"].value_counts().to_dict(),
                 "agent_update_choices": g["agent_update_choice"].value_counts().to_dict(),
                 "agreement_with_agent_%": round(100 * float((jev == g["agent_action"]).mean()), 1),
                 "agreement_with_update_analysis_%": round(100 * float((jev == upd).mean()), 1),
                 "confusion_jev_rows_agent_cols": pd.crosstab(jev, g["agent_action"]).to_dict(orient="index"),
                 "wait_for_update_both": int((g["jev_recommendation"].eq("WAIT_FOR_UPDATE")
                                              & g["agent_update_choice"].eq("WAIT_FOR_UPDATE")).sum())}
    k = g["next_ok"].notna() & g["jev_p_next_ok"].notna()
    y = g.loc[k, "next_ok"].astype(float)
    res["next_report_ok"] = {
        "JEV": _scores(g.loc[k, "jev_p_next_ok"], y), "agent": _scores(g.loc[k, "agent_p_next_ok"], y),
        "report_to_report_baseline": _scores(g.loc[k, "baseline_p_next_ok"], y),
        "JEV_minus_agent_brier": block_bootstrap(((np.clip(g.loc[k, "jev_p_next_ok"], EPS, 1 - EPS) - y) ** 2
                                                  - (g.loc[k, "agent_p_next_ok"] - y) ** 2).to_numpy(float), day[k.to_numpy()]),
        "reliability_JEV": _reliability(g.loc[k, "jev_p_next_ok"], y),
        "reliability_agent": _reliability(g.loc[k, "agent_p_next_ok"], y)}
    k = g["agent_p_land_if_hold"].notna() & g["jev_p_landable"].notna()
    y = g.loc[k, "landable_in_time"].astype(float)
    if k.sum() >= 10:
        res["landable_in_time"] = {"JEV": _scores(g.loc[k, "jev_p_landable"], y),
                                   "agent": _scores(g.loc[k, "agent_p_land_if_hold"], y),
                                   "reliability_JEV": _reliability(g.loc[k, "jev_p_landable"], y),
                                   "reliability_agent": _reliability(g.loc[k, "agent_p_land_if_hold"], y)}
    dj = (g["jev_cost"] - g["agent_cost"]).to_numpy(float)
    du = (g["jev_cost"] - g["agent_update_choice_cost"]).to_numpy(float)
    dis = (jev != g["agent_action"]).to_numpy()
    res["cost"] = {"mean_jev_usd": round(float(g["jev_cost"].mean())), "mean_agent_usd": round(float(g["agent_cost"].mean())),
                   "mean_agent_update_choice_usd": round(float(g["agent_update_choice_cost"].mean())),
                   "jev_minus_agent": block_bootstrap(dj, day),
                   "jev_minus_agent_update_choice": block_bootstrap(du, day),
                   "disagreements": {"n": int(dis.sum()), "jev_cheaper": int((dj[dis] < -1).sum()),
                                     "agent_cheaper": int((dj[dis] > 1).sum()), "equal": int((abs(dj[dis]) <= 1).sum()),
                                     "mean_jev_minus_agent_usd": round(float(dj[dis].mean())) if dis.any() else None},
                   "jev_emergencies": int(g["jev_outcome"].astype(str).str.contains("emergency").sum()),
                   "agent_emergencies": int(g["agent_outcome"].astype(str).str.contains("emergency").sum())}
    # where they differ: by situation
    res["disagreement_by_situation"] = {
        name: {"n": int(m.sum()), "agree_%": round(100 * float((jev[m] == g.loc[m, "agent_action"]).mean()), 1)}
        for name, m in [("approach allowed now", g["now_legal"].astype(bool)),
                        ("approach banned now", ~g["now_legal"].astype(bool)),
                        ("freezing precipitation", g["freezing"].astype(bool))] if m.sum()}
    return res


def summarize() -> None:
    df = pd.concat([pd.read_csv(OUT / f / "rows.csv") for f in FOLDS if (OUT / f / "rows.csv").exists()])
    hard = ~df["now_legal"].astype(bool)
    res = {"jev_models": sorted(df["jev_model"].astype(str).unique()), "n_cases": int(len(df)),
           "by_set": {"headline (all 120)": _block(df[df["fold"] == "headline"]),
                      "hard cases, all periods (approach banned now)": _block(df[hard]),
                      "hard cases, rolling folds": _block(df[hard & (df["fold"] != "headline")])}}
    (OUT / "summary.json").write_text(json.dumps(res, indent=2, default=str))
    (OUT / "summary.md").write_text(to_markdown(res), encoding="utf-8")
    print(to_markdown(res))


def _ci(b: dict) -> str:
    return f"{b['mean']:+,.0f} [{b['ci95'][0]:+,.0f}, {b['ci95'][1]:+,.0f}]"


def to_markdown(res: dict) -> str:
    L = ["# JEV and the agent: wait, wait for the update, or reroute", "",
         f"JEV model(s): {', '.join(res['jev_models'])}; {res['n_cases']} held-out first decisions. "
         "Years masked in JEV's input; JEV saw the briefing evidence and the agent's cost assumptions, not the "
         "agent's computations.", ""]
    for name, b in res["by_set"].items():
        L += [f"## {name} (n = {b['n']})", "",
              f"* JEV's choices: {b['jev_choices']} (banned action chosen {b['jev_chose_banned_action']} times; "
              "its likeliest permitted option was used)",
              f"* Agent's first actions: {b['agent_first_actions']}; agent's update analysis: {b['agent_update_choices']}",
              f"* Agreement on the first move (approach / hold / divert): with the agent {b['agreement_with_agent_%']}%, "
              f"with the agent's update analysis {b['agreement_with_update_analysis_%']}%",
              f"* Both chose WAIT_FOR_UPDATE: {b['wait_for_update_both']}",
              f"* By situation: {b['disagreement_by_situation']}", "",
              "| P(next report at or above minimums) | n | Brier | log-loss | AUC | mean p | observed |", "|---|---|---|---|---|---|---|"]
        for who in ("JEV", "agent", "report_to_report_baseline"):
            s = b["next_report_ok"][who]
            L.append(f"| {who} | {s['n']} | {s['brier']} | {s['log_loss']} | {s['auc']} | {s['mean_p']} | {s['observed']} |")
        L += ["", f"JEV minus agent Brier (storm-day bootstrap): {b['next_report_ok']['JEV_minus_agent_brier']['mean']:+.4f} "
              f"[{b['next_report_ok']['JEV_minus_agent_brier']['ci95'][0]:+.4f}, {b['next_report_ok']['JEV_minus_agent_brier']['ci95'][1]:+.4f}]", ""]
        if "landable_in_time" in b:
            L += ["| P(landable before the holding fuel runs out) | n | Brier | log-loss | AUC | mean p | observed |", "|---|---|---|---|---|---|---|"]
            for who in ("JEV", "agent"):
                s = b["landable_in_time"][who]
                L.append(f"| {who} | {s['n']} | {s['brier']} | {s['log_loss']} | {s['auc']} | {s['mean_p']} | {s['observed']} |")
            L.append("")
        c = b["cost"]
        L += [f"* Mean cost: JEV's first move ${c['mean_jev_usd']:,}, the agent ${c['mean_agent_usd']:,}, "
              f"the agent's update analysis ${c['mean_agent_update_choice_usd']:,}",
              f"* JEV minus agent: {_ci(c['jev_minus_agent'])}; JEV minus the agent's update analysis: "
              f"{_ci(c['jev_minus_agent_update_choice'])}",
              f"* Where the first moves differ ({c['disagreements']['n']}): JEV cheaper {c['disagreements']['jev_cheaper']}, "
              f"agent cheaper {c['disagreements']['agent_cheaper']}, equal {c['disagreements']['equal']}; "
              f"mean JEV minus agent {c['disagreements']['mean_jev_minus_agent_usd']}",
              f"* Fuel emergencies: JEV {c['jev_emergencies']}, agent {c['agent_emergencies']}", ""]
    return "\n".join(L)


if __name__ == "__main__":
    {"run": run, "summarize": summarize}[sys.argv[1]]()
