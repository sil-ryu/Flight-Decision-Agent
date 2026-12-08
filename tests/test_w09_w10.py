"""Week 9 (knowledge graphs, RAG) and Week 10 (Bayesian networks)."""
import pandas as pd

from flight_agent.w09_knowledge.graph import KnowledgeGraph
from flight_agent.w09_knowledge.graphrag import (Evidence, local_retrieve, template_briefing,
                                                 verify_citations)
from flight_agent.w09_knowledge.ontology import is_a, phenomena_from_wxcodes
from flight_agent.w10_bayes.bayesnet import (BOOL, BayesNet, BayesNode, boolean_node, elimination_ask,
                                             enumeration_ask, gibbs_ask, learn_cpt, likelihood_weighting,
                                             noisy_or_node, rejection_sampling)
from flight_agent.w10_bayes.fuzzy import belief, dempster_combine, low_visibility, plausibility

T, F = True, False


# --------------------------------------------------------------------------- Week 9 lecture example
def toastie_kg():
    kg = KnowledgeGraph()
    for sid, text in (("M", "The toastie comes with tomato soup."),
                      ("R", "The usual toastie filling is cheddar."),
                      ("F", "On Friday the toastie has hummus instead of cheddar."),
                      ("O", "Cheddar is a kind of cheese.")):
        kg.add_source(sid, "record", text)
    kg.add("toastie", "served_with", "tomato soup", "M")
    kg.add("toastie", "filling", "cheddar", "R", kind="default")
    kg.add("toastie", "filling", "hummus", "F", valid_from=pd.Timestamp("2026-03-06"),
           valid_to=pd.Timestamp("2026-03-07"), kind="exception")
    kg.add("cheddar", "kind_of", "cheese", "O")
    return kg


def test_two_arrow_inference_needs_both_relations():
    kg = toastie_kg()
    filling = [t.o for t in kg.query("toastie", "filling", at=pd.Timestamp("2026-03-05"))]
    assert filling == ["cheddar"]
    assert kg.query("cheddar", "kind_of", "cheese")                     # cheddar -> cheese
    assert not kg.query("tomato soup", "kind_of", "cheese")             # side dish is not a filling


def test_default_with_time_scoped_exception():
    kg = toastie_kg()
    friday = pd.Timestamp("2026-03-06 12:00")
    claims = {(t.o, t.kind) for t in kg.query("toastie", "filling", at=friday)}
    assert ("hummus", "exception") in claims
    exception = [t for t in kg.query("toastie", "filling", at=friday) if t.kind == "exception"][0]
    assert kg.support(exception).id == "F"                              # provenance


def test_retracting_a_source_withdraws_only_its_claims():
    kg = toastie_kg()
    kg.add_source("M2", "record", "new menu")
    gone = kg.supersede("M", "M2")
    assert [t.o for t in gone] == ["tomato soup"]
    assert kg.query("toastie", "filling")                               # filling claims survive


def test_ontology_finds_icing_in_fzra():
    assert phenomena_from_wxcodes("-FZRA BR") == ["FZRA", "BR"]
    assert phenomena_from_wxcodes("-RASN") == ["RA", "SN"]
    assert is_a("FZRA", "IcingHazard") and not is_a("RA", "IcingHazard")
    assert is_a("BLM", "InstrumentConditions")


def test_citation_check_flags_unsupported_sentences():
    ev = [Evidence("S1", "F", "record", "On Friday the toastie has hummus.")]
    good = verify_citations("Friday's toastie has hummus [S1].", ev)
    bad = verify_citations("Friday's toastie has hummus [S1]. It comes with soup [S9]. It is tasty.", ev)
    assert good == {"uncited_sentences": [], "unknown_citations": []}
    assert bad["unknown_citations"] == ["S9"] and len(bad["uncited_sentences"]) == 1


def test_local_retrieval_groups_claims_by_source():
    kg = toastie_kg()
    ev = local_retrieve(kg, ["toastie"])
    assert {e.source_id for e in ev} == {"M", "R", "F"}


# --------------------------------------------------------------------------- Week 10
def burglary():
    return BayesNet([
        boolean_node("Burglary", [], {(): 0.001}),
        boolean_node("Earthquake", [], {(): 0.002}),
        boolean_node("Alarm", ["Burglary", "Earthquake"],
                     {(T, T): 0.95, (T, F): 0.94, (F, T): 0.29, (F, F): 0.001}),
        boolean_node("JohnCalls", ["Alarm"], {(T,): 0.90, (F,): 0.05}),
        boolean_node("MaryCalls", ["Alarm"], {(T,): 0.70, (F,): 0.01}),
    ])


def test_burglary_284_exact():
    ev = {"JohnCalls": T, "MaryCalls": T}
    assert abs(enumeration_ask("Burglary", ev, burglary())[T] - 0.284) < 1e-3
    assert abs(elimination_ask("Burglary", ev, burglary())[T] - 0.284) < 1e-3


def test_compactness_10_numbers_vs_31():
    assert burglary().n_parameters() == 10


def sprinkler():
    return BayesNet([
        boolean_node("Cloudy", [], {(): 0.5}),
        boolean_node("Sprinkler", ["Cloudy"], {(T,): 0.10, (F,): 0.50}),
        boolean_node("Rain", ["Cloudy"], {(T,): 0.80, (F,): 0.20}),
        boolean_node("WetGrass", ["Sprinkler", "Rain"],
                     {(T, T): 0.99, (T, F): 0.90, (F, T): 0.90, (F, F): 0.00}),
    ])


def test_sprinkler_three_rainy_mornings_in_ten():
    ev = {"Sprinkler": T}
    assert abs(enumeration_ask("Rain", ev, sprinkler())[T] - 0.3) < 1e-9
    assert abs(rejection_sampling("Rain", ev, sprinkler(), 20_000)[T] - 0.3) < 0.03
    assert abs(likelihood_weighting("Rain", ev, sprinkler(), 20_000)[T] - 0.3) < 0.03


def test_gibbs_on_wet_grass():
    ev = {"Sprinkler": T, "WetGrass": T}
    exact = enumeration_ask("Rain", ev, sprinkler())[T]
    assert abs(gibbs_ask("Rain", ev, sprinkler(), 20_000)[T] - exact) < 0.03


def test_noisy_or():
    n = noisy_or_node("Fever", ["Cold", "Flu", "Malaria"], {"Cold": 0.6, "Flu": 0.2, "Malaria": 0.1})
    assert abs(n.cpt[(T, T, F)][F] - 0.12) < 1e-9 and abs(n.cpt[(T, T, T)][F] - 0.012) < 1e-9
    assert n.cpt[(F, F, F)][T] == 0


def test_learn_cpt_laplace():
    rows = [{"C": 0, "X": T}] * 3 + [{"C": 0, "X": F}]
    cpt = learn_cpt(rows, "X", ["C"], {"C": (0, 1), "X": BOOL}, alpha=1)
    assert abs(cpt[(0,)][T] - 4 / 6) < 1e-9 and cpt[(1,)][T] == 0.5


def test_fuzzy_is_not_probability_and_dempster_shafer():
    assert 0 < low_visibility(2.0) < 1
    m1 = {frozenset({"ice"}): 0.6, frozenset({"ice", "none"}): 0.4}
    m2 = {frozenset({"ice"}): 0.5, frozenset({"ice", "none"}): 0.5}
    m = dempster_combine(m1, m2)
    assert abs(belief(m, frozenset({"ice"})) - 0.8) < 1e-9
    assert plausibility(m, frozenset({"none"})) == 0.2 or abs(plausibility(m, frozenset({"none"})) - 0.2) < 1e-9
