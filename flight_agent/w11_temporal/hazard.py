"""Week 11 - a covariate hazard model of how long below-minimums weather lasts.

The hold decision turns on one quantity: will the destination become landable before the
holding fuel runs out?  The semi-Markov weather model (flight_hmm.py) answers it with a
hazard that depends only on how long the category has lasted:

    h(c, age bucket) = P(category c ends in the next 15 min | it has lasted `age`)

For the below-minimums state (BLM) this module replaces that table with a discrete-time
logistic hazard model (Singer & Willett 1993) that also sees the conditions now:

    logit h = beta[age bucket] + gamma . x + u[airport]

    x = how far below minimums the visibility and ceiling are, their change over the last
        hour, dew-point spread, wind, precipitation type, time of day, and whether the
        latest TAF expects conditions at or above minimums an hour from now
    u = airport effects, shrunk toward zero by an L2 penalty (partial pooling: an airport
        with few spells borrows strength from the others)

It is fitted as ordinary logistic regression on a long table with one row per 15-minute
interval of every below-minimums spell in the training months: "did the spell end in this
interval?".  Spells whose start was not observed (left-censored) are left out and spells cut
by a data gap contribute rows up to the gap (right-censored), exactly as the age-only table
is counted, so with the age buckets alone the model reproduces that table.

The agent uses it by swapping the BLM row of the semi-Markov hazard table for the hazards
predicted from the conditions at decision time (frozen over the 1-2 h planning horizon); the
rest of the HMM, the TAF sensor model and expectimax are unchanged.  A learned component
replaces the hand-written one only if it beats it, and only while the destination is below minimums
(the conditions it was fitted on; otherwise the age-only table is used): the covariate model is adopted only when
its held-out log-loss (leave-one-winter-out) is lower than the age-only model's, pooled and
in most held-out winters.

    python -m flight_agent.w11_temporal.hazard fit       # fit on the training months, save, report
"""
from __future__ import annotations

import json
import sys
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from .flight_hmm import DWELL_BUCKETS, dwell_bucket, grid_categories

BLM = C.CATEGORIES.index("BLM")
NB = len(DWELL_BUCKETS)
BUCKET_NAMES = ["<1 h", "1-2 h", "2-4 h", ">=4 h"]
FEATURES = ["vis_vs_minimums", "ceiling_vs_minimums", "vis_trend_1h", "ceiling_trend_1h", "dewpoint_spread_f",
            "wind_kt", "rain", "snow", "freezing", "hour_sin", "hour_cos", "taf_lifts_within_1h", "taf_missing"]
FILE = "blm_hazard.json"
AIRPORT_L2_GRID = (1.0, 10.0, 100.0, 1e4)       # 1e4 ~ complete pooling (no airport effects)
FEATURE_L2 = 1.0                                # on standardised features
CLEAR_STEPS = (2, 4, 6)                         # P(clear within 30 / 60 / 90 min) checks
VA_STEPS = 8                                    # Venn-Abers tables for "landable within 15 .. 120 min" (W12)
EPS = 1e-6


# --------------------------------------------------------------------------- features
def _log_vis(v):
    return np.log(np.maximum(np.nan_to_num(np.asarray(v, float), nan=10.0), 1 / 16))


def _log_ceiling(c):
    return np.log(np.clip(np.nan_to_num(np.asarray(c, float), nan=99999.0), 50.0, 5000.0))


