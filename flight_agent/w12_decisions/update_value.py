"""Week 12 - an information-gathering action: wait for the next weather update, and its value.

At the approach fix the agent can act now, or first gather information: the destination's next weather report.
The routine report comes every hour at a fixed minute (KBOS at :54, KJFK at :51, ...); in bad weather special
reports come in between (median gap about 23 minutes in LIFR or below minimums).  So the wait for the update is
a chance variable, learned from the training winters, and its content is forecast by the weather model.

Decision network (AIMA ch. 16):

    WaitSteps ----------+                (epochs until the next report: special or routine)
                        v
    CatNow --------> CatUpdate           (weather model: category now, and in the next report)
      |                  |
    LandNow          LandUpdate    AltOK (Bayesian network: approach success; alternate usable)
         \\              |          /
          [ D: PROCEED | REROUTE | WAIT ] --> < Utility = U(-cost) >

  PROCEED  fly the approach now (only if the rule book allows it); a miss costs 15 min + a diversion.
  REROUTE  divert to the alternate now.
  WAIT     hold until the update, then fly the approach; if the update is below minimums the approach
           is banned and the aircraft diverts after the wait.

The value of perfect information about the update (what it would be worth to know it NOW) is
    VPI(CatUpdate) = sum_c P(c) max_D EU(D | c) - max_D EU(D)
and the information-gathering action is
  WAIT_FOR_UPDATE  hold until the update, read it, then fly the approach or divert, whichever is better.
Its cost is the holding time (and a later diversion).  Myopic rule of the course: gather the information
if VPI > cost.  We also compute the exact two-stage value EU(WAIT_FOR_UPDATE) and use it to choose.
"""
from __future__ import annotations

from typing import Dict, Optional, Sequence

import numpy as np
import pandas as pd

from ..config import CATEGORIES, CostModel
from ..w10_bayes.bayesnet import BOOL, BayesNet, BayesNode
from .decision_network import DecisionNetwork, decision_root
from .utility import UtilityFunction

CATS = tuple(range(len(CATEGORIES)))
BLM = CATEGORIES.index("BLM")
ACTIONS = ("PROCEED", "REROUTE", "WAIT")
INFO_ACTION = "WAIT_FOR_UPDATE"


# ------------------------------------------------------------------ when is the next update?
def routine_minutes(metar: pd.DataFrame, before) -> Dict[str, int]:
    """Minute of the hour at which each station issues its routine report (mode over reports before `before`)."""
    m = metar[metar["time"] < pd.Timestamp(before)]
    return {s: int(g["time"].dt.minute.mode().iloc[0]) for s, g in m.groupby("station")}


def report_gaps(metar: pd.DataFrame, before, cap_min: float = 120.0) -> Dict[int, np.ndarray]:
    """Minutes between consecutive reports of a station, by the category of the earlier report (training data).
    In bad weather special reports come between the routine ones, so the next update often comes early."""
    m = metar[metar["time"] < pd.Timestamp(before)].sort_values(["station", "time"])
    gap = m.groupby("station")["time"].diff(-1).dt.total_seconds().abs() / 60
    ok = gap.notna() & (gap > 0) & (gap <= cap_min)
    return {int(c): np.sort(gap[ok & (m["category"] == c)].to_numpy(float)) for c in CATS}


def minutes_to_routine(now, routine_minute: int) -> float:
    now = pd.Timestamp(now)
    nxt = now.floor("h") + pd.Timedelta(minutes=routine_minute)
    if nxt <= now:
        nxt += pd.Timedelta(hours=1)
    return (nxt - now).total_seconds() / 60


