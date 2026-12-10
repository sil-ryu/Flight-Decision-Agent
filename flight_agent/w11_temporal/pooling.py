"""Weeks 10-11 - partial pooling of the weather model across the 12 airports (review item 4).

The weather HMM learns one transition table and one set of duration hazards from all 12 airports
together (complete pooling).  Airports differ - coastal fog at KACK and KISP, radiation fog at
KORH and KALB - but estimating each airport separately (no pooling) throws away most of the data
for the rare states.  Partial pooling is the empirical-Bayes compromise: each airport's estimate is
shrunk toward the all-airport one with a Dirichlet (transition rows) or Beta (hazards) prior of
strength alpha,

    T_a[c, :] = (n_a[c, :] + alpha * T_pooled[c, :]) / (N_a[c] + alpha)
    h_a[c, b] = (leave_a[c, b] + alpha_h * h_pooled[c, b]) / (total_a[c, b] + alpha_h)

alpha = 0 is no pooling, alpha = infinity is complete pooling (the model as it was).  Both
strengths are chosen by leave-one-winter-out log-likelihood of the observed 15-minute transitions
(by month when fewer than three training winters exist); the chosen alpha is itself a finding: it
measures how much the airports really differ.  The TAF sensor model and its weight stay pooled.

    python -m flight_agent.w11_temporal.pooling fit     # add airport models to MODEL_DIR's HMM, report
"""
from __future__ import annotations

import sys
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from .. import config as C
from .flight_hmm import DWELL_BUCKETS, N, count_dwell_hazard, grid_categories

ALPHA_GRID = (1.0, 4.0, 16.0, 64.0, 256.0, 1024.0, 4096.0, np.inf)
NB = len(DWELL_BUCKETS)


def _transition_counts(seq: np.ndarray) -> np.ndarray:
    seq = np.asarray(seq, float)
    ok = ~np.isnan(seq[:-1]) & ~np.isnan(seq[1:])
    counts = np.zeros((N, N))
    np.add.at(counts, (seq[:-1][ok].astype(int), seq[1:][ok].astype(int)), 1)
    return counts