def features(store, station: str, times, taf: bool = True) -> np.ndarray:
    """Covariates at each time, from reports issued at or before it (no look-ahead).
    taf=False skips the (slow, per-row) TAF columns and leaves them zero."""
    idx = pd.DatetimeIndex(times)
    t_q = idx.values
    g = store._metar_by_station[station]
    t = g["time"].values
    i = np.searchsorted(t, t_q, side="right") - 1
    have = i >= 0
    i0 = np.maximum(i, 0)
    hour_ago = t_q - np.timedelta64(60, "m")
    j = np.searchsorted(t, hour_ago, side="right") - 1
    j0 = np.maximum(j, 0)
    fresh = (j >= 0) & ((hour_ago - t[j0]) <= np.timedelta64(90, "m"))
    lv, lc = _log_vis(g["vis"].values), _log_ceiling(g["ceiling"].values)
    X = np.zeros((len(idx), len(FEATURES)))
    X[:, 0] = np.clip(lv[i0] - np.log(C.MIN_VIS_SM), -3, 3)
    X[:, 1] = np.clip(lc[i0] - np.log(C.MIN_CEILING_FT), -3, 3)
    X[:, 2] = np.where(fresh, np.clip(lv[i0] - lv[j0], -3, 3), 0.0)
    X[:, 3] = np.where(fresh, np.clip(lc[i0] - lc[j0], -3, 3), 0.0)
    spread = g["tmpf"].values.astype(float) - g["dwpf"].values.astype(float)
    X[:, 4] = np.clip(np.nan_to_num(spread[i0], nan=2.0), 0, 15)
    X[:, 5] = np.clip(np.nan_to_num(g["sknt"].values.astype(float)[i0], nan=5.0), 0, 30)
    precip = g["precip"].values.astype(int)[i0]
    X[:, 6], X[:, 7], X[:, 8] = precip == 1, precip == 2, precip == 3
    local = ((idx.hour + idx.minute / 60 - 5) % 24).to_numpy(float)        # EST
    X[:, 9], X[:, 10] = np.sin(2 * np.pi * local / 24), np.cos(2 * np.pi * local / 24)
    for k, tk in enumerate(idx if taf else []):
        prod = store.latest_taf(station, tk)
        grp = prod.prevailing(tk + pd.Timedelta(hours=1)) if prod is not None else None
        if grp is None:
            X[k, 12] = 1.0
        else:
            X[k, 11] = float(grp.category < BLM)
    X[~have] = 0.0
    return X


def training_rows(store, train_end=None) -> pd.DataFrame:
    """One row per 15-min interval of every below-minimums spell with a known start, before
    train_end: dwell (steps so far), ended (left BLM in the next step), spell id, covariates."""
    end = pd.Timestamp(train_end or C.TRAIN_END)
    frames = []
    for s in C.STATIONS:
        grid = grid_categories(store, s, end)
        x, times = grid.values, grid.index
        cur, d, known, spell = None, 0, False, 0
        rows_i, rows_d, rows_y, rows_s = [], [], [], []
        for k in range(len(x)):
            if np.isnan(x[k]):
                cur, d, known, spell = None, 0, False, spell + 1
                continue
            v = int(x[k])
            if cur is None:
                cur, d, known = v, 0, False
                continue
            if known and cur == BLM:
                rows_i.append(k - 1)
                rows_d.append(d)
                rows_y.append(v != cur)
                rows_s.append(spell)
            if v == cur:
                d += 1
            else:
                cur, d, known, spell = v, 0, True, spell + 1
        if not rows_i:
            continue
        t_rows = times[np.array(rows_i)]
        df = pd.DataFrame(features(store, s, t_rows), columns=FEATURES)
        df.insert(0, "station", s)
        df.insert(1, "time", t_rows)
        df.insert(2, "dwell", rows_d)
        df.insert(3, "ended", np.array(rows_y, dtype=int))
        df.insert(4, "spell", [f"{s}:{q}" for q in rows_s])
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["bucket"] = [dwell_bucket(int(q)) for q in out["dwell"]]
    return out


# --------------------------------------------------------------------------- penalised logistic regression
def _sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def fit_logistic(Z: np.ndarray, y: np.ndarray, penalty: np.ndarray, iters: int = 60) -> np.ndarray:
    """Newton-Raphson for L2-penalised logistic regression (penalty per coefficient)."""
    w = np.zeros(Z.shape[1])
    for _ in range(iters):
        p = _sigmoid(Z @ w)
        grad = Z.T @ (p - y) + penalty * w
        H = (Z * (p * (1 - p))[:, None]).T @ Z + np.diag(penalty + 1e-9)
        step = np.linalg.solve(H, grad)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def log_loss(p, y) -> float:
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


