"""Week 12 - Venn-Abers intervals: how sure is the agent about its own probability?

A calibrated probability is still a point estimate.  Inductive Venn-Abers prediction (Vovk & Petej)
turns a score s into an interval [p0, p1] with a finite-sample validity guarantee: fit isotonic
regression on the calibration pairs plus (s, 0), read p0 at s; refit with (s, 1), read p1.  Where
the calibration data are dense and agree, p0 and p1 almost coincide; where they are thin or mixed,
the interval widens.  The single probability that minimises log-loss is p1 / (1 - p0 + p1).

Used here on the below-minimums hazard model's held-out "landable within k x 15 min" predictions
(hazard.py).  The agent reports the interval for "landable before the holding fuel runs out" and a
low-confidence flag when it straddles the break-even probability of holding (the probability at
which holding and diverting cost the same).  The flag is advice only: the decision is unchanged.

Calibration pairs are stored compactly as (score rounded to 0.001, count, positives); isotonic
regression is the weighted pool-adjacent-violators algorithm.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np


def pava(y: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Weighted isotonic (non-decreasing) regression of y in the given order."""
    vals, wts, sizes = [], [], []
    for yi, wi in zip(y, w):
        vals.append(float(yi)); wts.append(float(wi)); sizes.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            wsum = wts[-2] + wts[-1]
            v = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / wsum
            n = sizes[-2] + sizes[-1]
            vals[-2:], wts[-2:], sizes[-2:] = [v], [wsum], [n]
    return np.repeat(vals, sizes)


class VennAbers:
    def __init__(self, scores: np.ndarray, counts: np.ndarray, positives: np.ndarray):
        order = np.argsort(scores)
        self.s, self.n, self.k = (np.asarray(a, float)[order] for a in (scores, counts, positives))

    @classmethod
    def from_pairs(cls, p: np.ndarray, y: np.ndarray, decimals: int = 3) -> "VennAbers":
        r = np.round(np.asarray(p, float), decimals)
        s, inv = np.unique(r, return_inverse=True)
        n = np.bincount(inv).astype(float)
        k = np.bincount(inv, weights=np.asarray(y, float))
        return cls(s, n, k)

    def interval(self, score: float) -> Tuple[float, float]:
        """(p0, p1): isotonic fit at `score` with the test point labelled 0, then 1."""
        s = round(float(score), 3)
        i = int(np.searchsorted(self.s, s))
        exists = i < len(self.s) and self.s[i] == s
        out = []
        for label in (0.0, 1.0):
            if exists:
                n, k = self.n.copy(), self.k.copy()
                n[i] += 1; k[i] += label
                fit = pava(k / n, n)
                out.append(float(fit[i]))
            else:
                n = np.insert(self.n, i, 1.0)
                k = np.insert(self.k, i, label)
                fit = pava(k / n, n)
                out.append(float(fit[i]))
        return out[0], out[1]

    @staticmethod
    def merge(p0: float, p1: float) -> float:
        return p1 / (1 - p0 + p1) if (1 - p0 + p1) > 0 else 0.5

    def to_dict(self) -> Dict:
        return {"s": self.s.round(3).tolist(), "n": self.n.astype(int).tolist(), "k": self.k.astype(int).tolist()}

    @classmethod
    def from_dict(cls, d: Dict) -> "VennAbers":
        return cls(np.array(d["s"]), np.array(d["n"]), np.array(d["k"]))


def evaluate_held_out(p: np.ndarray, y: np.ndarray, groups: np.ndarray) -> Dict:
    """Leave-one-group-out check: calibrate on the other groups' held-out predictions, score this group's.
    Returns Brier and log-loss of the raw score and of the merged Venn-Abers probability, mean interval
    width, and how often the observed rate of a quintile falls inside its mean interval."""
    raw_b, va_b, raw_l, va_l, widths = [], [], [], [], []
    rows = []
    for g in np.unique(groups):
        cal, te = groups != g, groups == g
        va = VennAbers.from_pairs(p[cal], y[cal])
        cache = {}
        merged, w0, w1 = [], [], []
        for s in np.round(p[te], 3):
            if s not in cache:
                cache[s] = va.interval(s)
            a, b = cache[s]
            w0.append(a); w1.append(b); merged.append(VennAbers.merge(a, b))
        merged, w0, w1, yt, pt = map(np.asarray, (merged, w0, w1, y[te], p[te]))
        raw_b.append(np.sum((pt - yt) ** 2)); va_b.append(np.sum((merged - yt) ** 2))
        eps = 1e-6
        raw_l.append(-np.sum(yt * np.log(np.clip(pt, eps, 1)) + (1 - yt) * np.log(np.clip(1 - pt, eps, 1))))
        va_l.append(-np.sum(yt * np.log(np.clip(merged, eps, 1)) + (1 - yt) * np.log(np.clip(1 - merged, eps, 1))))
        widths.append(w1 - w0)
        rows.append((pt, yt, w0, w1))
    n = len(p)
    pt = np.concatenate([r[0] for r in rows]); yt = np.concatenate([r[1] for r in rows])
    lo = np.concatenate([r[2] for r in rows]); hi = np.concatenate([r[3] for r in rows])
    edges = np.quantile(pt, np.linspace(0, 1, 6))
    q = np.clip(np.searchsorted(edges, pt, side="right") - 1, 0, 4)
    inside = [bool(lo[q == i].mean() - 0.02 <= yt[q == i].mean() <= hi[q == i].mean() + 0.02) for i in range(5) if (q == i).any()]
    return {"n": int(n), "brier_raw": round(float(np.sum(raw_b) / n), 4), "brier_venn_abers": round(float(np.sum(va_b) / n), 4),
            "log_loss_raw": round(float(np.sum(raw_l) / n), 4), "log_loss_venn_abers": round(float(np.sum(va_l) / n), 4),
            "mean_width": round(float(np.concatenate(widths).mean()), 4),
            "max_width": round(float(np.concatenate(widths).max()), 4),
            "quintiles_inside_interval": f"{sum(inside)} of {len(inside)}"}


def break_even_hold_probability(hold_min: float, costs, divert_minutes: float) -> float:
    """P(landable within the hold) at which holding hold_min minutes, then diverting if it did not work,
    costs the same in expectation as diverting now (risk-neutral, one window, no missed approach)."""
    hold_cost = (costs.airborne_per_min + costs.delay_per_min) * hold_min
    saved = costs.diversion_fixed + costs.airborne_per_min * divert_minutes
    return float(min(1.0, hold_cost / saved)) if saved > 0 else 1.0


def flag(interval: Tuple[float, float], p_star: float) -> bool:
    return interval[0] < p_star < interval[1]


__all__: List[str] = ["pava", "VennAbers", "evaluate_held_out", "break_even_hold_probability", "flag"]
