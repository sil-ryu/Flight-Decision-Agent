"""Weeks 9, 10 and 12 - stacking three forecasts of the hold paying off (review item 7).

At a hard decision (approach banned now, holding allowed) three sources each forecast whether
the destination becomes landable before the holding fuel runs out:

    HMM   the agent's own P(land at the destination | hold now)           (W10-11 weather model)
    TAF   the share of the holding window that the latest TAF's prevailing group forecasts at or
          above landing minimums, plus a flag when no TAF covers the window  (W9 default reasoning)
    JEV   JEV's P(weather improves in time) - only on the 100 pilot decisions whose answers are
          cached (reports/jev_pilot/jev_answers.jsonl); this study makes no new JEV calls

Stacking (Wolpert 1992) learns a logistic regression on the sources' logits.  Target: the
policy-free ground truth of jev_pilot.landable_within.  Scored by cross-validated log-loss with
whole storm days held out together (averaged over five fold seeds).  The deployable stack is
HMM + TAF (no API call at decision time); it counts as adopted only if its CV log-loss beats the
Platt-recalibrated HMM alone by the pipeline's ADOPT_MARGIN, i.e. the TAF adds clear information
beyond recalibration.  JEV is reported, never deployed (the pilot's conclusion stands).

Training months only (before config.TRAIN_END).

    python -m flight_agent.evaluation.stacking --workers 10      # writes REPORTS/stacking.md
"""
from __future__ import annotations

import argparse
import json
from multiprocessing import get_context
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from .. import config as C
from ..w12_decisions.calibration import ADOPT_MARGIN, grouped_folds
from .jev_pilot import CACHE, EPS, _logit, fit_logistic, predict, scores

BLM = C.CATEGORIES.index("BLM")
SEEDS = (0, 1, 2, 3, 4)
L2 = 1.0
SOURCES = {"HMM": ["hmm"], "TAF": ["taf", "taf_missing"], "JEV": ["jev"]}

_AGENT = None