class _Design:
    """Builds the design matrix for one model variant; standardisation is learned on the fitting rows."""

    def __init__(self, kind: str, airports: List[str], rows: pd.DataFrame, airport_l2: float = 100.0):
        self.kind, self.airports, self.airport_l2 = kind, list(airports), airport_l2
        X = rows[FEATURES].to_numpy(float)
        self.mean, self.sd = X.mean(0), X.std(0)
        self.sd[self.sd < 1e-9] = 1.0

    def matrix(self, buckets: np.ndarray, X: np.ndarray, stations) -> np.ndarray:
        n = len(buckets)
        if self.kind == "markov":
            return np.ones((n, 1))
        B = np.zeros((n, NB))
        B[np.arange(n), buckets] = 1.0
        if self.kind == "age":
            return B
        Zx = (X - self.mean) / self.sd
        A = np.zeros((n, len(self.airports)))
        pos = {a: i for i, a in enumerate(self.airports)}
        for r, s in enumerate(stations):
            if s in pos:
                A[r, pos[s]] = 1.0
        return np.hstack([B, Zx, A])

    def penalty(self) -> np.ndarray:
        if self.kind == "markov":
            return np.zeros(1)
        if self.kind == "age":
            return np.zeros(NB)
        return np.concatenate([np.zeros(NB), np.full(len(FEATURES), FEATURE_L2),
                               np.full(len(self.airports), self.airport_l2)])

    def from_rows(self, rows: pd.DataFrame) -> np.ndarray:
        return self.matrix(rows["bucket"].to_numpy(int), rows[FEATURES].to_numpy(float), rows["station"])


def _fit(kind: str, rows: pd.DataFrame, airport_l2: float = 100.0):
    des = _Design(kind, C.STATIONS, rows, airport_l2)
    w = fit_logistic(des.from_rows(rows), rows["ended"].to_numpy(float), des.penalty())
    return des, w


def _bucket_hazards(des: _Design, w: np.ndarray, rows: pd.DataFrame) -> np.ndarray:
    """n x NB: hazard of each row's conditions in every age bucket (covariates frozen)."""
    X, st = rows[FEATURES].to_numpy(float), rows["station"].to_numpy()
    return np.column_stack([_sigmoid(des.matrix(np.full(len(rows), b), X, st) @ w) for b in range(NB)])


def p_clear_within(hb: np.ndarray, dwell: np.ndarray, k: int) -> np.ndarray:
    """P(the spell ends within k steps) from per-bucket hazards, the age advancing each step."""
    stay = np.ones(len(dwell))
    for j in range(k):
        b = np.array([dwell_bucket(int(q) + j) for q in dwell])
        stay *= 1 - hb[np.arange(len(dwell)), b]
    return 1 - stay


def observed_clear_within(rows: pd.DataFrame, k: int):
    """(cleared, known) per row: did the spell end within k steps, and is that observed (not censored)."""
    last = rows.groupby("spell").agg(end_d=("dwell", "max"))
    ended = rows.groupby("spell")["ended"].max()
    end_d = rows["spell"].map(last["end_d"]).to_numpy()
    fin = rows["spell"].map(ended).to_numpy().astype(bool)
    d = rows["dwell"].to_numpy()
    cleared = fin & (end_d <= d + k - 1)
    known = cleared | (end_d >= d + k - 1)
    return cleared, known


def _groups(rows: pd.DataFrame) -> np.ndarray:
    """Leave-one-winter-out when there are >= 3 training winters, else 5 folds of whole storm days."""
    winters = np.array([C.winter_of(t) for t in rows["time"]])
    if len(np.unique(winters)) >= 3:
        return winters
    days = pd.DatetimeIndex(rows["time"]).normalize()
    codes = pd.factorize(days)[0]
    return codes % 5


