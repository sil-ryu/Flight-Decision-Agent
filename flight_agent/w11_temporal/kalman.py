"""Week 11 - Kalman filtering (linear-Gaussian state estimation) with a sensor-fault check.

Model: local linear trend on log(visibility) and on ceiling height.
    x_t = [level, slope],  x_{t+1} = F x_t + w,  w ~ N(0, Q)
    z_t = H x_t + v,        v ~ N(0, R)
Predict:  x- = F x,  P- = F P F^T + Q
Update:   K = P- H^T (H P- H^T + R)^-1,  x = x- + K (z - H x-),  P = (I - K H) P-

"Give the fault a state of its own": a reading whose innovation is improbable under the
Gaussian model (|z - Hx-| > gate * sigma) is flagged as a possible transient sensor
failure and *not* used to update the estimate (the dataset log already documents one
such suspicious MHT sequence on 2026-02-18).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import numpy as np


@dataclass
class KalmanResult:
    times: list
    level: np.ndarray
    slope: np.ndarray
    std: np.ndarray
    faults: List[int] = field(default_factory=list)

    def forecast(self, steps: int):
        """Mean and std of the level `steps` epochs ahead (trend extrapolation)."""
        return self.level[-1] + steps * self.slope[-1], self.std[-1] * np.sqrt(1 + 0.25 * steps)


def kalman_trend(z: Sequence[float], dt: Sequence[float], q_level: float = 0.02,
                 q_slope: float = 0.005, r: float = 0.05, gate: float = 4.0,
                 times: Optional[list] = None) -> KalmanResult:
    """z: observations (e.g. log visibility); dt: hours since previous observation."""
    x = np.array([z[0], 0.0])
    P = np.diag([r, 0.1])
    H = np.array([[1.0, 0.0]])
    levels, slopes, stds, faults = [], [], [], []
    for i, (zi, d) in enumerate(zip(z, dt)):
        d = max(float(d), 1e-3)
        F = np.array([[1.0, d], [0.0, 1.0]])
        Q = np.diag([q_level * d, q_slope * d])
        x = F @ x
        P = F @ P @ F.T + Q
        S = float((H @ P @ H.T)[0, 0] + r)
        innov = zi - float((H @ x)[0])
        if i > 2 and abs(innov) > gate * np.sqrt(S):
            faults.append(i)                       # treat as sensor fault: skip update
        else:
            K = (P @ H.T) / S
            x = x + (K * innov).ravel()
            P = (np.eye(2) - K @ H) @ P
        levels.append(x[0])
        slopes.append(x[1])
        stds.append(np.sqrt(P[0, 0]))
    return KalmanResult(times or list(range(len(z))), np.array(levels), np.array(slopes),
                        np.array(stds), faults)


def visibility_trend(metar_window, **params) -> Optional[KalmanResult]:
    """Kalman trend of log(visibility+0.1) over a METAR DataFrame window."""
    if metar_window is None or len(metar_window) < 3:
        return None
    t = metar_window["time"].values
    z = np.log(metar_window["vis"].values.astype(float) + 0.1)
    dt = np.r_[1.0, np.diff(t).astype("timedelta64[m]").astype(float) / 60.0]
    return kalman_trend(z, dt, times=list(metar_window["time"]), **params)


def one_step_errors(z: Sequence[float], dt: Sequence[float], **params) -> np.ndarray:
    """One-step-ahead prediction errors z_i - (level_{i-1} + slope_{i-1} * dt_i), i >= 3.
    Used to learn the noise parameters (q_level, r) from data."""
    k = kalman_trend(z, dt, **params)
    i = np.arange(3, len(z))
    if len(i) == 0:
        return np.array([])
    pred = k.level[i - 1] + k.slope[i - 1] * np.asarray(dt, dtype=float)[i]
    return np.asarray(z, dtype=float)[i] - pred


def ceiling_trend(metar_window) -> Optional[KalmanResult]:
    if metar_window is None or len(metar_window) < 3:
        return None
    t = metar_window["time"].values
    c = np.minimum(metar_window["ceiling"].values.astype(float), 12_000)
    z = np.log(c + 100)
    dt = np.r_[1.0, np.diff(t).astype("timedelta64[m]").astype(float) / 60.0]
    return kalman_trend(z, dt, times=list(metar_window["time"]))
