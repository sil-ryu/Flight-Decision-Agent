"""Week 11 - how long freezing precipitation lasts (a learned survival model).

Freezing rain, freezing drizzle and ice pellets ban the approach (rule book) and make it
fail (performance measure), whatever the visibility and ceiling.  The weather HMM only
tracks the flight category, so without this model the planner believes the ban is gone
after one 15-minute hold and keeps holding into a freezing-rain event that lasts hours.

Learned from the training months only:

    S[a, k] = P(freezing precipitation is still reported k x 15 min from now
                | it is reported now, and the spell is in age bucket a)

counted over every training METAR with freezing precipitation (the "latest report" k
steps later, at most 90 minutes old, as in the replay environment).  Age buckets are the
same as for the semi-Markov weather durations: spells that have already lasted long tend
to last longer.  Each age row is shrunk toward the all-ages estimate with a few
pseudo-observations, so a thinly observed bucket stays sensible.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

from .. import config as C
from .flight_hmm import DWELL_BUCKETS, dwell_bucket

FREEZING = 3                 # precip class: 0 none, 1 rain, 2 snow, 3 freezing
HORIZON = 32                 # steps of 15 min (8 h)
MAX_AGE_MIN = 90             # a report older than this is "no information" (as in the environment)


def _spell_age_min(times: np.ndarray, fz: np.ndarray) -> np.ndarray:
    """Minutes since the current run of freezing reports began (0 where not freezing)."""
    age = np.zeros(len(times))
    start = None
    for i in range(len(times)):
        if i and times[i] - times[i - 1] > np.timedelta64(90, "m"):
            start = None                           # data gap (outage, Apr-Oct): the spell's age is unknown
        if fz[i]:
            start = times[i] if start is None else start
            age[i] = (times[i] - start) / np.timedelta64(1, "m")
        else:
            start = None
    return age


class FreezingPersistence:
    def __init__(self, survival: np.ndarray, counts: np.ndarray, n_reports: int):
        self.survival = survival            # [age bucket, step] , step 0 = now = 1.0
        self.counts = counts                # observations behind each cell
        self.n_reports = n_reports

    # ------------------------------------------------------------------ learning
    @classmethod
    def fit(cls, store, train_end: str = C.TRAIN_END, prior_weight: float = 4.0) -> "FreezingPersistence":
        nb = len(DWELL_BUCKETS)
        still = np.zeros((nb, HORIZON + 1))
        seen = np.zeros((nb, HORIZON + 1))
        end = np.datetime64(pd.Timestamp(train_end))
        n = 0
        for st in C.STATIONS:
            g = store.metar[store.metar["station"] == st]
            t = g["time"].to_numpy()
            fz = (g["precip"].to_numpy() == FREEZING)
            age = _spell_age_min(t, fz)
            for i in np.flatnonzero(fz & (t < end)):
                n += 1
                b = dwell_bucket(int(age[i] // 15))
                targets = t[i] + np.arange(HORIZON + 1) * np.timedelta64(15, "m")
                ok = targets < end                       # never peek past the training months
                j = np.searchsorted(t, targets, side="right") - 1
                fresh = ok & (j >= 0) & ((targets - t[np.maximum(j, 0)]) <= np.timedelta64(MAX_AGE_MIN, "m"))
                still[b, fresh] += fz[j[fresh]]
                seen[b, fresh] += 1
        pooled = still.sum(0) / np.maximum(seen.sum(0), 1)
        surv = (still + prior_weight * pooled) / (seen + prior_weight)
        surv[:, 0] = 1.0
        surv = np.minimum.accumulate(surv, axis=1)       # a survival curve never increases
        return cls(surv, seen, n)

    # ------------------------------------------------------------------ use
    def still_freezing(self, age_min: float, steps: int) -> np.ndarray:
        """P(still freezing) at 0..steps-1 steps from now, for a spell that is age_min old."""
        row = self.survival[dwell_bucket(int(age_min // 15))]
        k = np.minimum(np.arange(steps), HORIZON)
        return row[k]

    def current_age_min(self, store, station: str, as_of) -> Optional[float]:
        """Age of the freezing spell in progress at as_of, or None if it is not freezing."""
        win = store.metar_window(station, pd.Timestamp(as_of) - pd.Timedelta(hours=24), as_of)
        if not len(win) or int(win["precip"].iloc[-1]) != FREEZING:
            return None
        if (pd.Timestamp(as_of) - win["time"].iloc[-1]).total_seconds() / 60 > MAX_AGE_MIN:
            return None
        fz = (win["precip"].to_numpy() == FREEZING)
        return float(_spell_age_min(win["time"].to_numpy(), fz)[-1])

    def to_dict(self) -> Dict:
        return {"survival": np.round(self.survival, 4).tolist(), "counts": self.counts.astype(int).tolist(),
                "n_reports": int(self.n_reports), "buckets": ["<1 h", "1-2 h", "2-4 h", ">=4 h"]}

    @classmethod
    def from_dict(cls, d: Dict) -> "FreezingPersistence":
        return cls(np.array(d["survival"]), np.array(d["counts"]), d["n_reports"])