# --------------------------------------------------------------------------- features
def taf_features(store, dest: str, as_of, fuel_min: int, step_min: int = 15) -> Tuple[float, float]:
    """(share of the holding window the TAF forecasts landable, 1 if no TAF covers the window)."""
    as_of = pd.Timestamp(as_of)
    prod = store.latest_taf(dest, as_of)
    if prod is None:
        return 0.0, 1.0
    cats = []
    for k in range(1, max(1, fuel_min // step_min) + 1):
        g = prod.prevailing(as_of + pd.Timedelta(minutes=step_min * k))
        if g is not None:
            cats.append(g.category)
    if not cats:
        return 0.0, 1.0
    return float(np.mean([c < BLM for c in cats])), 0.0


def _init_worker():
    global _AGENT
    from ..agent import FlightDecisionAgent
    from ..w12_decisions.calibration import HoldCalibration
    _AGENT = FlightDecisionAgent()
    _AGENT.hold_calibration = HoldCalibration()          # the raw probability is the stack's input


def _row(args):
    dest, start, fuel = args
    from ..agent import FlightSituation
    from ..w01_agents.environment import Scenario
    from .jev_pilot import landable_within
    a = _AGENT
    d = a.decide(FlightSituation(dest, pd.Timestamp(start), holding_fuel_min=int(fuel)))
    if d.permitted.get("APPROACH", True) or not d.permitted.get("HOLD", False) or "HOLD" not in d.q_values:
        return None
    taf, miss = taf_features(a.store, dest, start, int(fuel), a.cfg.hold_step_min)
    sc = Scenario(dest, pd.Timestamp(start), int(fuel))
    return {"key": f"{dest}|{pd.Timestamp(start):%Y-%m-%d %H:%M}|{int(fuel)}", "dest": dest, "start": str(start),
            "fuel": int(fuel), "day": str(pd.Timestamp(start).date()),
            "hmm": float(d.details["decision_model"]["outcomes"]["HOLD"]["p_land_destination"]),
            "taf": taf, "taf_missing": miss, "truth": int(landable_within(a.store, sc, a.cfg))}


def _jev_answers() -> Dict[str, float]:
    from ..llm.jev_advisor import _num
    out = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            p = _num((r["opinion"] or {}).get("p_weather_improves"))
            if p is not None:
                out[r["key"]] = p
    return out


def collect(workers: int = 1, n_scenarios: int = 2000, echo=print) -> pd.DataFrame:
    """Hard training decisions: the calibration scenarios plus the JEV pilot's cached decisions."""
    from ..data.store import WeatherStore
    from .backtest import make_scenarios
    store = WeatherStore.load()
    jobs = [(s.dest, str(s.start), int(s.holding_fuel_min))
            for s in make_scenarios(store, n_scenarios, store.period[0], C.TRAIN_END, 41)]
    jev = _jev_answers()
    for k in jev:
        dest, start, fuel = k.split("|")
        if pd.Timestamp(start) < pd.Timestamp(C.TRAIN_END):
            jobs.append((dest, start, int(fuel)))
    jobs = list(dict.fromkeys((d, str(pd.Timestamp(s)), f) for d, s, f in jobs))
    echo(f"{len(jobs)} training scenarios ({len(jev)} with a cached JEV answer), {workers} workers")
    rows = []
    if workers > 1:
        with get_context("spawn").Pool(workers, initializer=_init_worker) as pool:
            for i, r in enumerate(pool.imap_unordered(_row, jobs, chunksize=8), 1):
                if r:
                    rows.append(r)
                if i % 250 == 0:
                    echo(f"  {i}/{len(jobs)} scenarios, {len(rows)} hard")
    else:
        _init_worker()
        rows = [r for r in map(_row, jobs) if r]
    df = pd.DataFrame(rows).drop_duplicates("key").sort_values(["start", "dest"]).reset_index(drop=True)
    df["jev"] = df["key"].map(jev)
    return df


# --------------------------------------------------------------------------- stacking
def design(df: pd.DataFrame, sources: List[str]) -> np.ndarray:
    cols = []
    for s in sources:
        for c in SOURCES[s]:
            cols.append(_logit(df[c]) if c in ("hmm", "jev") else df[c].to_numpy(float))
    return np.column_stack(cols)


def cv_predictions(X: np.ndarray, y: np.ndarray, groups, seed: int, l2: float = L2) -> np.ndarray:
    out = np.empty(len(y))
    for test in grouped_folds(groups, 5, seed):
        train = np.setdiff1d(np.arange(len(y)), test)
        out[test] = predict(fit_logistic(X[train], y[train], l2), X[test])
    return out


def compare(df: pd.DataFrame, stacks: List[List[str]]) -> List[Dict]:
    """CV scores (mean over fold seeds) of the base rate, the raw HMM and each stack."""
    y = df["truth"].to_numpy(float)
    groups = df["day"].to_numpy()
    rows = [{"model": "constant base rate (CV)", **_mean_scores(
                [_base_rate_cv(y, groups, s) for s in SEEDS], y)},
            {"model": "HMM as is (no fitting)", **scores(np.clip(df["hmm"].to_numpy(float), EPS, 1 - EPS), y)}]
    for st in stacks:
        X = design(df, st)
        name = "HMM recalibrated (Platt)" if st == ["HMM"] else " + ".join(st) + " (stack)"
        rows.append({"model": name, **_mean_scores([cv_predictions(X, y, groups, s) for s in SEEDS], y)})
    return rows


def _base_rate_cv(y, groups, seed):
    out = np.empty(len(y))
    for test in grouped_folds(groups, 5, seed):
        out[test] = np.delete(y, test).mean()
    return out


def _mean_scores(preds, y) -> Dict[str, float]:
    s = [scores(p, y) for p in preds]
    return {k: round(float(np.mean([x[k] for x in s])), 4) for k in s[0]}


def study(df: pd.DataFrame) -> Dict:
    full = compare(df, [["HMM"], ["TAF"], ["HMM", "TAF"]])
    by = {r["model"]: r for r in full}
    platt, stack = by["HMM recalibrated (Platt)"]["log_loss"], by["HMM + TAF (stack)"]["log_loss"]
    adopted = bool(stack <= ADOPT_MARGIN * platt)
    X = design(df, ["HMM", "TAF"])
    w = fit_logistic(X, df["truth"].to_numpy(float), L2)
    sub = df[df["jev"].notna()].reset_index(drop=True)
    jev_rows = compare(sub, [["HMM"], ["HMM", "TAF"], ["HMM", "JEV"], ["HMM", "TAF", "JEV"]]) if len(sub) >= 30 else []
    return {"train_end": str(pd.Timestamp(C.TRAIN_END)), "n": int(len(df)), "storm_days": int(df["day"].nunique()),
            "base_rate": round(float(df["truth"].mean()), 4), "adopt_margin": ADOPT_MARGIN,
            "table": full, "adopted": adopted,
            "coef": {"intercept": round(float(w[0]), 4),
                     **{c: round(float(v), 4) for c, v in zip(["logit_hmm", "taf_share", "taf_missing"], w[1:])}},
            "n_jev": int(len(sub)), "jev_base_rate": round(float(sub["truth"].mean()), 4) if len(sub) else None,
            "jev_table": jev_rows}


def to_markdown(r: Dict) -> str:
    def tab(rows):
        keys = ["model", "auc", "brier", "log_loss"]
        return (["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
                + ["| " + " | ".join(str(x[k]) for k in keys) + " |" for x in rows])
    L = ["# Stacking the HMM, the TAF and JEV for P(landable before the fuel runs out) (Weeks 9, 10, 12)", "",
         f"{r['n']} hard training decisions (approach banned, holding allowed) on {r['storm_days']} storm days "
         f"before {r['train_end']}; landable in time in {r['base_rate']:.0%}. Logistic stacking on the sources' logits, "
         "scored by storm-day-grouped 5-fold CV (mean of 5 fold seeds). No new JEV calls.", ""]
    L += tab(r["table"])
    L += ["", f"Stack coefficients (all data): {r['coef']}.", "",
          f"HMM + TAF is **{'adopted' if r['adopted'] else 'not adopted'}**: it must reach a CV log-loss of at most "
          f"{r['adopt_margin']:.0%} of the recalibrated HMM's."]
    if r["jev_table"]:
        L += ["", f"## The {r['n_jev']} pilot decisions with a cached JEV answer", "",
              f"Landable in time in {r['jev_base_rate']:.0%}. JEV is reported, never deployed "
              "(an API call at every decision; see reports/jev_pilot/pilot_report.md).", ""]
        L += tab(r["jev_table"])
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args(argv)
    df = collect(a.workers, a.n)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(C.REPORTS / "stacking_rows.csv", index=False)
    r = study(df)
    (C.MODEL_DIR / "stacking.json").write_text(json.dumps(r, indent=1))
    (C.REPORTS / "stacking.md").write_text(to_markdown(r), encoding="utf-8")
    print(to_markdown(r))


if __name__ == "__main__":
    main()
