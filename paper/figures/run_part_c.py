"""Part C diagnostics, runtime/nodes profiling, seeds/versions, placeholder sweep, and bootstrap sensitivity.

Run from repo root:
    .venv/Scripts/python.exe -u paper/figures/run_part_c.py
"""
from __future__ import annotations

import importlib.metadata as meta
import json
import os
import platform
import sys
import time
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
from flight_agent.evaluation.backtest import run_agent
from flight_agent.evaluation.harness import block_bootstrap
from flight_agent.planning.flight_model import FlightDecisionModel
from flight_agent.w01_agents.agents import UtilityBasedAgent
from flight_agent.w01_agents.environment import Scenario
from flight_agent.w10_bayes.flight_bn import ApproachBN
from flight_agent.w11_temporal.flight_hmm import WeatherHMM
from flight_agent.w11_temporal.hazard import BLMHazard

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
FULL_NAME = "utility-based (full agent)"
STRICT_BASES = ["simple reflex", "model-based reflex", "goal-based (TAF)", "learning (tuned thresholds)"]


def hardware_and_versions() -> dict:
    ram_gb = None
    try:
        import ctypes
        class MEMSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = MEMSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        ram_gb = round(stat.ullTotalPhys / (1024 ** 3), 1)
    except Exception:
        pass
    cpu_name = platform.processor()
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        cpu_name = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except Exception:
        pass
    pkgs = ["numpy", "pandas", "scipy", "scikit-learn", "statsmodels", "pyarrow", "matplotlib", "requests", "pytest", "streamlit"]
    versions = {}
    for p in pkgs:
        try:
            versions[p] = meta.version(p)
        except meta.PackageNotFoundError:
            pass
    return {
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu": cpu_name,
        "logical_cores": os.cpu_count(),
        "ram_gb": ram_gb,
        "packages": versions,
    }


def load_fold_agent(store: WeatherStore, fold: str, world_name: str, emergency_usd: float = 2_000_000.0) -> FlightDecisionAgent:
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
        cfg = replace(C.AgentConfig(), costs=replace(C.AgentConfig().costs, emergency=emergency_usd))
        return FlightDecisionAgent(store, cfg=cfg, hmm=hmm, bn=bn, blm_hazard=hz, tuned_policy=False, world=world_name)
    finally:
        C.MODEL_DIR = old_mdir
        C.TRAIN_END = old_tend
        if old_world is None:
            os.environ.pop("FLIGHT_WORLD", None)
        else:
            os.environ["FLIGHT_WORLD"] = old_world
        W.learned_table.cache_clear()


def measure_runtime_and_nodes(store: WeatherStore) -> dict:
    eps = pd.read_csv(REP / "final_eval" / "headline" / "backtest_episodes.csv")
    ref = eps[eps["agent"] == FULL_NAME].reset_index(drop=True)
    scs = [Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel)) for r in ref.itertuples()]

    orig_solve = FlightDecisionModel._solve
    solve_counter = {"calls": 0}

    def counted_solve(self, s):
        solve_counter["calls"] += 1
        return orig_solve(self, s)

    FlightDecisionModel._solve = counted_solve
    out = {}
    try:
        for world_name in ("strict", "realistic"):
            ag = load_fold_agent(store, "headline", world_name)
            for sc in scs[:3]:
                ag.decide(FlightSituation(sc.dest, sc.start, holding_fuel_min=sc.holding_fuel_min))
            rows = []
            for sc in scs:
                solve_counter["calls"] = 0
                t0 = time.perf_counter()
                d = ag.decide(FlightSituation(sc.dest, sc.start, holding_fuel_min=sc.holding_fuel_min))
                dt_ms = (time.perf_counter() - t0) * 1000.0
                rows.append({
                    "total_ms": dt_ms,
                    **{f"stage_{k}_ms": v * 1000.0 for k, v in d.timings.items() if k != "total"},
                    "astar_expanded": int(d.details["route"]["expanded"]),
                    "expectimax_memo_states": int(d.details["decision_model"]["solved_states"]),
                    "expectimax_solve_calls": int(solve_counter["calls"]),
                })
            df = pd.DataFrame(rows)
            summary = {
                "n_decisions": int(len(df)),
                "total_ms": {
                    "mean": round(float(df["total_ms"].mean()), 2),
                    "median": round(float(df["total_ms"].median()), 2),
                    "p95": round(float(df["total_ms"].quantile(0.95)), 2),
                    "max": round(float(df["total_ms"].max()), 2),
                },
                "stages_mean_ms": {
                    c.replace("stage_", "").replace("_ms", ""): round(float(df[c].mean()), 2)
                    for c in df.columns if c.startswith("stage_")
                },
                "astar_nodes_expanded": {
                    "mean": round(float(df["astar_expanded"].mean()), 2),
                    "median": round(float(df["astar_expanded"].median()), 1),
                    "max": int(df["astar_expanded"].max()),
                },
                "expectimax_memo_states": {
                    "mean": round(float(df["expectimax_memo_states"].mean()), 1),
                    "median": round(float(df["expectimax_memo_states"].median()), 1),
                    "max": int(df["expectimax_memo_states"].max()),
                },
                "expectimax_solve_calls": {
                    "mean": round(float(df["expectimax_solve_calls"].mean()), 1),
                    "median": round(float(df["expectimax_solve_calls"].median()), 1),
                    "max": int(df["expectimax_solve_calls"].max()),
                },
            }
            full_times, mm_nodes, mm_pruned = [], [], []
            for sc in scs[:20]:
                t0 = time.perf_counter()
                d = ag.decide(FlightSituation(sc.dest, sc.start, holding_fuel_min=sc.holding_fuel_min), full=True)
                full_times.append((time.perf_counter() - t0) * 1000.0)
                mm = d.details["cross_checks"]["minimax_alphabeta"]
                mm_nodes.append(mm["nodes"])
                mm_pruned.append(mm["pruned"])
            summary["full_crosschecks_n20"] = {
                "total_ms_mean": round(float(np.mean(full_times)), 1),
                "total_ms_median": round(float(np.median(full_times)), 1),
                "minimax_nodes_mean": round(float(np.mean(mm_nodes)), 1),
                "minimax_pruned_mean": round(float(np.mean(mm_pruned)), 1),
            }
            out[world_name] = summary
            print(f"Runtime [{world_name}]: mean={summary['total_ms']['mean']} ms, "
                  f"A* mean={summary['astar_nodes_expanded']['mean']}, "
                  f"memo mean={summary['expectimax_memo_states']['mean']}")
    finally:
        FlightDecisionModel._solve = orig_solve
    return out


