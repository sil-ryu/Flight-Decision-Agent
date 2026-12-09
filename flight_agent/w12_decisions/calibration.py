"""Week 12 (with W10/W11) - recalibrating the agent's key probability.

The literature review (reports/Pattern learning for flight diversion decisions.md) traced
the "holding optimism" to one overconfident number: P(land at the destination | hold now),
the probability the planner's own model assigns to the hold paying off.  On hard training
decisions its log-loss was worse than a constant base-rate guess.

The fix is a low-parameter calibration map, fitted on training-month replays only:

    none   p' = p
    platt  logit p' = a * logit p + b                      (2 parameters; Platt 1999)
    beta   logit p' = a * ln p - b * ln(1 - p) + c         (3 parameters; Kull et al. 2017)

Each is an L2-shrunk logistic regression (shrinkage toward the identity map, so with
little data it stays close to the agent's own probability).  The map is chosen by
cross-validated log-loss with folds grouped by storm day (decisions on the same day are
correlated), and adopted only if it beats the uncalibrated probability by a clear margin
(ADOPT_MARGIN), the same adoption rule the pipeline uses for the Kalman filter and the
learned evaluation function.

The decision uses the calibrated probability by re-weighting the planner's outcome
distribution for HOLD: landed outcomes are scaled by p'/p, the others by (1-p')/(1-p),
and the expected utility of HOLD is recomputed.  Nothing else in the planner changes.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np

EPS = 1e-4
METHODS = ("none", "platt", "beta")
ADOPT_MARGIN = 0.98          # calibrated CV log-loss must be <= 98% of the uncalibrated one


def _features(p, method: str) -> np.ndarray:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    if method == "platt":
        return np.log(p / (1 - p))[:, None]
    if method == "beta":
        return np.column_stack([np.log(p), -np.log(1 - p)])
    raise ValueError(method)


def _identity(method: str) -> np.ndarray:
    """Coefficients (intercept first) that reproduce p' = p."""
    return np.array([0.0, 1.0]) if method == "platt" else np.array([0.0, 1.0, 1.0])


def fit(p, y, method: str, l2: float = 1.0, iters: int = 100) -> np.ndarray:
    """Damped Newton's method for logistic regression, L2 penalty toward the identity map.
    Step halving guarantees the penalised loss decreases (plain Newton overshoots when the
    input probabilities are extreme, i.e. exactly when the forecaster is overconfident)."""
    if method == "none":
        return np.array([])
    X = np.column_stack([np.ones(len(p)), _features(p, method)])
    y = np.asarray(y, float)
    w0 = _identity(method)
    R = np.eye(X.shape[1]) * l2

    def objective(w):
        z = np.clip(X @ w, -30, 30)
        return float(np.sum(np.logaddexp(0, z) - y * z) + 0.5 * (w - w0) @ R @ (w - w0))

    w = w0.copy()
    f = objective(w)
    for _ in range(iters):
        q = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        g = X.T @ (q - y) + R @ (w - w0)
        H = X.T @ (X * (q * (1 - q))[:, None]) + R + 1e-9 * np.eye(len(w))
        step = np.linalg.solve(H, g)
        t = 1.0
        while t > 1e-6:
            w_new = w - t * step
            f_new = objective(w_new)
            if f_new <= f:
                break
            t /= 2
        else:
            break
        converged = abs(f - f_new) < 1e-10 * max(1.0, abs(f))
        w, f = w_new, f_new
        if converged:
            break
    return w


def apply(p, method: str, w: Sequence[float]) -> np.ndarray:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    if method == "none" or not len(w):
        return p
    z = np.column_stack([np.ones(len(p)), _features(p, method)]) @ np.asarray(w, float)
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def log_loss(p, y) -> float:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(p, y) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def grouped_folds(groups: Sequence, k: int = 5, seed: int = 0) -> List[np.ndarray]:
    """k folds with whole groups (storm days) kept together."""
    uniq = np.array(sorted(set(groups)))
    rng = np.random.default_rng(seed)
    rng.shuffle(uniq)
    fold_of = {g: i % k for i, g in enumerate(uniq)}
    f = np.array([fold_of[g] for g in groups])
    return [np.flatnonzero(f == i) for i in range(k)]