# --------------------------------------------------------------------------- the model
class BLMHazard:
    def __init__(self, design: Optional[_Design], w: Optional[np.ndarray], adopted: bool, report: Dict,
                 venn_abers: Optional[Dict] = None):
        self.design, self.w, self.adopted, self.report = design, w, adopted, report
        self.venn_abers = venn_abers or {}          # k -> VennAbers for P(landable within k x 15 min)

    # ------------------------------------------------------------------ learning
    @classmethod
    def fit(cls, store, train_end=None, echo=None) -> "BLMHazard":
        echo = echo or (lambda *_: None)
        train_end = str(pd.Timestamp(train_end or C.TRAIN_END))
        rows = training_rows(store, train_end)
        y = rows["ended"].to_numpy(float)
        groups = _groups(rows)
        echo(f"{len(rows):,} interval rows from {rows['spell'].nunique():,} below-minimums spells, "
             f"{len(np.unique(groups))} cross-validation groups")
        variants = [("markov", None), ("age", None)] + [("covariates", l2) for l2 in AIRPORT_L2_GRID]
        oof = {v: np.zeros(len(rows)) for v in variants}
        oof_hb = {v: np.zeros((len(rows), NB)) for v in variants}
        for g in np.unique(groups):
            tr, te = groups != g, groups == g
            for v in variants:
                des, w = _fit(v[0], rows[tr], v[1] or 100.0)
                oof[v][te] = _sigmoid(des.from_rows(rows[te]) @ w)
                oof_hb[v][te] = _bucket_hazards(des, w, rows[te])
        cv = {}
        for v in variants:
            per = {str(g): log_loss(oof[v][groups == g], y[groups == g]) for g in np.unique(groups)}
            cv[v] = {"pooled": log_loss(oof[v], y), "per_group": per}
        cov_variants = [v for v in variants if v[0] == "covariates"]
        best = min(cov_variants, key=lambda v: cv[v]["pooled"])
        age = ("age", None)
        wins = sum(cv[best]["per_group"][g] < cv[age]["per_group"][g] for g in cv[age]["per_group"])
        n_groups = len(cv[age]["per_group"])
        adopted = cv[best]["pooled"] < cv[age]["pooled"] and wins > n_groups / 2
        # P(clear within 30 / 60 / 90 min), held-out predictions vs what happened
        clear = []
        for k in CLEAR_STEPS:
            cleared, known = observed_clear_within(rows, k)
            row = {"within": f"{15 * k} min", "n": int(known.sum()), "observed": round(float(cleared[known].mean()), 3)}
            for name, v in (("markov", ("markov", None)), ("age only", age), ("covariates", best)):
                p = p_clear_within(oof_hb[v], rows["dwell"].to_numpy(), k)[known]
                row[f"{name} predicted"] = round(float(p.mean()), 3)
                row[f"{name} Brier"] = round(float(np.mean((p - cleared[known]) ** 2)), 4)
            clear.append(row)
        # reliability of the covariate model's P(clear within 60 min), by quintile of the prediction
        cleared, known = observed_clear_within(rows, 4)
        p60 = p_clear_within(oof_hb[best], rows["dwell"].to_numpy(), 4)[known]
        o60 = cleared[known]
        edges = np.quantile(p60, np.linspace(0, 1, 6))
        bins = np.clip(np.searchsorted(edges, p60, side="right") - 1, 0, 4)
        reliability = [{"quintile": q + 1, "n": int((bins == q).sum()), "predicted": round(float(p60[bins == q].mean()), 3),
                        "observed": round(float(o60[bins == q].mean()), 3)} for q in range(5) if (bins == q).any()]
        # W12 Venn-Abers: calibration tables from the held-out predictions, and a leave-one-group-out check
        from ..w12_decisions.venn_abers import VennAbers, evaluate_held_out
        va_tables, va_eval = {}, []
        dwell = rows["dwell"].to_numpy()
        for k in range(1, VA_STEPS + 1):
            cl, kn = observed_clear_within(rows, k)
            pk = p_clear_within(oof_hb[best], dwell, k)
            va_tables[k] = VennAbers.from_pairs(pk[kn], cl[kn])
            if k in CLEAR_STEPS:
                va_eval.append({"within": f"{15 * k} min",
                                **evaluate_held_out(pk[kn], cl[kn].astype(float), groups[kn])})
        des, w = _fit("covariates", rows, best[1])
        coefs = [{"term": f"age {BUCKET_NAMES[b]} (intercept)", "coef": round(float(w[b]), 3),
                  "odds ratio": "-", "15-min hazard at mean conditions": round(float(_sigmoid(w[b])), 3)} for b in range(NB)]
        coefs += [{"term": f"{f} (per SD = {des.sd[i]:.2f})", "coef": round(float(w[NB + i]), 3),
                   "odds ratio": round(float(np.exp(w[NB + i])), 2), "15-min hazard at mean conditions": "-"}
                  for i, f in enumerate(FEATURES)]
        airports = {a: round(float(w[NB + len(FEATURES) + i]), 3) for i, a in enumerate(des.airports)}
        report = {
            "train_end": train_end, "rows": int(len(rows)), "spells": int(rows["spell"].nunique()),
            "ended_rate": round(float(y.mean()), 4), "cv_groups": [str(g) for g in np.unique(groups)],
            "cv_log_loss": {f"{v[0]}{'' if v[1] is None else f' (airport L2 {v[1]:g})'}": round(cv[v]["pooled"], 5)
                            for v in variants},
            "chosen_airport_l2": best[1], "groups_better_than_age_only": f"{wins} of {n_groups}",
            "cv_log_loss_per_group": {"age only": {g: round(x, 5) for g, x in cv[age]["per_group"].items()},
                                      "covariates": {g: round(x, 5) for g, x in cv[best]["per_group"].items()}},
            "clear_within": clear, "reliability_60min": reliability,
            "coefficients": coefs, "airport_effects": airports, "adopted": bool(adopted),
            "venn_abers": va_eval,
        }
        echo(f"held-out log-loss: Markov {cv[('markov', None)]['pooled']:.4f}, age only {cv[age]['pooled']:.4f}, "
             f"covariates {cv[best]['pooled']:.4f} (better in {wins} of {n_groups} groups) -> "
             f"{'adopted' if adopted else 'not adopted'}")
        return cls(des, w, adopted, report, va_tables)

    # ------------------------------------------------------------------ use
    def bucket_hazards(self, store, station: str, as_of) -> np.ndarray:
        """P(below minimums ends in the next 15 min | conditions at as_of), per age bucket."""
        X = features(store, station, [pd.Timestamp(as_of)])
        h = np.array([_sigmoid(float(self.design.matrix(np.array([b]), X, [station])[0] @ self.w)) for b in range(NB)])
        return np.clip(h, 1e-3, 0.999)

    def landable_within(self, store, station: str, as_of, dwell_steps: int, steps: int) -> Dict:
        """P(below minimums ends within `steps` x 15 min) from the conditions now, with its Venn-Abers
        interval (W12): how sure the model is about this number."""
        hb = self.bucket_hazards(store, station, as_of)[None, :]
        k = int(max(1, min(steps, VA_STEPS)))
        p = float(p_clear_within(hb, np.array([dwell_steps]), k)[0])
        out = {"within_min": 15 * k, "p": round(p, 4)}
        if k in self.venn_abers:
            p0, p1 = self.venn_abers[k].interval(p)
            out.update(interval=[round(p0, 4), round(p1, 4)], width=round(p1 - p0, 4))
        return out

    @staticmethod
    def applies(store, station: str, as_of) -> bool:
        """The covariates describe a below-minimums spell only while one is in progress: the model was
        fitted on such intervals only, so it is used only when the latest report is below minimums."""
        m = store.latest_metar(station, pd.Timestamp(as_of))
        return m is not None and int(m["category"]) == BLM

    def hazard_table(self, base: np.ndarray, store, station: str, as_of) -> Optional[np.ndarray]:
        """The semi-Markov hazard table with its BLM row replaced by this model's prediction, or None
        when the destination is not below minimums now (then the age-only table stays in use)."""
        if not self.applies(store, station, as_of):
            return None
        out = np.array(base, float).copy()
        out[BLM] = self.bucket_hazards(store, station, as_of)
        return out

    # ------------------------------------------------------------------ persistence
    def to_dict(self) -> Dict:
        d = self.design
        return {"w": self.w.tolist(), "mean": d.mean.tolist(), "sd": d.sd.tolist(), "airports": d.airports,
                "airport_l2": d.airport_l2, "features": FEATURES, "adopted": self.adopted, "report": self.report,
                "venn_abers": {str(k): v.to_dict() for k, v in self.venn_abers.items()}}

    @classmethod
    def from_dict(cls, data: Dict) -> "BLMHazard":
        if data.get("features") != FEATURES:
            raise ValueError("saved hazard model uses a different feature set")
        des = _Design.__new__(_Design)
        des.kind, des.airports, des.airport_l2 = "covariates", data["airports"], data["airport_l2"]
        des.mean, des.sd = np.array(data["mean"]), np.array(data["sd"])
        if "venn_abers" not in data:
            raise ValueError("saved hazard model has no Venn-Abers tables")
        from ..w12_decisions.venn_abers import VennAbers
        va = {int(k): VennAbers.from_dict(v) for k, v in data["venn_abers"].items()}
        return cls(des, np.array(data["w"]), bool(data["adopted"]), data["report"], va)

    def save(self, path=None):
        path = path or C.MODEL_DIR / FILE
        path.write_text(json.dumps(self.to_dict(), indent=1, default=str))

    @classmethod
    def load_or_fit(cls, store, rebuild: bool = False, echo=None) -> "BLMHazard":
        path = C.MODEL_DIR / FILE
        if path.exists() and not rebuild:
            try:
                model = cls.from_dict(json.loads(path.read_text()))
                if model.report.get("train_end") == str(pd.Timestamp(C.TRAIN_END)):
                    return model
            except (ValueError, KeyError):
                pass                                      # older format or other split: refit
        model = cls.fit(store, echo=echo)
        model.save(path)
        return model


