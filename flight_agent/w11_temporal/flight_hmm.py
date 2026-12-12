"""Week 11 applied: an HMM of the destination's flight category, learned from the data.

* Hidden state: flight category (VFR, MVFR, IFR, LIFR, BLM = below landing minimums)
  on a 15-minute grid.
* Transition model: counted from consecutive 15-minute METAR states in the training
  months (Laplace smoothed), pooled over the 12 stations.
* Sensor 1 - METAR: near-perfect sensor (accuracy 0.97, errors to adjacent categories).
* Sensor 2 - TAF: the forecast is treated as a *noisy sensor of the future state*.
  Its sensor model P(TAF category | actual category, lead time) is a forecast-verification
  confusion matrix learned per lead-time bucket.  Because TAF errors are correlated from
  hour to hour (the conditional-independence assumption is violated) the likelihood is
  tempered with an exponent w calibrated on training data.

Forecast for a decision = filtering on the past 6 h of METARs, then forward-backward
over the future window with TAF evidence.  That gives P(category at each future step),
the conditioned transition matrices the planner uses, and the Viterbi most-likely
evolution ("when is it most likely to clear?").

Durations (semi-Markov).  A first-order chain leaves a state with the same probability
every step, so state durations are geometric.  The training data disagree: a below-
minimums spell that has just started ends within 15 min ~23 % of the time, one that has
lasted 2 h only ~6-10 %.  Fog and snow persist, so a Markov forecast is over-optimistic
about long events.  The fix is the textbook state augmentation: the hidden state becomes
(category, dwell), where dwell = 15-min steps spent in the category so far (capped at
D_MAX).  The hazard h(c, dwell) = P(leave c | dwell) is learned per dwell bucket from
observed run lengths (left-censored runs are not used); where it goes is the Markov
jump distribution.  The augmented chain is still an HMM, so filtering, smoothing,
Viterbi and conditioned transitions are unchanged; the METAR history now also tells the
filter *how long* the current conditions have lasted.
"""
from __future__ import annotations

import pickle
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from ..progress import Progress, Throttle, emit
from .hmm import HMM

LEAD_BUCKETS = [(0, 3), (3, 6), (6, 12), (12, 31)]
N = len(C.CATEGORIES)
# dwell buckets in 15-min steps: <1 h, 1-2 h, 2-4 h, >=4 h (hourly METARs make finer bins noisy)
DWELL_BUCKETS = [(0, 4), (4, 8), (8, 16), (16, 10**9)]
D_MAX = 16                                   # dwell counter saturates at 4 h
DURATION_MODELS = ("semi-markov", "markov")
TEMPER_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)          # candidate weights on the TAF evidence


def dwell_bucket(d: int) -> int:
    for i, (a, b) in enumerate(DWELL_BUCKETS):
        if a <= d < b:
            return i
    return len(DWELL_BUCKETS) - 1


def count_dwell_hazard(sequences, T15: np.ndarray, prior_weight: float = 4.0):
    """Hazard h[c, bucket] = P(category changes in the next 15 min | it has lasted `dwell`).

    Runs are only counted once their start has been seen (a run already in progress at the
    start of a series or after a data gap has unknown age).  Estimates are shrunk towards
    the Markov leave probability 1 - T15[c, c] with `prior_weight` pseudo-observations."""
    nb = len(DWELL_BUCKETS)
    leave, total = np.zeros((N, nb)), np.zeros((N, nb))
    for seq in sequences:
        cur, d, known = None, 0, False
        for x in seq:
            if np.isnan(x):
                cur, d, known = None, 0, False
                continue
            x = int(x)
            if cur is None:
                cur, d, known = x, 0, False
                continue
            if known:
                total[cur, dwell_bucket(d)] += 1
                if x != cur:
                    leave[cur, dwell_bucket(d)] += 1
            if x == cur:
                d += 1
            else:
                cur, d, known = x, 0, True
    h_markov = 1 - np.diag(T15)
    num, den = leave + prior_weight * h_markov[:, None], total + prior_weight
    hazard = np.divide(num, den, out=np.tile(h_markov[:, None], (1, nb)), where=den > 0)
    return hazard, total


