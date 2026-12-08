"""Week 6 (propositional logic) and Week 7 (first-order logic)."""
from flight_agent.w06_logic.flight_rules import FlightRulebook
from flight_agent.w06_logic.propositional import (Definite, ask_three_valued, clauses_of, conjoin,
                                                  expr, pl_bc_entails, pl_fc_entails, pl_resolution,
                                                  to_cnf, tt_entails)
from flight_agent.w07_fol.fol import (Compound, FolKB, Var, fol_bc_ask, fol_fc_ask, fol_resolution,
                                      parse_term, prove_tree, unify)

WUMPUS = ["~P11", "B11 <=> (P12 | P21)", "B21 <=> (P11 | P22 | P31)", "~B11", "B21"]


def wumpus_kb():
    return conjoin([expr(s) for s in WUMPUS])


def test_wumpus_entailment_by_model_checking():
    ok, visited, _ = tt_entails(wumpus_kb(), expr("~P12"))
    ok_full, visited_full, _ = tt_entails(wumpus_kb(), expr("~P12"), prune=False)
    assert ok and ok_full and visited < visited_full          # pruning gives the same answer, cheaper
    assert ask_three_valued(wumpus_kb(), expr("P22")) == "unknown"
    assert ask_three_valued(wumpus_kb(), expr("P12")) == "no"


def test_wumpus_resolution_proof():
    clauses = [c for s in WUMPUS for c in clauses_of(expr(s))]
    proved, proof = pl_resolution(clauses, expr("~P12"))
    assert proved and proof[-1].endswith("{} (empty clause)")
    assert not pl_resolution(clauses, expr("P22"))[0]


def test_cnf_of_biconditional():
    cnf = str(to_cnf(expr("B11 <=> (P12 | P21)")))
    for lit in ("~B11", "P12", "P21", "~P12", "~P21", "B11"):
        assert lit in cnf


def test_horn_forward_and_backward_chaining():
    rules = [Definite(("P",), "Q"), Definite(("L", "M"), "P"), Definite(("B", "L"), "M"),
             Definite(("A", "P"), "L"), Definite(("A", "B"), "L")]
    ok, trace, _ = pl_fc_entails(rules, ["A", "B"], "Q")
    assert ok and len(trace) >= 4
    ok_b, proof = pl_bc_entails(rules, ["A", "B"], "Q")
    assert ok_b and proof[0].startswith("Q")


def test_flight_rules_approach_ban_and_fuel():
    rb = FlightRulebook()
    base = {"ObsAboveMins": False, "FreezingRain": False, "SevereIcing": False, "Windshear": False,
            "HoldFuel": True, "DivertFuel": True, "AltAvailable": True, "Forecast123": True}
    v = rb.evaluate(base)
    assert v.permitted == {"APPROACH": False, "HOLD": True, "DIVERT": True}
    assert v.alternate_required
    assert all(m.startswith("entailed") for m in v.model_check.values())
    v2 = rb.evaluate({**base, "HoldFuel": False})
    assert v2.must_divert and not v2.permitted["HOLD"]
    v3 = rb.evaluate({**base, "ObsAboveMins": True, "FreezingRain": True})
    assert not v3.permitted["APPROACH"]


def test_unification():
    assert unify(parse_term("Knows(John, x)"), parse_term("Knows(John, Jane)")) == {Var("x"): "Jane"}
    th = unify(parse_term("Knows(John, x)"), parse_term("Knows(y, Mother(y))"))
    assert th[Var("y")] == "John"
    assert unify(parse_term("Knows(John, x)"), parse_term("Knows(x, Elizabeth)")) is None
    assert unify(parse_term("P(x)"), parse_term("P(F(x))")) is None            # occurs check


CRIME = ["American(x) & Weapon(y) & Sells(x, y, z) & Hostile(z) => Criminal(x)",
         "Owns(Nono, M1)", "Missile(M1)", "Missile(x) & Owns(Nono, x) => Sells(West, x, Nono)",
         "Missile(x) => Weapon(x)", "Enemy(x, America) => Hostile(x)", "American(West)",
         "Enemy(Nono, America)"]


def test_crime_forward_backward_resolution():
    kb = FolKB(CRIME)
    q = parse_term("Criminal(x)")
    fc, trace = fol_fc_ask(kb, q)
    assert {str(a[Var("x")]) for a in fc} == {"West"}
    bc = list(fol_bc_ask(kb, q))
    assert bc and str(bc[0][Var("x")]) == "West"
    proved, _ = fol_resolution(kb, parse_term("Criminal(West)"))
    assert proved
    assert prove_tree(kb, parse_term("Criminal(West)"))[0].startswith("Criminal(West)")


def test_builtins_and_alternate_rule():
    kb = FolKB(["RunwayLength(a, l) & GreaterEq(l, 6000) => LongRunway(a)",
                "RunwayLength(KBOS, 10006)", "RunwayLength(KHPN, 5500)"])
    ans = {str(t[Var("x")]) for t in fol_bc_ask(kb, parse_term("LongRunway(x)"))}
    assert ans == {"KBOS"}
    fc, _ = fol_fc_ask(kb, parse_term("LongRunway(x)"))
    assert {str(t[Var("x")]) for t in fc} == {"KBOS"}


def test_resolution_gives_up_cleanly_on_a_non_theorem():
    from flight_agent.w06_logic.flight_rules import FULL_RULES
    from flight_agent.w06_logic.propositional import expr, pl_resolution, pl_resolve
    clauses = [c for r in FULL_RULES for c in clauses_of(expr(r))]
    ok, proof = pl_resolution(clauses, expr("ObsAboveMins ==> ApproachPermitted"))
    assert not ok                                     # not entailed (severe hazard possible)
    assert pl_resolve(frozenset({"A", "B"}), frozenset({"~A", "~B"})) == []   # tautologies dropped
    ok, _ = pl_resolution(clauses, expr("~ObsAboveMins ==> ~ApproachPermitted"))
    assert ok