def to_markdown(rep: Dict) -> str:
    def tbl(rows):
        keys = list(rows[0].keys())
        return ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)] + \
               ["| " + " | ".join(str(r.get(k, "")) for k in keys) + " |" for r in rows]
    L = ["# Below-minimums hazard model (Week 11)", "",
         f"Training data before {rep['train_end']}: {rep['rows']:,} 15-minute intervals from {rep['spells']:,} "
         f"below-minimums spells; {100 * rep['ended_rate']:.1f}% of intervals end the spell. "
         f"Cross-validation groups: {', '.join(rep['cv_groups'])}.", "",
         "## Held-out log-loss per 15-minute interval (lower is better)", ""]
    L += tbl([{"model": k, "log-loss": v} for k, v in rep["cv_log_loss"].items()])
    L += ["", f"Covariate model (airport L2 {rep['chosen_airport_l2']:g}) better than age only in "
              f"{rep['groups_better_than_age_only']} held-out groups -> **{'adopted' if rep['adopted'] else 'not adopted'}**.", "",
          "## P(landable within 30 / 60 / 90 min), held-out", ""]
    L += tbl(rep["clear_within"])
    L += ["", "## Reliability of the covariate model's P(landable within 60 min), held-out quintiles", ""]
    L += tbl(rep["reliability_60min"])
    if rep.get("venn_abers"):
        L += ["", "## Venn-Abers intervals on P(landable within ...), leave one group out (W12)", "",
              "Raw = the hazard model's held-out probability; Venn-Abers = the merged probability p1 / (1 - p0 + p1). "
              "Width = p1 - p0, the model's own uncertainty about the number.", ""]
        L += tbl(rep["venn_abers"])
    L += ["", "## Coefficients (final fit on all training rows)", ""]
    L += tbl(rep["coefficients"])
    L += ["", "Airport effects (log-odds, shrunk toward 0): " +
          ", ".join(f"{a} {v:+.2f}" for a, v in rep["airport_effects"].items())]
    return "\n".join(L) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["fit"]:
        print(__doc__)
        return
    from ..data.store import WeatherStore
    store = WeatherStore.load()
    model = BLMHazard.fit(store, echo=print)
    C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model.save()
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    (C.REPORTS / "blm_hazard.md").write_text(to_markdown(model.report), encoding="utf-8")
    print(to_markdown(model.report))


if __name__ == "__main__":
    main()