def expand_transitions(T15: np.ndarray, hazard: np.ndarray, d_max: int = D_MAX) -> np.ndarray:
    """Augmented (category, dwell) transition matrix; index = cat * (d_max + 1) + dwell.

    (c, d) -> (c, min(d+1, d_max))  with prob 1 - h(c, d)
    (c, d) -> (c', 0)               with prob h(c, d) * J[c, c'],  J = Markov jump distribution."""
    K = d_max + 1
    J = T15 * (1 - np.eye(N))
    J = J / J.sum(axis=1, keepdims=True)
    M = np.zeros((N * K, N * K))
    for c in range(N):
        for d in range(K):
            h = hazard[c, dwell_bucket(d)]
            M[c * K + d, c * K + min(d + 1, d_max)] += 1 - h
            for c2 in range(N):
                if c2 != c:
                    M[c * K + d, c2 * K] += h * J[c, c2]
    return M


def project(joint: np.ndarray, K: int) -> np.ndarray:
    """Marginal over categories of a belief over (category, dwell) states."""
    joint = np.asarray(joint)
    return joint.reshape(*joint.shape[:-1], N, K).sum(axis=-1)


def lead_bucket(hours: float) -> int:
    for i, (a, b) in enumerate(LEAD_BUCKETS):
        if a <= hours < b:
            return i
    return len(LEAD_BUCKETS) - 1


def metar_likelihood(cat: int, accuracy: float = 0.97) -> np.ndarray:
    like = np.full(N, (1 - accuracy) / 10)
    for j in (cat - 1, cat + 1):
        if 0 <= j < N:
            like[j] = (1 - accuracy) / 2
    like[cat] = accuracy
    return like


@dataclass
class CategoryForecast:
    station: str
    as_of: pd.Timestamp
    times: List[pd.Timestamp]                 # step 0 = as_of, step k = as_of + 15k min
    filtered_now: np.ndarray                  # P(category now | METARs), 5 categories
    beliefs: np.ndarray                       # (H+1) x 5, smoothed with TAF evidence
    prediction_only: np.ndarray               # (H+1) x 5, no TAF (pure chain prediction)
    transitions: List[np.ndarray]             # H conditioned matrices over chain states (planner)
    taf_categories: List[Optional[int]]       # prevailing TAF category per step
    viterbi: List[int]
    sources: List[str] = field(default_factory=list)
    durations: str = "markov"                 # "semi-markov" or "markov"
    n_dwell: int = 1                          # chain state = cat * n_dwell + dwell
    joint_beliefs: Optional[np.ndarray] = None    # (H+1) x (5 * n_dwell)
    cat_transitions: Optional[List[np.ndarray]] = None   # H matrices 5 x 5 (dwell marginalised)
    base_transition: Optional[np.ndarray] = None   # the chain used (beyond the TAF window: unconditioned)

    def dwell_posterior(self, step: int, cat: int) -> np.ndarray:
        """P(dwell | category, evidence) at a step, in 15-min steps."""
        if self.n_dwell == 1:
            return np.ones(1)
        w = self.joint_beliefs[step][cat * self.n_dwell:(cat + 1) * self.n_dwell]
        return w / w.sum() if w.sum() > 0 else np.full(self.n_dwell, 1 / self.n_dwell)

    def expected_dwell_min(self, step: int = 0, cat: Optional[int] = None) -> float:
        """How long the (most likely) category has lasted, in minutes (capped at 4 h)."""
        cat = int(np.argmax(self.beliefs[step])) if cat is None else cat
        return float(self.dwell_posterior(step, cat) @ (15 * np.arange(self.n_dwell)))

    def p_at_or_better(self, step: int, cat: int) -> float:
        return float(self.beliefs[step][: cat + 1].sum())

    def p_meets_minimums_within(self, steps: int) -> float:
        """Chance of reaching landing minimums at any of the next `steps` grid points."""
        below = C.CAT_INDEX["BLM"] * self.n_dwell
        remaining = self.joint_beliefs[0].copy()
        for transition in self.transitions[:steps]:
            remaining = remaining @ transition
            remaining[:below] = 0.0
        return float(np.clip(1.0 - remaining.sum(), 0, 1)) if steps else 0.0

    def expected_clearing_step(self, target: int = 2) -> Optional[int]:
        """First step where the Viterbi path reaches category <= target (e.g. IFR or better)."""
        for k, c in enumerate(self.viterbi):
            if c <= target:
                return k
        return None