def _hazard_counts(seq: np.ndarray, T15: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    haz, total = count_dwell_hazard([seq], T15, prior_weight=0.0)
    return np.where(total > 0, haz * total, 0.0), total


def shrink_rows(counts: np.ndarray, pooled: np.ndarray, alpha: float) -> np.ndarray:
    if np.isinf(alpha):
        return pooled.copy()
    return (counts + alpha * pooled) / (counts.sum(axis=1, keepdims=True) + alpha)


def shrink_hazard(leave: np.ndarray, total: np.ndarray, pooled: np.ndarray, alpha: float) -> np.ndarray:
    if np.isinf(alpha):
        return pooled.copy()
    return (leave + alpha * pooled) / (total + alpha)


def _collect(store, train_end, T15):
    """Per station and CV group: transition counts and dwell-hazard counts."""
    end = pd.Timestamp(train_end)
    data = {}
    all_winters = set()
    for s in C.STATIONS:
        g = grid_categories(store, s, end)
        w = np.array([C.winter_of(t) for t in g.index])
        all_winters |= set(w.tolist())
        data[s] = (g.values, w, g.index.month.to_numpy())
    by_winter = len(all_winters) >= 3
    out = {}
    for s, (vals, w, month) in data.items():
        keys = w if by_winter else month
        out[s] = {}
        for k in np.unique(keys):
            seq = vals[keys == k]                              # one winter (or month) is one contiguous run
            out[s][int(k)] = (_transition_counts(seq), *_hazard_counts(seq, T15))
    return out, ("winter" if by_winter else "month")


def fit_station_models(store, T15: np.ndarray, hazard: np.ndarray, train_end=None, echo=None):
    """(T by station, hazard by station, report).  T15 / hazard: the fitted pooled model."""
    echo = echo or (lambda *_: None)
    train_end = train_end or C.TRAIN_END
    data, unit = _collect(store, train_end, T15)
    groups = sorted({k for s in data for k in data[s]})
    ll_T = {a: 0.0 for a in ALPHA_GRID}
    ll_h = {a: 0.0 for a in ALPHA_GRID}
    n_T = n_h = 0.0
    for g in groups:
        tr = {s: [v for k, v in data[s].items() if k != g] for s in data}
        tot_C = sum(c for s in tr for c, _, _ in tr[s]) + 1.0               # Laplace, as the pooled fit
        m = tot_C / tot_C.sum(axis=1, keepdims=True)
        tot_leave = sum(l for s in tr for _, l, _ in tr[s])
        tot_total = sum(t for s in tr for _, _, t in tr[s])
        h_m = 1 - np.diag(m)
        h_pool = (tot_leave + 4.0 * h_m[:, None]) / (tot_total + 4.0)
        for s in data:
            if g not in data[s]:
                continue
            c_te, l_te, t_te = data[s][g]
            c_tr = sum(c for c, _, _ in tr[s]) if tr[s] else np.zeros((N, N))
            l_tr = sum(l for _, l, _ in tr[s]) if tr[s] else np.zeros((N, NB))
            t_tr = sum(t for _, _, t in tr[s]) if tr[s] else np.zeros((N, NB))
            n_T += c_te.sum()
            n_h += t_te.sum()
            for a in ALPHA_GRID:
                Ta = np.clip(shrink_rows(c_tr, m, a), 1e-9, 1)
                ll_T[a] += float((c_te * np.log(Ta)).sum())
                ha = np.clip(shrink_hazard(l_tr, t_tr, h_pool, a), 1e-9, 1 - 1e-9)
                ll_h[a] += float((l_te * np.log(ha) + (t_te - l_te) * np.log(1 - ha)).sum())
    a_T = max(ALPHA_GRID, key=lambda a: ll_T[a])
    a_h = max(ALPHA_GRID, key=lambda a: ll_h[a])
    T_by, h_by, rows = {}, {}, []
    for s in data:
        c = sum(v[0] for v in data[s].values())
        lv = sum(v[1] for v in data[s].values())
        tt = sum(v[2] for v in data[s].values())
        T_by[s] = shrink_rows(c, T15, a_T)
        h_by[s] = shrink_hazard(lv, tt, hazard, a_h)
        rows.append({"airport": s, "15-min steps": int(c.sum()),
                     "P(BLM stays 15 min)": round(float(T_by[s][4, 4]), 3),
                     "P(LIFR -> BLM)": round(float(T_by[s][3, 4]), 3),
                     "BLM ends in 15 min, <1 h old": round(float(h_by[s][4, 0]), 3),
                     "BLM ends in 15 min, >=4 h old": round(float(h_by[s][4, 3]), 3)})
    fmt = lambda a: "complete pooling" if np.isinf(a) else f"{a:g}"
    report = {
        "train_end": str(pd.Timestamp(train_end)), "cv_unit": unit, "cv_groups": [str(g) for g in groups],
        "transitions_cv_log_loss": {fmt(a): round(-ll_T[a] / max(n_T, 1), 6) for a in ALPHA_GRID},
        "hazard_cv_log_loss": {fmt(a): round(-ll_h[a] / max(n_h, 1), 6) for a in ALPHA_GRID},
        "alpha_transitions": fmt(a_T), "alpha_hazard": fmt(a_h),
        "pooled": {"P(BLM stays 15 min)": round(float(T15[4, 4]), 3), "P(LIFR -> BLM)": round(float(T15[3, 4]), 3),
                   "BLM ends in 15 min, <1 h old": round(float(hazard[4, 0]), 3),
                   "BLM ends in 15 min, >=4 h old": round(float(hazard[4, 3]), 3)},
        "airports": rows,
        "adopted": not (np.isinf(a_T) and np.isinf(a_h)),
    }
    echo(f"held-out log-loss per transition: complete pooling {-ll_T[np.inf] / n_T:.5f}, "
         f"chosen alpha {fmt(a_T)} {-ll_T[a_T] / n_T:.5f}; hazards: complete {-ll_h[np.inf] / n_h:.5f}, "
         f"alpha {fmt(a_h)} {-ll_h[a_h] / n_h:.5f}")
    return T_by, h_by, report


def to_markdown(rep: Dict) -> str:
    def tbl(rows):
        keys = list(rows[0].keys())
        return ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)] + \
               ["| " + " | ".join(str(r.get(k, "")) for k in keys) + " |" for r in rows]
    L = ["# Partial pooling of the weather model across airports (Weeks 10-11)", "",
         f"Training data before {rep['train_end']}; leave-one-{rep['cv_unit']}-out over {', '.join(rep['cv_groups'])}.", "",
         "## Held-out log-loss per observed 15-minute step (lower is better)", ""]
    L += tbl([{"prior strength alpha": a, "transitions": rep["transitions_cv_log_loss"][a],
               "duration hazards": rep["hazard_cv_log_loss"][a]} for a in rep["transitions_cv_log_loss"]])
    L += ["", f"Chosen: alpha = {rep['alpha_transitions']} for the transition rows, {rep['alpha_hazard']} for the "
              f"duration hazards -> **{'airport models adopted' if rep['adopted'] else 'complete pooling kept'}**.", "",
          "## Airport estimates after shrinkage", "",
          "Pooled: " + ", ".join(f"{k} {v}" for k, v in rep["pooled"].items()), ""]
    L += tbl(rep["airports"])
    return "\n".join(L) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["fit"]:
        print(__doc__)
        return
    from ..data.store import WeatherStore
    from .flight_hmm import WeatherHMM
    store = WeatherStore.load()
    hmm = WeatherHMM.load_or_fit(store)
    T_by, h_by, rep = fit_station_models(store, hmm.T15, hmm.hazard, echo=print)
    hmm.set_station_models(T_by, h_by, rep)
    hmm.save()
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    (C.REPORTS / "pooling.md").write_text(to_markdown(rep), encoding="utf-8")
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