def wait_distribution(gaps: np.ndarray, elapsed_min: float, routine_wait_min: float, step_min: int = 15) -> np.ndarray:
    """q[k-1] = P(the next report becomes visible at hold epoch k), k = 1..K.

    A special report arrives after the residual gap G - elapsed (G > elapsed), drawn from the training gaps;
    the routine report arrives at `routine_wait_min` at the latest.  A report issued in ((k-1)*step, k*step]
    is visible at epoch k."""
    K = max(1, int(np.ceil(routine_wait_min / step_min)))
    q = np.zeros(K)
    later = gaps[gaps > elapsed_min] - elapsed_min if len(gaps) else np.array([])
    if len(later) < 20:                                   # too little data: routine report only
        q[-1] = 1.0
        return q
    for k in range(1, K):
        q[k - 1] = np.mean((later > (k - 1) * step_min) & (later <= k * step_min))
    q[-1] = 1.0 - q[:-1].sum()
    return q


# ------------------------------------------------------------------ the decision network
def build_update_dn(belief_now: np.ndarray, q_wait: np.ndarray, trans_k: Sequence[np.ndarray],
                    p_land_now: np.ndarray, p_land_k: Sequence[np.ndarray], p_alt: float, divert_minutes: float,
                    costs: CostModel, U: UtilityFunction, actions: Sequence[str] = ACTIONS,
                    step_min: int = 15) -> DecisionNetwork:
    """trans_k[k-1]: category transition over k epochs; p_land_k[k-1]: approach success per category at epoch k."""
    b = np.asarray(belief_now, float) / np.sum(belief_now)
    K = len(q_wait)
    STEPS = tuple(range(1, K + 1))
    bn = BayesNet()
    bn.add(decision_root("D", tuple(actions)))
    bn.add(BayesNode("CatNow", (), CATS, {(): {c: float(b[c]) for c in CATS}}))
    bn.add(BayesNode("WaitSteps", (), STEPS, {(): {k: float(q_wait[k - 1]) for k in STEPS}}))
    bn.add(BayesNode("CatUpdate", ("CatNow", "WaitSteps"), CATS,
                     {(c, k): {c2: float(trans_k[k - 1][c, c2] / trans_k[k - 1][c].sum()) for c2 in CATS}
                      for c in CATS for k in STEPS}))
    bn.add(BayesNode("LandNow", ("CatNow",), BOOL,
                     {(c,): {True: float(p_land_now[c]), False: 1 - float(p_land_now[c])} for c in CATS}))
    bn.add(BayesNode("LandUpdate", ("CatUpdate", "WaitSteps"), BOOL,
                     {(c, k): {True: float(p_land_k[k - 1][c]), False: 1 - float(p_land_k[k - 1][c])}
                      for c in CATS for k in STEPS}))
    bn.add(BayesNode("AltOK", (), BOOL, {(): {True: p_alt, False: 1 - p_alt}}))
    cost = cost_function(divert_minutes, costs, step_min)

    def utility(D, WaitSteps, CatUpdate, LandNow, LandUpdate, AltOK):
        return U(-cost(D, WaitSteps, CatUpdate, LandNow, LandUpdate, AltOK))

    return DecisionNetwork(bn, "D", tuple(actions),
                           ("D", "WaitSteps", "CatUpdate", "LandNow", "LandUpdate", "AltOK"), utility)


def cost_function(divert_minutes: float, costs: CostModel, step_min: int = 15):
    per_min = costs.airborne_per_min + costs.delay_per_min
    divert = costs.airborne_per_min * divert_minutes + costs.diversion_fixed

    def cost(D, WaitSteps, CatUpdate, LandNow, LandUpdate, AltOK):
        div = divert + (0 if AltOK else costs.second_diversion)
        wait = WaitSteps * step_min * per_min
        if D == "PROCEED":
            return 0.0 if LandNow else costs.missed_approach + 15 * per_min + div
        if D == "REROUTE":
            return div
        if D == "WAIT":                      # approach after the update; banned below minimums -> divert
            if CatUpdate == BLM:
                return wait + div
            return wait + (0.0 if LandUpdate else costs.missed_approach + 15 * per_min + div)
        if D == "DIVERT_AFTER_WAIT":
            return wait + div
        raise ValueError(D)
    return cost


