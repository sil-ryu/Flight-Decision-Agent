"""Weeks 10-11 - weather transitions that depend on the current conditions (review item 8).

The HMM's 15-minute transition rows T[c] are the same whatever the dew point, trend or hour.
This module learns a proportional-odds (ordered logit) tilt of those rows.  Categories are
ordered VFR < MVFR < IFR < LIFR < BLM, so with F_c(k) = P(next <= k | now c):

    logit F_c,x(k) = logit F_c(k) - (z - zbar_c) . beta          k = 0 .. 3

F_c comes from the base row (pooled or airport, item 4), z are standardised METAR covariates
(visibility and ceiling against minimums, their one-hour trends, dew-point spread, wind, rain,
snow, freezing precipitation, hour of day) and zbar_c their training mean in category c.  At
average conditions the tilt returns the base row exactly; beta > 0 pushes toward worse weather.
Only beta (11 numbers, shared by all categories and airports) is learned, by maximum
likelihood with a small ridge on the 15-minute transitions of the training winters.  The
log-likelihood is concave in beta, so Newton's method with step halving finds the optimum.

Only the row of the category reported now is tilted (the covariates describe the weather now).
In the semi-Markov chain the tilt changes both where the weather goes on a change (the jump
distribution) and when (the dwell hazard's odds are shifted by the tilt of the leave
probability); the below-minimums row is left to the covariate hazard (hazard.py) when that is in use.

Validated leave-one-winter-out against the untilted rows; adopted only if it wins overall.  Used by the
agent only with FLIGHT_ORDERED_LOGIT=1 (config.APPLY_TRANSITION_TILT): it wins one step ahead, but
not in the agent's full forecast or decisions (reports/tilt_eval/summary.md).

    python -m flight_agent.w11_temporal.ordered_logit fit      # adds it to MODEL_DIR/weather_hmm.pkl
"""
from __future__ import annotations

import json
import sys
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from .hazard import FEATURES as HAZARD_FEATURES, features as hazard_features
from .hmm import HMM

N = len(C.CATEGORIES)
BLM = C.CATEGORIES.index("BLM")
FEATURES = HAZARD_FEATURES[:11]                  # the METAR covariates (the TAF is the HMM's evidence)
L2 = 10.0
ALPHA = 1.0                                       # add-alpha smoothing of the base rows
EPS = 1e-6


def _sig(a):
    return 1 / (1 + np.exp(-np.clip(a, -35, 35)))


def _logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def cumulative_logits(T: np.ndarray) -> np.ndarray:
    """N x (N-1) thresholds logit P(next <= k | now c) of transition rows."""
    return _logit(np.cumsum(T, axis=1)[:, :-1])


def tilt_rows(T: np.ndarray, eta: np.ndarray) -> np.ndarray:
    """Rows of T shifted by eta[c] on the cumulative-logit scale (eta > 0 = worse)."""
    F = _sig(cumulative_logits(T) - np.asarray(eta, float)[:, None])
    F = np.maximum.accumulate(F, axis=1)
    out = np.diff(np.column_stack([np.zeros(len(T)), F, np.ones(len(T))]), axis=1)
    out = np.maximum(out, 0)
    return out / out.sum(axis=1, keepdims=True)


def tilt_hazard(hazard: np.ndarray, T: np.ndarray, T_x: np.ndarray, skip: Optional[int] = None) -> np.ndarray:
    """Shift each category's dwell hazards by the change in its leave odds (proportional odds)."""
    shift = _logit(1 - np.diag(T_x)) - _logit(1 - np.diag(T))
    if skip is not None:
        shift[skip] = 0.0
    return _sig(_logit(hazard) + shift[:, None])


# --------------------------------------------------------------------------- data
def training_rows(store, train_end=None) -> pd.DataFrame:
    """One row per observed 15-minute transition before train_end: station, time, now, next, covariates."""
    from .flight_hmm import grid_categories
    end = pd.Timestamp(train_end or C.TRAIN_END)
    frames = []
    for s in C.STATIONS:
        g = grid_categories(store, s, end)
        x = g.values
        ok = ~np.isnan(x[:-1]) & ~np.isnan(x[1:])
        t = g.index[:-1][ok]
        X = hazard_features(store, s, t, taf=False)[:, :len(FEATURES)]
        df = pd.DataFrame(X, columns=FEATURES)
        df.insert(0, "station", s)
        df.insert(1, "time", t)
        df.insert(2, "now", x[:-1][ok].astype(int))
        df.insert(3, "next", x[1:][ok].astype(int))
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    m = out["time"].dt.month
    out["winter"] = np.where(m >= 7, out["time"].dt.year, out["time"].dt.year - 1)
    return out


