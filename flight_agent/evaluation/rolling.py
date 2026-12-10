"""Rolling-origin evaluation over winters (action-plan item 3).

Each fold trains on every winter before its test winter and is scored on that winter only, so
the test data are always in the future of the training data (an expanding window).  The folds:

    headline   train: Nov 2015 - Jan 2026      test: Feb-Mar 2026 (the original 120 test flights)
    2020-21    train: winters 2015-16..2019-20  test: Nov 2020 - Mar 2021
    ...
    2024-25    train: winters 2015-16..2023-24  test: Nov 2024 - Mar 2025

Every fold is a separate process (Slurm array task) that sets FLIGHT_TRAIN_END / FLIGHT_TEST_END
and its own model and report folders (config.py), then runs the ordinary commands: train,
backtest, accuracy, evaluate.  `summarize` pools the rolling folds' episodes and runs the
evaluation harness on all of them, so storm days from five winters feed one block bootstrap.

    python -m flight_agent.evaluation.rolling env 3      # shell exports for fold 3
    python -m flight_agent.evaluation.rolling summarize  # after all folds finished
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from .. import config as C

ROOT_MODELS = C.PROCESSED / "rolling_origin"
import os
# where the fold reports live; FLIGHT_ROLLING_REPORTS points `summarize` at another set (e.g. reports/hazard_eval)
ROOT_REPORTS = Path(os.getenv("FLIGHT_ROLLING_REPORTS", str(C.ROOT / "reports" / "rolling_origin")))

FOLDS = [{"name": "headline", "train_end": "2026-02-01 00:00", "test_end": "2026-04-01 00:00", "n_test": 120}]
FOLDS += [{"name": f"{w}-{(w + 1) % 100:02d}", "train_end": f"{w}-11-01 00:00",
           "test_end": f"{w + 1}-04-01 00:00", "n_test": 200} for w in range(2020, 2025)]


def env(k: int) -> str:
    f = FOLDS[k]
    pairs = {"FLIGHT_FOLD": f["name"], "FLIGHT_TRAIN_END": f["train_end"], "FLIGHT_TEST_END": f["test_end"],
             "FLIGHT_MODEL_DIR": (ROOT_MODELS / f["name"]).as_posix(),
             "FLIGHT_REPORTS_DIR": (ROOT_REPORTS / f["name"]).as_posix(), "N_TEST": str(f["n_test"])}
    return "\n".join(f'export {k}="{v}"' for k, v in pairs.items())


def _episodes(name: str):
    p = ROOT_REPORTS / name / "backtest_episodes.csv"
    return pd.read_csv(p).assign(fold=name) if p.exists() else None


ABLATIONS = [("utility-based, airport weather models (ablation)", "airport"),
             ("utility-based, unconditioned transitions (ablation)", "untilted"),
             ("utility-based, untuned settings (ablation)", "untuned"),
             ("utility-based, pooled weather model (ablation)", "pooled"),
             ("utility-based, age-only durations (ablation)", "age-only"),
             ("utility-based, uncalibrated (ablation)", "uncalibrated"),
             ("utility-based, calibrated (ablation)", "calibrated")]


def _fmt_ci(d, money=True):
    f = (lambda v: f"{v:,.0f}") if money else (lambda v: f"{v:.1f}")
    return f"{f(d['mean'])} [{f(d['ci95'][0])}, {f(d['ci95'][1])}]"


def summarize():
    from ..data.store import WeatherStore
    from .harness import REFERENCE, evaluate, log_test_look, to_markdown
    store = WeatherStore.load()
    folds, per_fold = [], []
    for f in FOLDS:
        ep = _episodes(f["name"])
        if ep is None:
            print(f"fold {f['name']}: no episodes yet")
            continue
        h = json.loads((ROOT_REPORTS / f["name"] / "evaluation_harness.json").read_text())
        arts = json.loads((ROOT_MODELS / f["name"] / "course_artifacts.json").read_text())
        cal = arts.get("w12_calibration", {})
        hz_file = ROOT_MODELS / f["name"] / "blm_hazard.json"
        hz = json.loads(hz_file.read_text())["report"] if hz_file.exists() else None
        by = {r["agent"]: r for r in h["agents"]}
        paired = {p["agent"]: p for p in h["paired_vs_reference"]}
        row = {
            "fold": f["name"], "flights": h["n_flights"], "storm days": h["n_storm_days"],
            "calibration": f"{cal.get('method', '-')}{'' if cal.get('adopted') else ' (not adopted)'} n={cal.get('n', '-')}",
            "hazard CV log-loss (age -> covariates)": "-" if hz is None else
                f"{hz['cv_log_loss']['age']:.4f} -> {min(v for k, v in hz['cv_log_loss'].items() if k.startswith('covariates')):.4f}"
                f"{'' if hz['adopted'] else ' (not adopted)'}",
            "full agent cost $": by[REFERENCE]["mean_cost_usd"],
            "full agent regret $": by[REFERENCE]["mean_regret_usd"],
            "full agent agreement %": by[REFERENCE]["agreement_%"],
            "best baseline regret $": min(r["mean_regret_usd"] for r in h["agents"] if not r["agent"].startswith("utility")),
        }
        for name, short in ABLATIONS:
            if name in by:
                row[f"{short} regret $"] = by[name]["mean_regret_usd"]
                row[f"{short} - full cost $ [95% CI]"] = _fmt_ci(paired[name]["cost_diff_usd (agent - reference)"])
        per_fold.append(row)
        if f["name"] != "headline":
            folds.append(ep)
    out = {"per_fold": per_fold}
    cols = list(dict.fromkeys(k for r in per_fold for k in r))
    md = ["# Rolling-origin evaluation over winters", "",
          "Each fold trains on every earlier winter and is tested on the next one (expanding window). "
          "`headline` is the original split (test Feb-Mar 2026). Regret is against the hindsight oracle; "
          "cost differences are paired over the same flights with a block bootstrap over storm days.", "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(f"{r[c]:,}" if isinstance(r.get(c), int) else str(r.get(c, "-")) for c in cols) + " |"
           for r in per_fold]
    if folds:
        pooled = pd.concat(folds, ignore_index=True)
        res = evaluate(store, pooled)
        out["pooled_rolling"] = res
        names = sorted(pooled["fold"].unique())
        log_test_look("rolling-origin pooled harness", {"folds": names, "flights": res["n_flights"]})
        md += ["", f"## Pooled over the rolling folds ({', '.join(names)})", "",
               to_markdown(res).split("\n", 2)[2].replace("# ", "## ", 1)]
    ROOT_REPORTS.mkdir(parents=True, exist_ok=True)
    (ROOT_REPORTS / "summary.json").write_text(json.dumps(out, indent=2, default=str))
    (ROOT_REPORTS / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "env":
        print(env(int(argv[1])))
    elif argv and argv[0] == "summarize":
        summarize()
    elif argv and argv[0] == "count":
        print(len(FOLDS))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
