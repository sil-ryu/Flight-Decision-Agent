"""Part D optional experiments (parallelized): risk-neutral (R->inf), deterministic replanning,
no-TAF ablation, no-BN ablation, alternate-selection ablation, and persistence/climatology weather baselines.

Run from repo root:
    .venv/Scripts/python.exe -u paper/figures/run_part_d.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from flight_agent import config as C
from flight_agent import world as W
from flight_agent.agent import FlightDecisionAgent, FlightSituation
from flight_agent.data.store import WeatherStore
from flight_agent.evaluation.backtest import make_scenarios, run_agent
from flight_agent.evaluation.harness import block_bootstrap, cvar
from flight_agent.planning.flight_model import APPROACH, FlightDecisionModel
from flight_agent.w01_agents.agents import UtilityBasedAgent
from flight_agent.w01_agents.environment import Scenario
from flight_agent.w02_search.airspace import Airspace
from flight_agent.w10_bayes.flight_bn import ApproachBN, evidence_from_observation
from flight_agent.w11_temporal.flight_hmm import N, WeatherHMM
from flight_agent.w11_temporal.hazard import BLMHazard
from flight_agent.w12_decisions.update_value import minutes_to_routine
from flight_agent.w12_decisions.utility import risk_neutral

REP = ROOT / "reports"
MODELS = C.PROCESSED / "rolling_origin"
FOLDS = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25"]
ALL_FOLDS = ["headline"] + FOLDS
FOLD_TRAIN_END = {
    "headline": "2026-02-01 00:00",
    "2020-21": "2020-11-01 00:00",
    "2021-22": "2021-11-01 00:00",
    "2022-23": "2022-11-01 00:00",
    "2023-24": "2023-11-01 00:00",
    "2024-25": "2024-11-01 00:00",
}
FOLD_TEST_END = {
    "headline": "2026-04-01 00:00",
    "2020-21": "2021-04-01 00:00",
    "2021-22": "2022-04-01 00:00",
    "2022-23": "2023-04-01 00:00",
    "2023-24": "2024-04-01 00:00",
    "2024-25": "2025-04-01 00:00",
}
FULL_NAME = "utility-based (full agent)"


def load_fold_agent(store: WeatherStore, fold: str, world_name: str, risk_tol: float = 150_000.0) -> FlightDecisionAgent:
    mdir = MODELS / fold
    old_mdir, old_tend = C.MODEL_DIR, C.TRAIN_END
    old_world = os.environ.get("FLIGHT_WORLD")
    try:
        C.MODEL_DIR = mdir
        C.TRAIN_END = FOLD_TRAIN_END[fold]
        os.environ["FLIGHT_WORLD"] = world_name
        W.learned_table.cache_clear()
        hmm = WeatherHMM.load_or_fit(store)
        bn = ApproachBN.load_or_fit(store)
        hz = BLMHazard.load_or_fit(store)
        cfg = replace(C.AgentConfig(), costs=replace(C.AgentConfig().costs, risk_tolerance=risk_tol))
        return FlightDecisionAgent(store, cfg=cfg, hmm=hmm, bn=bn, blm_hazard=hz, tuned_policy=False, world=world_name)
    finally:
        C.MODEL_DIR = old_mdir
        C.TRAIN_END = old_tend
        if old_world is None:
            os.environ.pop("FLIGHT_WORLD", None)
        else:
            os.environ["FLIGHT_WORLD"] = old_world
        W.learned_table.cache_clear()


class _NoTafStore:
    def __init__(self, base: WeatherStore):
        self._base = base

    def __getattr__(self, name):
        return getattr(self._base, name)

    def latest_taf(self, station: str, as_of):
        return None

    def taf_category(self, station: str, as_of, target):
        return None


class _NoBnAgent(FlightDecisionAgent):
    def _p_missed_table(self, evidence=None):
        return np.array([0.0, 0.0, 0.0, 0.0, 1.0])


class _NearestAlternateAgent(FlightDecisionAgent):
    def decide(self, sit: FlightSituation, full: bool = False, briefing: bool = False,
               model_override=None, *, briefing_jev: bool = True):
        d = super().decide(sit, full=False, briefing=False, model_override=model_override, briefing_jev=False)
        best, chosen = None, None
        for st in sorted(C.STATIONS, key=lambda s: self.store.distance_nm(sit.dest, s)):
            if st == sit.dest:
                continue
            m = self.store.latest_metar(st, sit.time)
            if m is not None and bool(m["alt_mins_ok"]):
                chosen = st
                break
            best = best or st
        alt_name = chosen or best
        if alt_name == d.alternate:
            return d
        arrival = sit.time + pd.Timedelta(minutes=sit.eta_min)
        eta_steps = int(round(sit.eta_min / self.cfg.hold_step_min))
        alt_arrival = arrival + pd.Timedelta(minutes=30)
        airspace = Airspace({s: self.store.coords(s) for s in C.STATIONS}, self.cfg.cruise_speed_kt, self.cfg.max_leg_nm)
        divert_minutes = airspace.minutes(sit.dest, alt_name)
        p_alt = 1.0 - self._alternate_risk(alt_name, sit.time, alt_arrival)

        horizon = eta_steps + sit.holding_fuel_min // self.cfg.hold_step_min + 6
        hz = (self.blm_hazard.hazard_table(self.hmm.hazard_for(sit.dest), self.store, sit.dest, sit.time)
              if self.use_covariate_hazard else None)
        fc = self.hmm.forecast(self.store, sit.dest, sit.time, horizon_steps=horizon, durations=self.durations, hazard=hz)
        metar = self.store.latest_metar(sit.dest, sit.time)
        pireps = self.store.pireps_near(sit.dest, sit.time, self.cfg.pirep_radius_nm, self.cfg.pirep_window_h, self.cfg.pirep_max_alt_ft)
        taf = self.store.latest_taf(sit.dest, sit.time)
        taf_group = taf.prevailing(arrival) if taf else None
        taf_ws = bool(taf_group and ("WS0" in taf_group.raw or " WS" in taf_group.raw))
        headings = self.store.airports.loc[sit.dest, "rwy_headings"]
        ev_now = evidence_from_observation(metar, pireps, headings, taf_ws)
        pm_now = self._p_missed_table(ev_now)
        pm_later = self._p_missed_table({})
        steps_total = horizon + 1
        p_land = np.array([1 - (pm_now if k * self.cfg.hold_step_min <= 60 else pm_later)
                           for k in range(eta_steps, steps_total)])
        blm, lifr = C.CATEGORIES.index("BLM"), C.CATEGORIES.index("LIFR")
        rr = self.real_rates
        if rr is not None:
            p_land[:, blm] = p_land[:, lifr] * rr[(sit.dest, "BLM")]
        fz_age = self.freezing.current_age_min(self.store, sit.dest, sit.time)
        if fz_age is not None:
            still = self.freezing.still_freezing(fz_age, steps_total)[eta_steps:]
            pm_thaw = self._p_missed_table({k: v for k, v in ev_now.items() if k != "Precip"})
            thaw = np.array([1 - (pm_thaw if k * self.cfg.hold_step_min <= 60 else pm_later)
                             for k in range(eta_steps, steps_total)])
            if rr is None:
                p_land = (1 - still)[:, None] * thaw
            else:
                fz = np.full(thaw.shape[1], rr[(sit.dest, "ok+FZ")])
                fz[blm] = rr[(sit.dest, "BLM+FZ")]
                normal = np.ones(thaw.shape[1]); normal[blm] = rr[(sit.dest, "BLM")]
                thaw[:, blm] = thaw[:, lifr]
                p_land = thaw * (still[:, None] * fz + (1 - still)[:, None] * normal)
        if (rr is not None and sit.last_miss_report is not None and metar is not None
                and pd.Timestamp(metar["time"]) <= pd.Timestamp(sit.last_miss_report)):
            to_next = minutes_to_routine(sit.time, self.routine_minute(sit.dest))
            closed = [i for i, k in enumerate(range(eta_steps, steps_total)) if k * self.cfg.hold_step_min < to_next]
            p_land[closed, :] = 0.0

        model = self._make_model(fc, eta_steps, p_land, sit, divert_minutes, p_alt, self.cfg.costs)
        q = model.root_q()
        allowed = [a for a in q if d.permitted.get(a, True)]
        if not allowed:
            allowed = [a for a in q if a != APPROACH or d.permitted[APPROACH]] or list(q)
        best_act = max(allowed, key=lambda a: q[a])
        return replace(d, action=best_act, alternate=alt_name, q_values=q)


class _DeterministicReplanningAgent(FlightDecisionAgent):
    def decide(self, sit: FlightSituation, full: bool = False, briefing: bool = False,
               model_override=None, *, briefing_jev: bool = True):
        d = super().decide(sit, full=False, briefing=False, model_override=model_override, briefing_jev=False)
        arrival = sit.time + pd.Timedelta(minutes=sit.eta_min)
        eta_steps = int(round(sit.eta_min / self.cfg.hold_step_min))
        horizon = eta_steps + sit.holding_fuel_min // self.cfg.hold_step_min + 6
        hz = (self.blm_hazard.hazard_table(self.hmm.hazard_for(sit.dest), self.store, sit.dest, sit.time)
              if self.use_covariate_hazard else None)
        fc = self.hmm.forecast(self.store, sit.dest, sit.time, horizon_steps=horizon, durations=self.durations, hazard=hz)

        beliefs = fc.beliefs[eta_steps:]
        map_cats = [int(np.argmax(b)) for b in beliefs]
        det_trans = []
        for k in range(len(map_cats) - 1):
            M = np.zeros((N, N))
            M[:, map_cats[k + 1]] = 1.0
            det_trans.append(M)
        init = np.zeros(N)
        init[map_cats[0]] = 1.0

        metar = self.store.latest_metar(sit.dest, sit.time)
        pireps = self.store.pireps_near(sit.dest, sit.time, self.cfg.pirep_radius_nm, self.cfg.pirep_window_h, self.cfg.pirep_max_alt_ft)
        taf = self.store.latest_taf(sit.dest, sit.time)
        taf_group = taf.prevailing(arrival) if taf else None
        taf_ws = bool(taf_group and ("WS0" in taf_group.raw or " WS" in taf_group.raw))
        headings = self.store.airports.loc[sit.dest, "rwy_headings"]
        ev_now = evidence_from_observation(metar, pireps, headings, taf_ws)
        pm_now = self._p_missed_table(ev_now)
        pm_later = self._p_missed_table({})
        steps_total = horizon + 1
        p_land = np.array([1 - (pm_now if k * self.cfg.hold_step_min <= 60 else pm_later)
                           for k in range(eta_steps, steps_total)])
        blm, lifr = C.CATEGORIES.index("BLM"), C.CATEGORIES.index("LIFR")
        rr = self.real_rates
        if rr is not None:
            p_land[:, blm] = p_land[:, lifr] * rr[(sit.dest, "BLM")]
        fz_age = self.freezing.current_age_min(self.store, sit.dest, sit.time)
        if fz_age is not None:
            still = self.freezing.still_freezing(fz_age, steps_total)[eta_steps:]
            pm_thaw = self._p_missed_table({k: v for k, v in ev_now.items() if k != "Precip"})
            thaw = np.array([1 - (pm_thaw if k * self.cfg.hold_step_min <= 60 else pm_later)
                             for k in range(eta_steps, steps_total)])
            if rr is None:
                p_land = (1 - still)[:, None] * thaw
            else:
                fz = np.full(thaw.shape[1], rr[(sit.dest, "ok+FZ")])
                fz[blm] = rr[(sit.dest, "BLM+FZ")]
                normal = np.ones(thaw.shape[1]); normal[blm] = rr[(sit.dest, "BLM")]
                thaw[:, blm] = thaw[:, lifr]
                p_land = thaw * (still[:, None] * fz + (1 - still)[:, None] * normal)
        if (rr is not None and sit.last_miss_report is not None and metar is not None
                and pd.Timestamp(metar["time"]) <= pd.Timestamp(sit.last_miss_report)):
            to_next = minutes_to_routine(sit.time, self.routine_minute(sit.dest))
            closed = [i for i, k in enumerate(range(eta_steps, steps_total)) if k * self.cfg.hold_step_min < to_next]
            p_land[closed, :] = 0.0

        det_p_land = (p_land >= 0.5).astype(float)
        divert_min = d.details["route"]["flight_minutes"]
        p_alt_det = 1.0 if d.details["route"]["p_alternate_usable"] >= 0.5 else 0.0

        det_model = FlightDecisionModel(
            transitions=det_trans, p_land=det_p_land, initial_belief=init,
            fuel0=int(sit.holding_fuel_min), divert_minutes=divert_min, p_alt=p_alt_det,
            costs=self.cfg.costs, utility_fn=risk_neutral(), step_min=self.cfg.hold_step_min,
            missed0=sit.missed_so_far, n_dwell=1,
        )
        q = det_model.root_q()
        allowed = [a for a in q if d.permitted.get(a, True)]
        if not allowed:
            allowed = [a for a in q if a != APPROACH or d.permitted[APPROACH]] or list(q)
        best_act = max(allowed, key=lambda a: q[a])
        return replace(d, action=best_act, q_values=q)


VARIANTS = [
    "risk_neutral_R_inf",
    "deterministic_replanning",
    "no_taf_ablation",
    "no_bn_ablation",
    "nearest_alternate_ablation",
]


_WORKER_STORE = None


def _init_worker():
    global _WORKER_STORE
    _WORKER_STORE = WeatherStore.load()


def _run_variant_job(args):
    world_name, vname, fold = args
    os.environ["FLIGHT_WORLD"] = world_name
    C.TRAIN_END = FOLD_TRAIN_END[fold]
    W.learned_table.cache_clear()
    store = _WORKER_STORE or WeatherStore.load()
    base_ag = load_fold_agent(store, fold, world_name, risk_tol=math.inf if vname == "risk_neutral_R_inf" else 150_000.0)
    if vname == "risk_neutral_R_inf":
        da = base_ag
    elif vname == "deterministic_replanning":
        da = _DeterministicReplanningAgent(store, cfg=base_ag.cfg, hmm=base_ag.hmm, bn=base_ag.bn,
                                           blm_hazard=base_ag.blm_hazard, tuned_policy=False, world=world_name)
    elif vname == "no_taf_ablation":
        da = FlightDecisionAgent(_NoTafStore(store), cfg=base_ag.cfg, hmm=base_ag.hmm, bn=base_ag.bn,
                                 blm_hazard=base_ag.blm_hazard, tuned_policy=False, world=world_name)
    elif vname == "no_bn_ablation":
        da = _NoBnAgent(store, cfg=base_ag.cfg, hmm=base_ag.hmm, bn=base_ag.bn,
                        blm_hazard=base_ag.blm_hazard, tuned_policy=False, world=world_name)
    elif vname == "nearest_alternate_ablation":
        da = _NearestAlternateAgent(store, cfg=base_ag.cfg, hmm=base_ag.hmm, bn=base_ag.bn,
                                    blm_hazard=base_ag.blm_hazard, tuned_policy=False, world=world_name)
    else:
        raise ValueError(vname)

    ep_path = REP / "world_eval" / world_name / fold / "episodes.csv"
    feps = pd.read_csv(ep_path)
    ref = feps[feps["agent"] == FULL_NAME].reset_index(drop=True)
    scs = [Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel)) for r in ref.itertuples()]
    df = run_agent(store, UtilityBasedAgent(da), scs)
    df["fold"] = fold
    df["start"] = df["start"].astype(str)
    return world_name, vname, fold, df


def weather_baselines_eval(store: WeatherStore) -> dict:
    eps_clip = 1e-4
    all_rows = []
    for f in ALL_FOLDS:
        tend = FOLD_TRAIN_END[f]
        tend_ts = pd.Timestamp(tend)
        test_end = FOLD_TEST_END[f]
        ag = load_fold_agent(store, f, "strict")
        m_train = store.metar[store.metar["time"] < tend_ts]
        counts = np.bincount(m_train["category"].to_numpy(int), minlength=N).astype(float) + 1.0
        clim = counts / counts.sum()

        pts = make_scenarios(store, 600, tend, test_end, seed=11)
        for sc in pts:
            hz = ag.blm_hazard.hazard_table(ag.hmm.hazard_for(sc.dest), store, sc.dest, sc.start)
            fc_cov = ag.hmm.forecast(store, sc.dest, sc.start, horizon_steps=8, durations="semi-markov", hazard=hz)
            fc_age = ag.hmm.forecast(store, sc.dest, sc.start, horizon_steps=8, durations="semi-markov", hazard=None)
            fc_mk = ag.hmm.forecast(store, sc.dest, sc.start, horizon_steps=8, durations="markov")
            now = store.latest_metar(sc.dest, sc.start)
            c_now = int(now["category"]) if now is not None else int(np.argmax(fc_cov.filtered_now))
            pers = np.full(N, eps_clip)
            pers[c_now] = 1.0 - (N - 1) * eps_clip

            for k, lead in ((1, "15min"), (4, "1h"), (8, "2h")):
                a = store.actual_category(sc.dest, fc_cov.times[k])
                if a is None:
                    continue
                ok = float(a <= 3)
                for mname, probs in [
                    ("hmm_covariate", fc_cov.beliefs[k]),
                    ("hmm_age_only", fc_age.beliefs[k]),
                    ("hmm_markov", fc_mk.beliefs[k]),
                    ("persistence", pers),
                    ("climatology", clim),
                ]:
                    p = np.clip(np.asarray(probs, float), eps_clip, 1.0 - eps_clip)
                    p_ok = float(np.clip(np.asarray(probs, float)[:4].sum(), 0.0, 1.0))
                    all_rows.append({
                        "fold": f, "day": str(sc.start.date()), "lead": lead, "model": mname,
                        "logloss": float(-np.log(p[a])), "brier_ok": float((p_ok - ok) ** 2),
                    })
    df = pd.DataFrame(all_rows)
    res = {"n_situations_per_fold": 600, "leads": {}}
    for lead in ("15min", "1h", "2h"):
        g = df[df["lead"] == lead]
        tab = {}
        for m in ("hmm_covariate", "hmm_age_only", "hmm_markov", "persistence", "climatology"):
            gm = g[g["model"] == m]
            tab[m] = {
                "n": int(len(gm)),
                "log_loss": round(float(gm["logloss"].mean()), 4),
                "brier_at_or_above_mins": round(float(gm["brier_ok"].mean()), 4),
            }
        sub_cov = g[g["model"] == "hmm_covariate"].reset_index(drop=True)
        blocks = (sub_cov["fold"] + "|" + sub_cov["day"]).to_numpy()
        diffs = {}
        for ref in ("persistence", "climatology"):
            sub_ref = g[g["model"] == ref].reset_index(drop=True)
            diffs[f"ref_minus_hmm_cov_brier_vs_{ref}"] = block_bootstrap(
                (sub_ref["brier_ok"] - sub_cov["brier_ok"]).to_numpy(), blocks
            )
            diffs[f"ref_minus_hmm_cov_logloss_vs_{ref}"] = block_bootstrap(
                (sub_ref["logloss"] - sub_cov["logloss"]).to_numpy(), blocks
            )
        res["leads"][lead] = {"metrics": tab, "paired_skill": diffs}
    return res


def main() -> None:
    out_path = Path(__file__).resolve().parent / "part_d_results.json"
    mode = next((a for a in sys.argv[1:] if a.startswith("--")), "--all")
    store = WeatherStore.load()

    if mode in ("--all", "--weather-only"):
        print("Evaluating persistence & climatology weather baselines...")
        wb = weather_baselines_eval(store)
        out = {"weather_baselines": wb, "agent_variants": {}}
        out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("Weather baselines done:", json.dumps(wb, indent=2))
        if mode == "--weather-only":
            return
    elif out_path.exists():
        out = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        out = {"weather_baselines": {}, "agent_variants": {}}

    selected = VARIANTS
    if mode == "--nice-to-have":
        selected = ["no_taf_ablation", "no_bn_ablation"]
    jobs = [(w, v, f) for w in ("strict", "realistic") for v in selected for f in ALL_FOLDS]
    collected = {}
    if "--sequential" in sys.argv:
        # Reuse the loaded store. This is slower than a process pool but avoids duplicating
        # the large archive in memory on resource-constrained machines.
        global _WORKER_STORE
        _WORKER_STORE = store
        iterator = map(_run_variant_job, jobs)
        for w, v, f, df in iterator:
            collected.setdefault((w, v), []).append(df)
            print(f"Finished: {w} | {v} | {f}")
    else:
        # A WeatherStore is large; limit workers so the optional sweep is stable on 16 GB RAM.
        with ProcessPoolExecutor(max_workers=1, initializer=_init_worker) as pool:
            for w, v, f, df in pool.map(_run_variant_job, jobs):
                collected.setdefault((w, v), []).append(df)
                print(f"Finished: {w} | {v} | {f}")

    for world_name in ("strict", "realistic"):
        ref_frames = []
        for f in ALL_FOLDS:
            df = pd.read_csv(REP / "world_eval" / world_name / f / "episodes.csv")
            df["fold"] = f
            df["key"] = f + "|" + df["dest"] + "|" + df["start"].astype(str) + "|" + df["fuel"].astype(str)
            df["day"] = f + "|" + pd.to_datetime(df["start"]).dt.date.astype(str)
            ref_frames.append(df)
        ref_all = pd.concat(ref_frames, ignore_index=True)
        full_ref = ref_all[ref_all["agent"] == FULL_NAME].set_index("key")
        rb_goal_ref = ref_all[ref_all["agent"] == "rule-book goal-based (TAF)"].set_index("key")
        blocks = full_ref["day"].to_numpy()
        roll_mask = (full_ref["fold"] != "headline").to_numpy()

        w_res = {}
        for v in selected:
            vdf = pd.concat(collected[(world_name, v)], ignore_index=True)
            vdf["key"] = vdf["fold"] + "|" + vdf["dest"] + "|" + vdf["start"].astype(str) + "|" + vdf["fuel"].astype(str)
            vdf = vdf.set_index("key").loc[full_ref.index]
            v_regret = (vdf["cost"] - full_ref["oracle_cost"]).to_numpy(float)
            f_regret = (full_ref["cost"] - full_ref["oracle_cost"]).to_numpy(float)
            rb_regret = (rb_goal_ref["cost"] - full_ref["oracle_cost"]).to_numpy(float)
            w_res[v] = {
                "n": int(len(vdf)),
                "mean_regret_usd": round(float(v_regret.mean()), 1),
                "cvar95_regret_usd": round(float(cvar(v_regret)), 1),
                "emergencies": int((vdf["outcome"] == "EMERGENCY").sum()),
                "second_diversions": int((vdf["outcome"] == "DIVERTED2").sum()),
                "landed_%": round(100.0 * float((vdf["outcome"] == "LANDED").mean()), 1),
                "actions_differ_vs_full": int((vdf["actions"] != full_ref["actions"]).sum()),
                "variant_minus_full_all1120": block_bootstrap(v_regret - f_regret, blocks),
                "rb_goal_minus_variant_all1120": block_bootstrap(rb_regret - v_regret, blocks),
                "rolling_1000_mean_regret_usd": round(float(v_regret[roll_mask].mean()), 1),
                "rolling_1000_variant_minus_full": block_bootstrap((v_regret - f_regret)[roll_mask], blocks[roll_mask]),
            }
        out["agent_variants"][world_name] = w_res

    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved all Part D results to", out_path)


if __name__ == "__main__":
    main()
