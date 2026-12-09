r"""Week 10 applied: Bayesian network for "will the approach be missed?".

            Category (C) ---------------------------.
           /     |      \                            |
   BelowMins(B) Precip(P) Crosswind(X)               |
                 /    \        \                     |
          Icing(I)  RunwayContam(R)  Windshear(W)    |
                 \      |      /      /              |
                  `-- Missed (M) --'  <-- B ---------'
                     noisy-OR(B, X, I, R, W)

* C's prior is replaced at query time by the HMM forecast (soft evidence).
* P(B|C), P(P|C), P(X|C), P(I|P), P(W|X) are learned from the training months
  (METAR joined with PIREPs within 50 nm / 2 h / below 12,000 ft), Laplace smoothed.
* P(R|P) and the noisy-OR inhibition probabilities are stated expert assumptions
  (canonical distribution: one number per cause instead of a 2^5-row table).
"""
from __future__ import annotations

import math
import pickle
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from .bayesnet import (BOOL, BayesNet, BayesNode, elimination_ask, learn_cpt,
                       noisy_or_node)

CATS = tuple(range(len(C.CATEGORIES)))
PRECIP = (0, 1, 2, 3)            # none, rain, snow, freezing
INHIBITION = {"BelowMins": 0.02, "Crosswind": 0.75, "Icing": 0.90,
              "RunwayContam": 0.85, "Windshear": 0.80}
LEAK = 0.01
RUNWAY_CONTAM = {0: 0.01, 1: 0.05, 2: 0.45, 3: 0.80}       # P(R=True | precip class)
CROSSWIND_LIMIT_KT = 25


def crosswind_kt(wind_dir: float, wind_kt: float, headings: List[float]) -> float:
    """Smallest crosswind over the airport's runways (pilots pick the best runway)."""
    if wind_kt is None or (isinstance(wind_kt, float) and math.isnan(wind_kt)):
        return 0.0
    if wind_dir is None or (isinstance(wind_dir, float) and math.isnan(wind_dir)) or not headings:
        return 0.5 * wind_kt                         # variable wind: half as a proxy
    return min(abs(wind_kt * math.sin(math.radians(wind_dir - h))) for h in headings)


def evidence_from_observation(metar_row, pireps: Optional[pd.DataFrame], headings,
                              taf_windshear: bool = False) -> Dict[str, object]:
    """Turn the latest METAR + nearby PIREPs into BN evidence (only what is observed)."""
    ev: Dict[str, object] = {}
    if metar_row is not None:
        ev["Precip"] = int(metar_row["precip"])
        xw = crosswind_kt(metar_row["drct"], metar_row["gust_kt"], headings)
        ev["Crosswind"] = bool(xw >= CROSSWIND_LIMIT_KT)
    if pireps is not None and len(pireps):
        ev["Icing"] = bool((pireps["icing"].fillna(0) >= 2).any())
        if pireps["llws"].any() or taf_windshear:
            ev["Windshear"] = True
    elif taf_windshear:
        ev["Windshear"] = True
    return ev