def sensitivity_bootstrap(diff: np.ndarray, blocks: np.ndarray, n_boot: int = 10_000, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    uniq = np.unique(blocks)
    idx = [np.flatnonzero(blocks == b) for b in uniq]
    means, tr5, tr10, meds = np.empty(n_boot), np.empty(n_boot), np.empty(n_boot), np.empty(n_boot)

    def _trim(arr, prop):
        k = int(prop * len(arr))
        if k == 0 or 2 * k >= len(arr):
            return float(arr.mean())
        s = np.sort(arr)
        return float(s[k:-k].mean())

    for i in range(n_boot):
        pick = rng.integers(0, len(uniq), size=len(uniq))
        sample = np.concatenate([idx[j] for j in pick])
        v = diff[sample]
        means[i] = v.mean()
        tr5[i] = _trim(v, 0.05)
        tr10[i] = _trim(v, 0.10)
        meds[i] = np.median(v)

    def _stat(est, arr):
        lo, hi = np.percentile(arr, [2.5, 97.5])
        return {"est": round(float(est), 1), "ci95": [round(float(lo), 1), round(float(hi), 1)]}

    nz = diff[diff != 0]
    return {
        "n": int(len(diff)),
        "n_nonzero": int(len(nz)),
        "mean": _stat(diff.mean(), means),
        "trimmed_mean_5pct": _stat(_trim(diff, 0.05), tr5),
        "trimmed_mean_10pct": _stat(_trim(diff, 0.10), tr10),
        "median_all": _stat(np.median(diff), meds),
        "nonzero_mean": round(float(nz.mean()), 1) if len(nz) else 0.0,
        "nonzero_median": round(float(np.median(nz)), 1) if len(nz) else 0.0,
    }


def rescore_and_sensitivity(store: WeatherStore) -> dict:
    res = {"rescore_sweep": {}, "bootstrap_sensitivity": {}}

    frames = []
    for f in FOLDS:
        df = pd.read_csv(REP / "final_eval" / f / "backtest_episodes.csv")
        df["fold"] = f
        df["key"] = f + "|" + df["dest"] + "|" + df["start"].astype(str) + "|" + df["fuel"].astype(str)
        df["day"] = f + "|" + pd.to_datetime(df["start"]).dt.date.astype(str)
        frames.append(df)
    ep = pd.concat(frames, ignore_index=True)
    cost = ep.pivot(index="key", columns="agent", values="cost")
    outc = ep.pivot(index="key", columns="agent", values="outcome")
    day = ep.drop_duplicates("key").set_index("key")["day"].loc[cost.index]

    sweep_strict = {}
    for E in [0, 500_000, 2_000_000, 8_000_000]:
        c_e = cost.copy()
        for col in c_e.columns:
            c_e[col] = c_e[col] + (E - 2_000_000) * outc[col].eq("EMERGENCY")
        sweep_strict[str(E)] = {}
        for b in STRICT_BASES:
            d = (c_e[b] - c_e[FULL_NAME]).to_numpy(float)
            sweep_strict[str(E)][b] = block_bootstrap(d, day.to_numpy())
    res["rescore_sweep"]["strict_rolling_1000"] = sweep_strict
    print("Computed strict rescore sweep")

    for tag, base_dir in [("realistic_prespecified_1120", REP / "world_eval" / "first_scoring" / "realistic"),
                          ("realistic_posthoc_1120", REP / "world_eval" / "realistic")]:
        w_frames = []
        for f in ALL_FOLDS:
            df = pd.read_csv(base_dir / f / "episodes.csv")
            df["fold"] = f
            df["key"] = f + "|" + df["dest"] + "|" + df["start"].astype(str) + "|" + df["fuel"].astype(str)
            df["day"] = f + "|" + pd.to_datetime(df["start"]).dt.date.astype(str)
            w_frames.append(df)
        wep = pd.concat(w_frames, ignore_index=True)
        wcost = wep.pivot(index="key", columns="agent", values="cost")
        woutc = wep.pivot(index="key", columns="agent", values="outcome")
        wday = wep.drop_duplicates("key").set_index("key")["day"].loc[wcost.index]
        wsweep = {}
        for E in [0, 500_000, 2_000_000, 8_000_000]:
            ce = wcost.copy()
            for col in ce.columns:
                ce[col] = ce[col] + (E - 2_000_000) * woutc[col].eq("EMERGENCY")
            wsweep[str(E)] = {}
            for b in ["rule-book goal-based (TAF)", "rule-book reflex"]:
                d = (ce[b] - ce[FULL_NAME]).to_numpy(float)
                wsweep[str(E)][b] = block_bootstrap(d, wday.to_numpy())
        res["rescore_sweep"][tag] = wsweep
    print("Computed realistic rescore sweep")

    emerg = outc.eq("EMERGENCY").any(axis=1)
    common = cost.index[~emerg]
    cost0 = cost.copy()
    for col in cost0.columns:
        cost0[col] = cost0[col] - 2_000_000 * outc[col].eq("EMERGENCY")

    sc_meta = ep.drop_duplicates("key").set_index("key").loc[cost.index]
    by_st = {s: g.sort_values("time") for s, g in store.metar.groupby("station")}
    fz = pd.Series([int(by_st[r.dest][by_st[r.dest]["time"] <= pd.Timestamp(r.start)].iloc[-1]["precip"]) == 3
                    for r in sc_meta.itertuples()], index=cost.index)
    no_fz = cost.index[~fz]

    strict_sens = {}
    for subset_name, df_c, idx in [
        ("all_1000_E2M", cost, cost.index),
        ("all_1000_E0", cost0, cost0.index),
        ("common_995", cost, common),
        ("no_fz_976", cost, no_fz),
    ]:
        strict_sens[subset_name] = {}
        for b in STRICT_BASES:
            d = (df_c.loc[idx, b] - df_c.loc[idx, FULL_NAME]).to_numpy(float)
            strict_sens[subset_name][b] = sensitivity_bootstrap(d, day.loc[idx].to_numpy())
    res["bootstrap_sensitivity"]["strict_rolling"] = strict_sens
    print("Computed strict bootstrap sensitivity")

    for tag, base_dir in [("realistic_posthoc", REP / "world_eval" / "realistic"),
                          ("realistic_prespecified", REP / "world_eval" / "first_scoring" / "realistic")]:
        w_frames = []
        for f in ALL_FOLDS:
            df = pd.read_csv(base_dir / f / "episodes.csv")
            df["fold"] = f
            df["key"] = f + "|" + df["dest"] + "|" + df["start"].astype(str) + "|" + df["fuel"].astype(str)
            df["day"] = f + "|" + pd.to_datetime(df["start"]).dt.date.astype(str)
            w_frames.append(df)
        wep = pd.concat(w_frames, ignore_index=True)
        wcost = wep.pivot(index="key", columns="agent", values="cost")
        wday = wep.drop_duplicates("key").set_index("key")["day"].loc[wcost.index]
        rsens = {}
        for b in ["rule-book goal-based (TAF)", "rule-book reflex",
                  "utility-based, expert BN below minimums (ablation)",
                  "utility-based, strict rules (ablation)"]:
            if b in wcost.columns:
                d = (wcost[b] - wcost[FULL_NAME]).to_numpy(float)
                rsens[b] = sensitivity_bootstrap(d, wday.to_numpy())
        res["bootstrap_sensitivity"][tag] = rsens
    print("Computed realistic bootstrap sensitivity")

    j_frames = [pd.read_csv(REP / "jev_update" / f / "rows.csv") for f in ALL_FOLDS]
    jdf = pd.concat(j_frames, ignore_index=True)
    j_head = jdf[jdf["fold"] == "headline"]
    j_ban = jdf[~jdf["now_legal"].astype(bool)]
    res["bootstrap_sensitivity"]["jev_matched"] = {
        "headline_120": sensitivity_bootstrap(
            (j_head["jev_cost"] - j_head["agent_cost"]).to_numpy(float),
            j_head["day"].to_numpy(),
        ),
        "banned_268": sensitivity_bootstrap(
            (j_ban["jev_cost"] - j_ban["agent_cost"]).to_numpy(float),
            (j_ban["fold"] + "|" + j_ban["day"]).to_numpy(),
        ),
    }
    print("Computed JEV bootstrap sensitivity")
    return res


def _run_planning_job(args):
    world_name, E, fold = args
    os.environ["FLIGHT_WORLD"] = world_name
    store = WeatherStore.load()
    feps = pd.read_csv(REP / "final_eval" / fold / "backtest_episodes.csv")
    ref = feps[feps["agent"] == "simple reflex"].reset_index(drop=True)
    scs = [Scenario(r.dest, pd.Timestamp(r.start), holding_fuel_min=int(r.fuel)) for r in ref.itertuples()]
    ag = UtilityBasedAgent(load_fold_agent(store, fold, world_name, emergency_usd=float(E)))
    df = run_agent(store, ag, scs)
    df["fold"] = fold
    return world_name, E, fold, df


def parallel_planning_sweep() -> dict:
    jobs = [(w, E, f) for w in ("strict", "realistic") for E in (500_000, 8_000_000) for f in ALL_FOLDS]
    collected = {}
    # Each worker holds a full WeatherStore; a modest pool avoids exhausting RAM on a laptop.
    with ProcessPoolExecutor(max_workers=3) as pool:
        for w, E, f, df in pool.map(_run_planning_job, jobs):
            collected.setdefault((w, str(E)), []).append(df)
            print(f"Planning sweep finished: {w} E={E:,} fold={f}")

    out = {}
    for w in ("strict", "realistic"):
        # Reference E = 2,000,000 from committed world_eval
        ref_frames = [pd.read_csv(REP / "world_eval" / w / f / "episodes.csv").assign(fold=f) for f in ALL_FOLDS]
        ref_all = pd.concat(ref_frames, ignore_index=True)
        base_df = ref_all[ref_all["agent"] == FULL_NAME].sort_values(["fold", "dest", "start", "fuel"]).reset_index(drop=True)
        comp = {
            "2000000": {
                "mean_cost_usd": round(float(base_df["cost"].mean()), 1),
                "emergencies": int((base_df["outcome"] == "EMERGENCY").sum()),
                "actions_differ_vs_2M": 0,
                "cost_differs_vs_2M": 0,
            }
        }
        for E_str in ("500000", "8000000"):
            df_e = pd.concat(collected[(w, E_str)], ignore_index=True)
            df_e["start"] = df_e["start"].astype(str)
            df_e = df_e.sort_values(["fold", "dest", "start", "fuel"]).reset_index(drop=True)
            comp[E_str] = {
                "mean_cost_usd": round(float(df_e["cost"].mean()), 1),
                "emergencies": int((df_e["outcome"] == "EMERGENCY").sum()),
                "actions_differ_vs_2M": int((df_e["actions"] != base_df["actions"]).sum()),
                "cost_differs_vs_2M": int((abs(df_e["cost"] - base_df["cost"]) > 0.5).sum()),
            }
        out[w] = comp
    return out


def main() -> None:
    out_path = Path(__file__).resolve().parent / "part_c_results.json"
    if "--planning-only" in sys.argv:
        out = json.loads(out_path.read_text(encoding="utf-8"))
        out["planning_sweep"] = parallel_planning_sweep()
        out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("Saved planning sweep to", out_path)
        return

    store = WeatherStore.load()
    out = {
        "hardware_and_versions": hardware_and_versions(),
        "seeds": {
            "scenario_sampling_headline_seed": 7,
            "scenario_sampling_test_offset": 8,
            "scenario_sampling_rolling_default": 7,
            "learning_agent_tuning_seed": 7,
            "block_bootstrap_seed": 0,
            "block_bootstrap_resamples": 10_000,
            "hmm_temper_calibration_seed": 1,
            "duration_model_check_seed": 11,
            "calibration_data_seed": 41,
            "jev_pilot_bootstrap_seed": 0,
            "reliability_cv_seeds": [0, 1, 2, 3, 4],
            "realistic_world_fallback_draw": "SHA-256(station|YYYY-MM-DD HH:MM)",
        },
        "runtime_and_nodes": measure_runtime_and_nodes(store),
        **rescore_and_sensitivity(store),
    }
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved initial Part C results to", out_path)

    out["planning_sweep"] = parallel_planning_sweep()
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved full Part C results (with planning sweep) to", out_path)


if __name__ == "__main__":
    main()
