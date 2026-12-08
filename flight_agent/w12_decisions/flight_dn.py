"""Week 12 applied: a one-shot decision network for PROCEED / WAIT30 / DIVERT.

  CatNow ----> CatLater          (HMM: category at ETA and 30 min later)
    |             |
  LandNow      LandLater         (Bayesian network: approach success per category)
     \\           |      AltOK    (alternate usable on arrival)
      \\          |     /
       [Decision D] --> <Utility>

This is the myopic (single decision) view taught in Week 12; the planner solves the full
sequential problem.  The network is used for:
  * EU of each action and the MEU choice,
  * VPI(CatLater): what would it be worth to *know now* whether it clears in 30 min?
    Holding is, in effect, paying to obtain that information,
  * VPI(LandNow): value of a perfect "will the approach work" oracle,
  * the conditional plan: best action for each possible later category.
"""
from __future__ import annotations

from typing import Dict

import numpy as np

from ..config import CATEGORIES, CostModel
from ..w10_bayes.bayesnet import BOOL, BayesNet, BayesNode
from .decision_network import DecisionNetwork, decision_root
from .utility import UtilityFunction

CATS = tuple(range(len(CATEGORIES)))
ACTIONS = ("PROCEED", "WAIT30", "DIVERT")


def build_flight_dn(belief_now: np.ndarray, trans_30: np.ndarray, p_land_now: np.ndarray,
                    p_land_later: np.ndarray, p_alt: float, divert_minutes: float,
                    costs: CostModel, U: UtilityFunction) -> DecisionNetwork:
    bn = BayesNet()
    bn.add(decision_root("D", ACTIONS))
    bn.add(BayesNode("CatNow", (), CATS, {(): {c: float(p) for c, p in zip(CATS, belief_now / belief_now.sum())}}))
    bn.add(BayesNode("CatLater", ("CatNow",), CATS,
                     {(c,): {c2: float(trans_30[c, c2] / trans_30[c].sum()) for c2 in CATS} for c in CATS}))
    bn.add(BayesNode("LandNow", ("CatNow",), BOOL,
                     {(c,): {True: float(p_land_now[c]), False: 1 - float(p_land_now[c])} for c in CATS}))
    bn.add(BayesNode("LandLater", ("CatLater",), BOOL,
                     {(c,): {True: float(p_land_later[c]), False: 1 - float(p_land_later[c])} for c in CATS}))
    bn.add(BayesNode("AltOK", (), BOOL, {(): {True: p_alt, False: 1 - p_alt}}))

    per_min = costs.airborne_per_min + costs.delay_per_min
    divert = costs.airborne_per_min * divert_minutes + costs.diversion_fixed

    def cost(D, LandNow, LandLater, AltOK):
        div = divert + (0 if AltOK else costs.second_diversion)
        if D == "PROCEED":
            return 0.0 if LandNow else costs.missed_approach + 15 * per_min + div
        if D == "WAIT30":
            return 30 * per_min + (0.0 if LandLater else costs.missed_approach + 15 * per_min + div)
        return div

    def utility(D, LandNow, LandLater, AltOK):
        return U(-cost(D, LandNow, LandLater, AltOK))

    return DecisionNetwork(bn, "D", ACTIONS, ("D", "LandNow", "LandLater", "AltOK"), utility)


def analyse_flight_dn(dn: DecisionNetwork, U: UtilityFunction) -> Dict:
    best, eus = dn.best_action()
    out = {"best": best, "eu": eus,
           "certainty_equivalent_cost": {a: -U.inverse(v) for a, v in eus.items()},
           "plan_given_cat_later": dn.policy_given("CatLater")}
    for var, key in (("CatLater", "cat_later"), ("LandNow", "land_now")):
        base, with_info = dn.eu_with_and_without(var)
        out[f"vpi_{key}"] = with_info - base                                  # utility units
        out[f"vpi_{key}_usd"] = U.inverse(with_info) - U.inverse(base)        # certainty-equivalent $
    return out