def count_rows(now: np.ndarray, nxt: np.ndarray, alpha: float = ALPHA) -> np.ndarray:
    c = np.full((N, N), alpha)
    np.add.at(c, (now, nxt), 1)
    return c / c.sum(axis=1, keepdims=True)


# --------------------------------------------------------------------------- the model
class TransitionTilt:
    def __init__(self, beta, mean, std, zbar, report: Optional[Dict] = None, adopted: bool = False):
        self.beta, self.mean, self.std = np.asarray(beta, float), np.asarray(mean, float), np.asarray(std, float)
        self.zbar = np.asarray(zbar, float)                    # N x features (standardised)
        self.report, self.adopted = report or {}, adopted

    def eta(self, x: np.ndarray) -> np.ndarray:
        """Shift per current category for one covariate vector x (raw units)."""
        z = (np.asarray(x, float) - self.mean) / self.std
        return (z[None, :] - self.zbar) @ self.beta

    def conditioned(self, T: np.ndarray, x: np.ndarray, now: Optional[int]) -> np.ndarray:
        """T with only the row of the category reported now tilted: the covariates describe the
        weather now, so they say nothing reliable about rows of other categories (and the
        leave-one-winter-out validation scores exactly this row)."""
        if now is None:
            return T
        eta = np.zeros(N)
        eta[now] = self.eta(x)[now]
        return tilt_rows(T, eta)

    def covariates(self, store, station: str, as_of):
        """(covariates now, category of the latest report) - no look-ahead; category None if stale."""
        as_of = pd.Timestamp(as_of)
        g = store._metar_by_station[station]
        i = int(np.searchsorted(g["time"].values, as_of.to_datetime64(), side="right")) - 1
        if i < 0 or (as_of - pd.Timestamp(g["time"].values[i])) > pd.Timedelta(minutes=75):
            return None, None
        x = hazard_features(store, station, [as_of], taf=False)[0, :len(FEATURES)]
        return x, int(g["category"].values[i])

    # ---------------------------------------------------------------- fitting
    @staticmethod
    def _standardise(X):
        mean, std = X.mean(0), X.std(0)
        std[std < 1e-9] = 1.0
        return mean, std

    @staticmethod
    def _zbar(Z, now):
        zb = np.zeros((N, Z.shape[1]))
        for c in range(N):
            if (now == c).any():
                zb[c] = Z[now == c].mean(0)
        return zb

    @classmethod
    def fit_beta(cls, X, now, nxt, T, l2: float = L2, iters: int = 50):
        """Maximum-likelihood beta with thresholds fixed to T's cumulative logits."""
        mean, std = cls._standardise(X)
        Z = (X - mean) / std
        zbar = cls._zbar(Z, now)
        D = Z - zbar[now]
        th = cumulative_logits(T)                                     # N x (N-1)
        big = np.full(len(now), 60.0)
        up = np.where(nxt < N - 1, th[now, np.minimum(nxt, N - 2)], big)
        lo = np.where(nxt > 0, th[now, np.maximum(nxt - 1, 0)], -big)
        beta = np.zeros(D.shape[1])

        def parts(b):
            eta = D @ b
            su, sl = _sig(up - eta), _sig(lo - eta)
            p = np.maximum(su - sl, 1e-300)
            return eta, su, sl, p

        def objective(b):
            return float(np.log(parts(b)[3]).sum() - 0.5 * l2 * b @ b)

        f = objective(beta)
        for _ in range(iters):
            eta, su, sl, p = parts(beta)
            fu, fl = su * (1 - su), sl * (1 - sl)
            g_eta = -(fu - fl) / p
            h_eta = ((fu * (1 - 2 * su) - fl * (1 - 2 * sl)) * p - (fu - fl) ** 2) / p ** 2
            grad = D.T @ g_eta - l2 * beta
            H = (D * h_eta[:, None]).T @ D - l2 * np.eye(len(beta))
            step = np.linalg.solve(H, grad)
            t = 1.0
            while t > 1e-6:
                b_new = beta - t * step
                f_new = objective(b_new)
                if f_new >= f:
                    break
                t /= 2
            else:
                break
            done = abs(f_new - f) < 1e-9 * max(1.0, abs(f))
            beta, f = b_new, f_new
            if done:
                break
        return beta, mean, std, zbar

    @staticmethod
    def log_loss_rows(T_rows: np.ndarray, nxt: np.ndarray) -> float:
        """Mean log-loss when each transition i has its own predicted row T_rows[i]."""
        return float(-np.mean(np.log(np.maximum(T_rows[np.arange(len(nxt)), nxt], 1e-12))))

    @staticmethod
    def predicted_rows(T, now, X, beta, mean, std, zbar) -> np.ndarray:
        Z = (X - mean) / std
        eta = np.einsum("ij,j->i", Z - zbar[now], beta)
        F = _sig(cumulative_logits(T)[now] - eta[:, None])
        F = np.maximum.accumulate(F, axis=1)
        P = np.diff(np.column_stack([np.zeros(len(now)), F, np.ones(len(now))]), axis=1)
        return np.maximum(P, 0)

    @classmethod
    def fit(cls, store, train_end=None, echo=print) -> "TransitionTilt":
        rows = training_rows(store, train_end)
        X, now, nxt = rows[FEATURES].to_numpy(float), rows["now"].to_numpy(), rows["next"].to_numpy()
        winters = rows["winter"].to_numpy()
        echo(f"{len(rows):,} transitions in {len(np.unique(winters))} winters")
        per, tot_b, tot_x, n_tot = [], 0.0, 0.0, 0
        for w in np.unique(winters):
            tr, te = winters != w, winters == w
            T = count_rows(now[tr], nxt[tr])
            b, m, s, zb = cls.fit_beta(X[tr], now[tr], nxt[tr], T)
            base = cls.log_loss_rows(T[now[te]], nxt[te])
            tilt = cls.log_loss_rows(cls.predicted_rows(T, now[te], X[te], b, m, s, zb), nxt[te])
            changes = te & (now != nxt)
            per.append({"winter": f"{w}-{str(w + 1)[2:]}", "transitions": int(te.sum()),
                        "changes": int(changes.sum()),
                        "untilted log-loss": round(base, 5), "tilted log-loss": round(tilt, 5),
                        "better": bool(tilt < base)})
            tot_b += base * te.sum(); tot_x += tilt * te.sum(); n_tot += te.sum()
            echo(f"  {per[-1]['winter']}: untilted {base:.5f}, tilted {tilt:.5f}")
        T = count_rows(now, nxt)
        beta, mean, std, zbar = cls.fit_beta(X, now, nxt, T)
        cv_b, cv_x = tot_b / n_tot, tot_x / n_tot
        wins = sum(r["better"] for r in per)
        adopted = bool(cv_x < cv_b and wins > len(per) / 2)
        report = {"train_end": str(pd.Timestamp(train_end or C.TRAIN_END)), "n": int(len(rows)), "l2": L2,
                  "cv_untilted": round(cv_b, 5), "cv_tilted": round(cv_x, 5),
                  "winters_better": f"{wins} of {len(per)}", "per_winter": per, "adopted": adopted,
                  "coefficients": [{"feature": f, "beta (per SD)": round(float(b), 4),
                                    "odds ratio toward worse, per SD": round(float(np.exp(b)), 3)}
                                   for f, b in zip(FEATURES, beta)]}
        return cls(beta, mean, std, zbar, report, adopted)

    def to_markdown(self) -> str:
        r = self.report
        L = ["# Weather transitions conditioned on the current conditions (ordered logit, item 8)", "",
             f"{r['n']:,} training transitions (15 min) before {r['train_end']}. Leave-one-winter-out log-loss of the "
             f"next category: untilted rows {r['cv_untilted']:.5f}, tilted {r['cv_tilted']:.5f}; better in "
             f"{r['winters_better']} winters -> **{'adopted' if r['adopted'] else 'not adopted'}**.", ""]
        for title, rows in (("Per held-out winter", r["per_winter"]), ("Coefficients (all training data)", r["coefficients"])):
            keys = list(rows[0].keys())
            L += [f"## {title}", "", "| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
            L += ["| " + " | ".join(str(x[k]) for k in keys) + " |" for x in rows] + [""]
        return "\n".join(L)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] != "fit":
        print(__doc__)
        return
    from ..data.store import WeatherStore
    from .flight_hmm import WeatherHMM
    store = WeatherStore.load()
    hmm = WeatherHMM.load_or_fit(store)
    # use the class from its package path: under `python -m` this module is __main__, and a model
    # pickled as __main__.TransitionTilt could not be loaded by any other program
    from flight_agent.w11_temporal.ordered_logit import TransitionTilt as Tilt
    m = Tilt.fit(store, hmm.train_end)
    hmm.set_transition_model(m)
    hmm.save()
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    (C.REPORTS / "ordered_logit.md").write_text(m.to_markdown(), encoding="utf-8")
    print(m.to_markdown())


if __name__ == "__main__":
    main()