class WeatherHMM:
    def __init__(self, T15: np.ndarray, taf_emission: np.ndarray, temper: float,
                 obs_accuracy: float = 0.97, train_end: str = C.TRAIN_END,
                 hazard: Optional[np.ndarray] = None):
        self.T15 = T15
        self.taf_emission = taf_emission                  # bucket x actual x taf
        self.temper = temper
        self.obs_accuracy = obs_accuracy
        self.train_end = train_end
        self.hmm = HMM(T15, np.full(N, 1 / N))
        self.hazard_counts = None
        self.set_hazard(hazard if hazard is not None else np.tile((1 - np.diag(T15))[:, None],
                                                                  (1, len(DWELL_BUCKETS))))
        self.temper_by_model = {"semi-markov": temper, "markov": temper}

    def set_hazard(self, hazard: np.ndarray):
        self.hazard = hazard
        self.semi = HMM(expand_transitions(self.T15, hazard), np.full(N * (D_MAX + 1), 1 / (N * (D_MAX + 1))))

    # ---------------------------------------------------------------- airport models (partial pooling)
    def set_station_models(self, T_by: dict, hazard_by: dict, report: dict):
        """Per-airport transition rows and duration hazards, shrunk toward the pooled ones (pooling.py)."""
        self.station_T15, self.station_hazard, self.pooling = T_by, hazard_by, report
        self._station_chains = {}

    def use_station_models(self) -> bool:
        on = getattr(self, "station_models_on", None)          # per-instance override (ablations)
        return bool(getattr(self, "station_T15", None)) and (C.APPLY_POOLING if on is None else on)

    def T15_for(self, station: Optional[str]) -> np.ndarray:
        return self.station_T15[station] if self.use_station_models() and station in self.station_T15 else self.T15

    def hazard_for(self, station: Optional[str]) -> np.ndarray:
        return self.station_hazard[station] if self.use_station_models() and station in self.station_hazard else self.hazard

    # ---------------------------------------------------------------- conditioned transitions (ordered logit)
    def set_transition_model(self, m):
        """Covariate tilt of the transition rows (ordered_logit.py); used only if adopted."""
        self.transition_model = m

    def use_transition_model(self) -> bool:
        m = getattr(self, "transition_model", None)
        return bool(m is not None and m.adopted and C.APPLY_TRANSITION_TILT)

    def without_transition_model(self) -> "WeatherHMM":
        """The same model with transition rows that ignore the current conditions (ablation)."""
        import copy
        twin = copy.copy(self)
        twin.transition_model = None
        return twin

    def with_station_models(self) -> "WeatherHMM":
        """The same model using its airport models whatever the switch says (ablation)."""
        import copy
        twin = copy.copy(self)
        twin.station_models_on, twin._station_chains = True, {}
        return twin

    def without_station_models(self) -> "WeatherHMM":
        """The same model with complete pooling (ablation)."""
        import copy
        twin = copy.copy(self)
        twin.station_T15, twin.station_hazard, twin._station_chains = {}, {}, {}
        return twin

    def chain(self, durations: str, station: Optional[str] = None):
        """(HMM, states per category) for a duration model (and an airport, if airport models exist)."""
        if station is not None and self.use_station_models() and station in self.station_T15:
            key = (durations, station)
            cache = getattr(self, "_station_chains", None)
            if cache is None:
                cache = self._station_chains = {}
            if key not in cache:
                T = self.station_T15[station]
                if durations == "markov":
                    cache[key] = (HMM(T, np.full(N, 1 / N)), 1)
                elif durations == "semi-markov":
                    K = D_MAX + 1
                    cache[key] = (HMM(expand_transitions(T, self.station_hazard[station]), np.full(N * K, 1 / (N * K))), K)
                else:
                    raise ValueError(f"durations must be one of {DURATION_MODELS}")
            return cache[key]
        if durations == "markov":
            return self.hmm, 1
        if durations == "semi-markov":
            return self.semi, D_MAX + 1
        raise ValueError(f"durations must be one of {DURATION_MODELS}")

    def markov_hazard(self) -> np.ndarray:
        return 1 - np.diag(self.T15)

    # ---------------------------------------------------------------- learning
    @classmethod
    def fit(cls, store, train_end: str = C.TRAIN_END, alpha: float = 1.0,
            calibrate: bool = True, progress: Progress = None) -> "WeatherHMM":
        end = pd.Timestamp(train_end)
        stations = len(C.STATIONS)
        emit(progress, "start", "hmm_transitions", total=stations)
        seqs = []
        for i, s in enumerate(C.STATIONS):
            seqs.append(grid_categories(store, s, end).values)
            emit(progress, "step", "hmm_transitions", done=i + 1, total=stations, item=s)
        T15 = HMM.count_transitions(seqs, N, alpha)
        emit(progress, "metric", "hmm_transitions", name="transition_matrix", value=T15,
             steps=int(sum(np.sum(~np.isnan(q)) for q in seqs)))
        emit(progress, "end", "hmm_transitions")

        emit(progress, "start", "hmm_taf", total=stations)
        counts = np.full((len(LEAD_BUCKETS), N, N), alpha)
        for i, s in enumerate(C.STATIONS):
            hourly = store.hourly_categories(s)
            for prod in store.tafs[s]:
                if prod.issued >= end:
                    break
                t0 = prod.issued.ceil("h")
                for h in range(0, 30):
                    T = t0 + pd.Timedelta(hours=h)
                    if T >= prod.valid_end or T >= end:
                        break
                    g = prod.prevailing(T)
                    a = hourly.get(T, np.nan)
                    if g is None or pd.isna(a):
                        continue
                    lead = (T - prod.issued).total_seconds() / 3600
                    counts[lead_bucket(lead), int(a), g.category] += 1
            emit(progress, "step", "hmm_taf", done=i + 1, total=stations, item=s)
        emission = counts / counts.sum(axis=2, keepdims=True)
        acc = [float(np.trace(counts[b] - alpha) / max((counts[b] - alpha).sum(), 1)) for b in range(len(LEAD_BUCKETS))]
        emit(progress, "metric", "hmm_taf", name="taf_accuracy_by_lead",
             leads=[f"{a}-{b} h" for a, b in LEAD_BUCKETS], value=acc,
             pairs=int((counts - alpha).sum()))
        emit(progress, "end", "hmm_taf")

        emit(progress, "start", "hmm_durations", total=1)
        hazard, hcounts = count_dwell_hazard(seqs, T15)
        model = cls(T15, emission, temper=0.5, hazard=hazard)
        model.hazard_counts = hcounts
        # Weeks 10-11: airport models by partial pooling (kept only if they beat complete pooling held out)
        from .pooling import fit_station_models
        T_by, h_by, pool_rep = fit_station_models(store, T15, hazard, train_end)
        if pool_rep["adopted"]:
            model.set_station_models(T_by, h_by, pool_rep)
        else:
            model.pooling = pool_rep
        emit(progress, "step", "hmm_durations", done=1, total=1)
        emit(progress, "metric", "hmm_durations", name="hazard", value=hazard,
             markov=model.markov_hazard(), categories=C.CATEGORIES,
             buckets=["< 1 h", "1-2 h", "2-4 h", ">= 4 h"])
        emit(progress, "end", "hmm_durations")
        if calibrate:
            cells = len(DURATION_MODELS) * len(TEMPER_GRID)
            emit(progress, "start", "hmm_calibration", total=cells)
            for j, dm in enumerate(DURATION_MODELS):
                model.temper_by_model[dm] = model.calibrate_temper(store, end, durations=dm, progress=progress,
                                                                   offset=j * len(TEMPER_GRID), cells_total=cells)
            model.temper = model.temper_by_model["semi-markov"]
            emit(progress, "metric", "hmm_calibration", name="chosen_temper", value=model.temper_by_model)
            emit(progress, "end", "hmm_calibration")
        return model

    def calibrate_temper(self, store, end: pd.Timestamp, n_points: int = 300, seed: int = 1,
                         durations: str = "semi-markov", progress: Progress = None, offset: int = 0,
                         cells_total: int = len(TEMPER_GRID)) -> float:
        """Pick the tempering exponent that minimises log-loss of the actual category
        1-3 h ahead on training decision points (proper scoring rule).  Calibrated
        separately per duration model: a more persistent chain needs a different weight
        on the (correlated) TAF evidence."""
        rng = np.random.default_rng(seed)
        start = store.period[0] + pd.Timedelta(hours=12)
        span_h = int((end - start).total_seconds() // 3600) - 6
        hours = pd.date_range(start, periods=span_h, freq="h")
        offsets = np.flatnonzero(hours.month.isin(C.SEASON_MONTHS))     # skip the Apr-Oct gaps
        points = [(C.STATIONS[rng.integers(len(C.STATIONS))],
                   start + pd.Timedelta(hours=int(offsets[rng.integers(len(offsets))]),
                                        minutes=int(rng.choice([0, 20, 40]))))
                  for _ in range(n_points)]
        best_w, best_loss = 0.5, np.inf
        tick = Throttle(progress, "hmm_calibration", cells_total * len(points))
        for i, w in enumerate(TEMPER_GRID):
            loss, n = 0.0, 0
            for p_i, (st, t) in enumerate(points):
                tick((offset + i) * len(points) + p_i + 1, model=durations, w=w)
                fc = self.forecast(store, st, t, horizon_steps=12, durations=durations, temper=w)
                for k in (4, 8, 12):
                    a = store.actual_category(st, fc.times[k])
                    if a is not None:
                        loss -= np.log(fc.beliefs[k][a] + 1e-9)
                        n += 1
            if n and loss / n < best_loss:
                best_w, best_loss = w, loss / n
            emit(progress, "metric", "hmm_calibration", name="temper_logloss", model=durations, w=w,
                 value=loss / max(n, 1), n=n)
        return best_w

    # ---------------------------------------------------------------- inference
    def taf_likelihood(self, taf_cat: int, lead_h: float, temper: Optional[float] = None) -> np.ndarray:
        w = self.temper if temper is None else temper
        return self.taf_emission[lead_bucket(lead_h)][:, taf_cat] ** w

    def forecast(self, store, station: str, as_of, horizon_steps: int = 12,
                 history_h: float = 6.0, durations: str = "semi-markov",
                 temper: Optional[float] = None, hazard: Optional[np.ndarray] = None) -> CategoryForecast:
        """`hazard` (semi-Markov only) replaces the learned age-only hazard table for this forecast,
        e.g. the covariate hazard of the below-minimums state (hazard.py)."""
        as_of = pd.Timestamp(as_of)
        hmm, K = self.chain(durations, station)
        T_x = None
        if self.use_transition_model():                  # W10-11 item 8: rows tilted by the conditions now
            from .ordered_logit import tilt_hazard
            tm, T_base = self.transition_model, self.T15_for(station)
            T_x = tm.conditioned(T_base, *tm.covariates(store, station, as_of))
        if T_x is not None or (hazard is not None and durations == "semi-markov"):
            if durations == "semi-markov":
                hz = hazard if hazard is not None else self.hazard_for(station)
                if T_x is not None:                       # the BLM row is the covariate hazard's when given
                    hz = tilt_hazard(hz, T_base, T_x, skip=C.CATEGORIES.index("BLM") if hazard is not None else None)
                hmm = HMM(expand_transitions(T_x if T_x is not None else self.T15_for(station), hz),
                          np.full(N * K, 1 / (N * K)))
            else:
                hmm = HMM(T_x, np.full(N, 1 / N))
        w = self.temper_by_model.get(durations, self.temper) if temper is None else temper
        lift = (lambda like: like) if K == 1 else (lambda like: np.repeat(like, K))   # emissions ignore dwell
        # ---- filtering on recent METARs (15-minute grid); also infers how long the
        #      current category has lasted (semi-Markov)
        start = as_of - pd.Timedelta(hours=history_h)
        window = store.metar_window(station, start, as_of)
        grid = pd.date_range(start, as_of, freq="15min")
        evidence, sources = [], []
        for a, b in zip(grid[:-1], grid[1:]):
            obs = window[(window["time"] > a) & (window["time"] <= b)]
            if len(obs):
                evidence.append(lift(metar_likelihood(int(obs["category"].iloc[-1]), self.obs_accuracy)))
            else:
                evidence.append(None)
        prior = hmm.stationary()
        f_now = hmm.forward(evidence, prior)[-1] if evidence else prior
        if len(window):
            sources.append(window["source_id"].iloc[-1])

        # ---- future window with TAF evidence (forward-backward)
        prod = store.latest_taf(station, as_of)
        if prod is not None:
            sources.append("TAF:" + prod.product_id)
        times = [as_of + pd.Timedelta(minutes=15 * k) for k in range(horizon_steps + 1)]
        fut_ev, taf_cats = [], [None]
        for k in range(1, horizon_steps + 1):
            t = times[k]
            cat = None
            if prod is not None:
                g = prod.prevailing(t)
                cat = None if g is None else g.category
            taf_cats.append(cat)
            if cat is not None and k % 4 == 0:            # one TAF reading per hour
                lead = (t - prod.issued).total_seconds() / 3600
                fut_ev.append(lift(self.taf_likelihood(cat, lead, w)))
            else:
                fut_ev.append(None)
        sm = hmm.smooth(fut_ev, prior=f_now)
        joint = np.vstack([_now_smoothed(hmm, f_now, fut_ev), sm])
        pred = [f_now]
        for _ in range(horizon_steps):
            pred.append(hmm.predict(pred[-1]))
        trans = hmm.conditioned_transitions(fut_ev)
        # Viterbi whose initial message is the filtered belief now: first "evidence" f_now / prior
        vit, _ = hmm.viterbi([f_now / np.maximum(prior @ hmm.T, 1e-300)] + fut_ev, prior=prior)
        vit = [c // K for c in vit]
        beliefs, pred = project(joint, K), project(np.array(pred), K)
        cat_trans = [_marginal_transition(M, joint[k], K) for k, M in enumerate(trans)] if K > 1 else trans
        return CategoryForecast(station, as_of, times, project(f_now, K), beliefs, pred, trans,
                                taf_cats, vit, sources, durations=durations, n_dwell=K,
                                joint_beliefs=joint, cat_transitions=cat_trans, base_transition=hmm.T)

    def clearing_curve(self, cat: int, durations: str = "semi-markov", dwell_steps: int = 0,
                       horizon_steps: int = 16, target: int = 3) -> np.ndarray:
        """P(category <= target (e.g. LIFR = at or above minimums) at least once within k steps |
        in `cat` for `dwell_steps` already), k = 0..horizon, no TAF evidence.  This is the
        quantity behind wait-or-reroute: how likely is a window to open while holding."""
        hmm, K = self.chain(durations)
        start = np.zeros(N * K)
        start[cat * K + (min(dwell_steps, K - 1) if K > 1 else 0)] = 1.0
        ok = np.repeat(np.arange(N) <= target, K)
        b, out = start * ~ok, [float(start[ok].sum())]
        for _ in range(horizon_steps):
            b = b @ hmm.T
            out.append(out[-1] + float(b[ok].sum()))
            b = b * ~ok                                   # first-passage: absorb once it clears
        return np.array(out)

    # ---------------------------------------------------------------- persistence
    def save(self, path=None):
        path = path or C.MODEL_DIR / "weather_hmm.pkl"
        self._station_chains = {}                       # a cache, rebuilt on demand
        with open(path, "wb") as fh:
            pickle.dump(self, fh)

    @classmethod
    def load_or_fit(cls, store, rebuild: bool = False) -> "WeatherHMM":
        path = C.MODEL_DIR / "weather_hmm.pkl"
        if path.exists() and not rebuild:
            with open(path, "rb") as fh:
                model = pickle.load(fh)
            if hasattr(model, "semi"):
                return model
            # cached by an older version without the duration model: refit
        model = cls.fit(store)
        model.save(path)
        return model


def _now_smoothed(hmm: HMM, f_now: np.ndarray, fut_ev) -> np.ndarray:
    """P(X_now | past, future TAF evidence) = f_now * b_now."""
    b = hmm.backward(fut_ev)[0]
    s = f_now * b
    return s / s.sum()


def _marginal_transition(M: np.ndarray, joint: np.ndarray, K: int) -> np.ndarray:
    """5 x 5 category transition from an augmented-state matrix, averaging over the dwell
    posterior P(dwell | category) at that step (used where a category-level matrix is
    enough: the one-shot decision network and belief-set reasoning)."""
    out = np.zeros((N, N))
    for c in range(N):
        w = joint[c * K:(c + 1) * K]
        w = w / w.sum() if w.sum() > 1e-12 else np.full(K, 1 / K)
        out[c] = project(w @ M[c * K:(c + 1) * K], K)
    return out / out.sum(axis=1, keepdims=True)


def grid_categories(store, station: str, end: pd.Timestamp, freq: str = "15min") -> pd.Series:
    g = store._metar_by_station[station]
    g = g[g["time"] < end]
    idx = pd.date_range(g["time"].min().ceil(freq), g["time"].max().floor(freq), freq=freq)
    pos = np.searchsorted(g["time"].values, idx.values, side="right") - 1
    cats = g["category"].values[pos].astype(float)
    age = (idx.values - g["time"].values[pos]).astype("timedelta64[m]").astype(float)
    cats[(pos < 0) | (age > 75)] = np.nan
    return pd.Series(cats, index=idx)