# ------------------------------------------------------------------ analysis
def analyse_update(belief_now: np.ndarray, q_wait: np.ndarray, trans_k: Sequence[np.ndarray],
                   p_land_now: np.ndarray, p_land_k: Sequence[np.ndarray], p_alt: float, divert_minutes: float,
                   costs: CostModel, U: UtilityFunction, approach_allowed: bool, fuel_min: float,
                   step_min: int = 15) -> Dict:
    K = len(q_wait)
    # the hold can only last as long as the fuel: an update that would come later is never seen
    fuel_steps = int(fuel_min // step_min)
    can_wait = fuel_steps >= 1
    if can_wait and fuel_steps < K:
        q = np.asarray(q_wait, float).copy()
        q = q[:fuel_steps] / q[:fuel_steps].sum() if q[:fuel_steps].sum() > 0 else np.eye(fuel_steps)[-1]
        q_wait, trans_k, p_land_k, K = q, trans_k[:fuel_steps], p_land_k[:fuel_steps], fuel_steps
    actions = tuple(a for a in ACTIONS if (a != "PROCEED" or approach_allowed) and (a != "WAIT" or can_wait))
    dn = build_update_dn(belief_now, q_wait, trans_k, p_land_now, p_land_k, p_alt, divert_minutes,
                         costs, U, actions, step_min)
    best, eus = dn.best_action()
    base, with_info = dn.eu_with_and_without("CatUpdate")

    # exact two-stage value of WAIT_FOR_UPDATE: hold until the update, read it, then approach or divert
    cost = cost_function(divert_minutes, costs, step_min)
    b = np.asarray(belief_now, float) / np.sum(belief_now)
    eu_wfu, p_update = (0.0 if can_wait else None), np.zeros(len(CATS))
    for k in range(1, K + 1):
        pc_k = b @ (np.asarray(trans_k[k - 1]) / np.asarray(trans_k[k - 1]).sum(1, keepdims=True))
        p_update += q_wait[k - 1] * pc_k
        if not can_wait:
            continue
        for c in CATS:
            pc = q_wait[k - 1] * pc_k[c]
            if pc <= 0:
                continue
            eu_div = sum(pa * U(-cost("DIVERT_AFTER_WAIT", k, c, True, True, ok)) for ok, pa in ((True, p_alt), (False, 1 - p_alt)))
            pl = float(p_land_k[k - 1][c])
            eu_appr = (-np.inf if c == BLM else
                       sum(pland * pa * U(-cost("WAIT", k, c, True, land, ok))
                           for land, pland in ((True, pl), (False, 1 - pl)) for ok, pa in ((True, p_alt), (False, 1 - p_alt))))
            eu_wfu += pc * max(eu_appr, eu_div)
    per_min = costs.airborne_per_min + costs.delay_per_min
    exp_wait = float(np.dot(np.arange(1, K + 1) * step_min, q_wait))
    vpi_usd = U.inverse(with_info) - U.inverse(base)
    info_cost_usd = exp_wait * per_min
    myopic = INFO_ACTION if (can_wait and vpi_usd > info_cost_usd) else best
    exact = INFO_ACTION if (eu_wfu is not None and eu_wfu > max(eus.values())) else best
    return {
        "expected_wait_min": exp_wait, "p_wait_steps": [round(float(x), 4) for x in q_wait],
        "actions_without_information": list(actions), "best_without_information": best,
        "certainty_equivalent_cost": {a: -U.inverse(v) for a, v in eus.items()},
        "p_update": {CATEGORIES[c]: round(float(p_update[c]), 4) for c in CATS},
        "p_update_at_or_above_minimums": round(float(1 - p_update[BLM]), 4),
        "vpi_usd": float(vpi_usd), "information_cost_usd": float(info_cost_usd),
        "myopic_choice": myopic,
        "wait_for_update_ce_cost": None if eu_wfu is None else float(-U.inverse(eu_wfu)),
        "net_value_of_waiting_usd": None if eu_wfu is None else float(U.inverse(eu_wfu) - U.inverse(max(eus.values()))),
        "choice": exact,
        "decision_given_update_now": {CATEGORIES[c]: dn.best_action({"CatUpdate": c})[0]
                                      for c in CATS if p_update[c] > 1e-12},
    }