def cross_validate(p, y, groups, method: str, l2: float = 1.0, k: int = 5, seed: int = 0) -> np.ndarray:
    """Out-of-fold calibrated probabilities."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = np.empty(len(p))
    for test in grouped_folds(groups, k, seed):
        train = np.setdiff1d(np.arange(len(p)), test)
        out[test] = apply(p[test], method, fit(p[train], y[train], method, l2))
    return out


def reliability(p, y, bins: int = 5) -> List[Dict]:
    """Equal-count bins: mean predicted vs observed frequency."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    order = np.argsort(p)
    rows = []
    for idx in np.array_split(order, bins):
        if len(idx):
            rows.append({"n": int(len(idx)), "predicted": round(float(p[idx].mean()), 3),
                         "observed": round(float(y[idx].mean()), 3)})
    return rows


def select(p, y, groups, l2_grid=(0.3, 1.0, 3.0, 10.0), k: int = 5) -> Dict:
    """Choose method and shrinkage by grouped CV log-loss; fit the winner on all data."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    base = float(y.mean())
    table = [{"method": "constant base rate", "l2": None,
              "cv_log_loss": round(log_loss(np.full(len(y), base), y), 4),
              "cv_brier": round(brier(np.full(len(y), base), y), 4)},
             {"method": "none", "l2": None, "cv_log_loss": round(log_loss(p, y), 4),
              "cv_brier": round(brier(p, y), 4)}]
    best = {"method": "none", "l2": None, "cv_log_loss": log_loss(p, y)}
    for method in ("platt", "beta"):
        for l2 in l2_grid:
            oof = cross_validate(p, y, groups, method, l2, k)
            ll = log_loss(oof, y)
            table.append({"method": method, "l2": l2, "cv_log_loss": round(ll, 4), "cv_brier": round(brier(oof, y), 4)})
            if ll < best["cv_log_loss"]:
                best = {"method": method, "l2": l2, "cv_log_loss": ll}
    uncal = log_loss(p, y)
    adopted = best["method"] != "none" and best["cv_log_loss"] <= ADOPT_MARGIN * uncal
    w = fit(p, y, best["method"], best["l2"]) if best["method"] != "none" else np.array([])
    oof = (cross_validate(p, y, groups, best["method"], best["l2"], k) if best["method"] != "none" else p)
    return {"method": best["method"] if adopted else "none", "candidate": best["method"], "l2": best["l2"],
            "coef": [round(float(x), 6) for x in w] if adopted else [],
            "candidate_coef": [round(float(x), 6) for x in w],
            "adopted": bool(adopted), "n": int(len(y)), "base_rate": round(base, 4),
            "uncalibrated_log_loss": round(uncal, 4), "cv_log_loss": round(best["cv_log_loss"], 4),
            "table": table,
            "reliability_before": reliability(p, y), "reliability_after_cv": reliability(oof, y)}


# --------------------------------------------------------------------------- use in the decision
SCOPE = "approach_banned"      # fitted on, and applied to, decisions where the approach is banned


class HoldCalibration:
    """Calibration map for P(land at destination | hold now), from course_artifacts.json.
    It is context-specific: fitted only on hard decisions (approach banned now, so the choice
    is wait vs reroute) and applied only there - easy decisions are already right."""

    def __init__(self, method: str = "none", coef: Optional[Sequence[float]] = None, scope: str = SCOPE):
        self.method, self.coef, self.scope = method, list(coef or []), scope

    @classmethod
    def from_artifact(cls, d: Optional[Dict]) -> "HoldCalibration":
        if not d or not d.get("adopted"):
            return cls()
        return cls(d["method"], d["coef"], d.get("scope", SCOPE))

    def applies(self, approach_permitted: bool) -> bool:
        return self.active and not (self.scope == SCOPE and approach_permitted)

    @property
    def active(self) -> bool:
        return self.method != "none" and bool(self.coef)

    def __call__(self, p: float) -> float:
        return float(apply([p], self.method, self.coef)[0]) if self.active else float(p)


def recalibrated_value(dist, utility, landed: str, p_new: float) -> float:
    """Expected utility of an action after setting P(landed) to p_new (outcome mix rescaled)."""
    p_old = sum(p for p, s in dist if s.terminal == landed)
    if p_old <= 0 or p_old >= 1:
        return sum(p * utility(s) for p, s in dist)
    up, down = p_new / p_old, (1 - p_new) / (1 - p_old)
    return sum(p * (up if s.terminal == landed else down) * utility(s) for p, s in dist)
