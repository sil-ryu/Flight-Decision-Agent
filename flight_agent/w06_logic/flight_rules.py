"""Week 6 applied: a propositional rule book that decides which actions are PERMITTED.

The decision-theoretic planner (Week 12) optimises cost; this knowledge base is a hard
safety layer ("shield") in front of it.  Rules are simplified paraphrases of:
  * 14 CFR 121.651 - do not begin the final approach when the latest weather report
    is below the approach minimums ("approach ban"),
  * 14 CFR 91.169 - the 1-2-3 rule for when an alternate is required,
  * operator fuel policy - never hold into the fuel needed to reach the alternate, and begin an
    approach only with fuel for a possible missed approach (one 15-minute circuit) on top of it.

Percepts are asserted as literals (true facts or their negation), so the KB is complete
for the queries and every answer can be checked three ways: forward chaining (Horn
subset), resolution refutation (full CNF), and truth-table model checking.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from .propositional import (Definite, clauses_of, conjoin, expr, pl_bc_entails, pl_fc_entails,
                            pl_resolution, tt_entails)

PERCEPTS = ["ObsAboveMins", "FreezingRain", "SevereIcing", "Windshear", "HoldFuel",
            "DivertFuel", "AltAvailable", "Forecast123", "MissedApproachFuel"]

HORN_RULES: List[Definite] = [
    Definite(("FreezingRain",), "SevereHazard"),
    Definite(("SevereIcing",), "SevereHazard"),
    Definite(("Windshear",), "Caution"),
    Definite(("ObsAboveMins", "NoSevereHazard", "MissedApproachFuel"), "ApproachPermitted"),
    Definite(("HoldFuel", "AltAvailable"), "HoldPermitted"),
    Definite(("AltAvailable", "DivertFuel"), "DivertPermitted"),
    Definite(("Forecast123",), "AlternateRequired"),
]

# full (non-Horn) theory used for resolution / model checking
FULL_RULES = [
    "FreezingRain ==> SevereHazard",
    "SevereIcing ==> SevereHazard",
    "SevereHazard ==> (FreezingRain | SevereIcing)",          # closed set of severe causes
    "NoSevereHazard <=> ~SevereHazard",
    "Windshear ==> Caution",
    "ApproachPermitted <=> (ObsAboveMins & NoSevereHazard & MissedApproachFuel)",
    "HoldPermitted <=> (HoldFuel & AltAvailable)",
    "DivertPermitted <=> (AltAvailable & DivertFuel)",
    "(~ApproachPermitted & ~HoldPermitted) ==> MustDivert",
    "Forecast123 ==> AlternateRequired",
]

ACTION_SYMBOL = {"APPROACH": "ApproachPermitted", "HOLD": "HoldPermitted", "DIVERT": "DivertPermitted"}


@dataclass
class RuleVerdict:
    percepts: Dict[str, bool]
    permitted: Dict[str, bool]
    derived: List[str]
    fc_trace: List[str]
    must_divert: bool
    alternate_required: bool
    caution: bool
    proofs: Dict[str, List[str]] = field(default_factory=dict)
    model_check: Dict[str, str] = field(default_factory=dict)

    def summary(self) -> str:
        ok = [a for a, v in self.permitted.items() if v]
        return f"permitted={ok} must_divert={self.must_divert} alternate_required={self.alternate_required}"


class FlightRulebook:
    def __init__(self):
        self.full = [expr(r) for r in FULL_RULES]

    def evaluate(self, percepts: Dict[str, bool], verify: bool = True) -> RuleVerdict:
        percepts = {"MissedApproachFuel": True, **percepts}     # callers that predate the fuel rule
        facts = [p for p, v in percepts.items() if v]
        # forward chaining over the Horn subset; NoSevereHazard by closed-world assumption
        _, trace1, derived = pl_fc_entails(HORN_RULES, facts, "SevereHazard")
        if "SevereHazard" not in derived:
            facts2 = facts + ["NoSevereHazard"]
            trace1.append("SevereHazard not derivable  =>  NoSevereHazard (closed-world assumption)")
        else:
            facts2 = facts
        _, trace2, derived = pl_fc_entails(HORN_RULES, facts2, "ApproachPermitted")
        permitted = {a: s in derived for a, s in ACTION_SYMBOL.items()}
        must_divert = not permitted["APPROACH"] and not permitted["HOLD"]
        verdict = RuleVerdict(percepts, permitted, sorted(derived), trace1 + trace2, must_divert,
                              "AlternateRequired" in derived, "Caution" in derived)
        if verify:
            self._verify(verdict)
        return verdict

    def _verify(self, v: RuleVerdict) -> None:
        literals = [expr(p) if val else expr("~" + p) for p, val in v.percepts.items()]
        kb = conjoin(self.full + literals)
        kb_clauses = [c for s in self.full + literals for c in clauses_of(s)]
        for action, sym in ACTION_SYMBOL.items():
            goal = expr(sym) if v.permitted[action] else expr("~" + sym)
            ok, proof = pl_resolution(kb_clauses, goal)
            v.proofs[action] = proof if ok else ["resolution could not prove " + str(goal)]
            ok, visited, _ = tt_entails(kb, goal, order=list(v.percepts))
            v.model_check[action] = f"{'entailed' if ok else 'NOT entailed'} ({visited} partial models visited)"

    def explain_backward(self, percepts: Dict[str, bool], action: str) -> List[str]:
        percepts = {"MissedApproachFuel": True, **percepts}
        facts = [p for p, val in percepts.items() if val]
        if not (percepts.get("FreezingRain") or percepts.get("SevereIcing")):
            facts.append("NoSevereHazard")
        _, proof = pl_bc_entails(HORN_RULES, facts, ACTION_SYMBOL[action])
        return proof