class ApproachBN:
    def __init__(self, bn: BayesNet, n_rows: int):
        self.bn = bn
        self.n_rows = n_rows

    @classmethod
    def fit(cls, store, train_end: str = C.TRAIN_END, alpha: float = 1.0, progress=None) -> "ApproachBN":
        from ..progress import emit
        emit(progress, "start", "bn", total=len(C.STATIONS) + 1)
        rows = cls.collect_rows(store, None, train_end, progress=progress, stage="bn", total=len(C.STATIONS) + 1)
        return cls.from_rows(rows, alpha, progress)

    @staticmethod
    def collect_rows(store, start=None, end=C.TRAIN_END, progress=None, stage: str = "bn",
                     total: Optional[int] = None) -> List[Dict]:
        """One observation row per routine hourly METAR in [start, end) (+ nearby PIREPs)."""
        from ..progress import emit
        end = pd.Timestamp(end)
        rows = []
        for i, st in enumerate(C.STATIONS):
            m = store._metar_by_station[st]
            m = m[m["time"] < end]
            if start is not None:
                m = m[m["time"] >= pd.Timestamp(start)]
            m = m[m["time"].dt.minute >= 45]            # one routine report per hour
            headings = store.airports.loc[st, "rwy_headings"]
            for r in m.itertuples(index=False):
                pr = store.pireps_near(st, r.time, 50, 2, 12_000)
                ice = bool(len(pr) and (pr["icing"].fillna(0) >= 2).any())
                ws = bool(len(pr) and pr["llws"].any())
                xw = crosswind_kt(r.drct, r.gust_kt, headings)
                rows.append({"Category": int(r.category), "BelowMins": bool(r.below_mins),
                             "Precip": int(r.precip), "Crosswind": bool(xw >= CROSSWIND_LIMIT_KT),
                             "Icing": ice, "Windshear": ws})
            emit(progress, "step", stage, done=i + 1, total=total or len(C.STATIONS), item=st, rows=len(rows))
        return rows

    @classmethod
    def from_rows(cls, rows: List[Dict], alpha: float = 1.0, progress=None) -> "ApproachBN":
        from ..progress import emit
        dom = {"Category": CATS, "BelowMins": BOOL, "Precip": PRECIP, "Crosswind": BOOL,
               "Icing": BOOL, "Windshear": BOOL}
        bn = BayesNet()
        bn.add(BayesNode("Category", (), CATS, learn_cpt(rows, "Category", [], dom, alpha)))
        bn.add(BayesNode("BelowMins", ("Category",), BOOL, learn_cpt(rows, "BelowMins", ["Category"], dom, alpha)))
        bn.add(BayesNode("Precip", ("Category",), PRECIP, learn_cpt(rows, "Precip", ["Category"], dom, alpha)))
        bn.add(BayesNode("Crosswind", ("Category",), BOOL, learn_cpt(rows, "Crosswind", ["Category"], dom, alpha)))
        bn.add(BayesNode("Icing", ("Precip",), BOOL, learn_cpt(rows, "Icing", ["Precip"], dom, alpha)))
        bn.add(BayesNode("RunwayContam", ("Precip",), BOOL,
                         {(p,): {True: q, False: 1 - q} for p, q in RUNWAY_CONTAM.items()}))
        bn.add(BayesNode("Windshear", ("Crosswind",), BOOL, learn_cpt(rows, "Windshear", ["Crosswind"], dom, alpha)))
        bn.add(noisy_or_node("Missed", ["BelowMins", "Crosswind", "Icing", "RunwayContam", "Windshear"],
                             INHIBITION, LEAK))
        model = cls(bn, len(rows))
        if progress is not None:
            emit(progress, "step", "bn", done=len(C.STATIONS) + 1, total=len(C.STATIONS) + 1, item="CPTs")
            emit(progress, "metric", "bn", name="bn_summary", rows=len(rows), parameters=bn.n_parameters(),
                 p_missed_by_category=model.p_missed_by_category({}), categories=C.CATEGORIES)
            emit(progress, "end", "bn")
        return model

    @classmethod
    def load_or_fit(cls, store, rebuild: bool = False) -> "ApproachBN":
        path = C.MODEL_DIR / "approach_bn.pkl"
        if path.exists() and not rebuild:
            with open(path, "rb") as fh:
                return pickle.load(fh)
        model = cls.fit(store)
        C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            pickle.dump(model, fh)
        return model

    # ---------------------------------------------------------------- queries
    def p_missed_by_category(self, evidence: Optional[Dict] = None) -> np.ndarray:
        """P(Missed | Category = c, evidence) for each c (variable elimination)."""
        evidence = evidence or {}
        return np.array([elimination_ask("Missed", {**evidence, "Category": c}, self.bn)[True]
                         for c in CATS])

    def p_missed(self, category_belief: np.ndarray, evidence: Optional[Dict] = None) -> float:
        bn = self.bn.replace_prior("Category", {c: float(p) for c, p in zip(CATS, category_belief)})
        return elimination_ask("Missed", evidence or {}, bn)[True]

    def explain(self, category_belief: np.ndarray, evidence: Optional[Dict] = None) -> Dict[str, float]:
        """Posterior of each failure cause given the evidence (for the briefing)."""
        bn = self.bn.replace_prior("Category", {c: float(p) for c, p in zip(CATS, category_belief)})
        out = {}
        for var in ("BelowMins", "Crosswind", "Icing", "RunwayContam", "Windshear"):
            if evidence and var in evidence:
                out[var] = float(bool(evidence[var]))
            else:
                out[var] = elimination_ask(var, evidence or {}, bn)[True]
        return out
