"""Course-wide training stages: one stage per AI Principles week that is not already a
model-fitting step (HMM and Bayes-net learning live in their own modules).

Every stage works on the TRAINING months only, unless it says "held-out", and does one of
four things, stated in its label:

  learn     fit parameters to data (Kalman noise, evaluation-function weights, ...)
  build     compile a knowledge structure from data (route table, GraphRAG index, ...)
  verify    check a property on every case (heuristic admissibility, rule entailment, ...)
  evaluate  score something against data (agent tournament, held-out likelihood, ...)

Stages report through the progress callback: start / step / end, plus three display
metrics the training dashboard renders generically:
  headline  one sentence with the stage's result
  table     a titled list of row dicts
  chart     a titled line or bar chart spec (rows, x, y, optional series)
Each stage returns a JSON-serialisable artifact dict that the pipeline saves.
"""
from __future__ import annotations

import os

import time
from collections import Counter, defaultdict
from itertools import product
from typing import Dict, List

import numpy as np
import pandas as pd

from .. import config as C
from ..progress import Throttle, emit


# --------------------------------------------------------------------------- display helpers
def headline(log, stage, text):
    emit(log, "metric", stage, name="headline", text=text)


def table(log, stage, title, rows, caption=None):
    emit(log, "metric", stage, name="table", title=title, rows=rows, caption=caption)


def chart(log, stage, title, rows, x, y, series=None, kind="line", x_title=None, y_title=None,
          fmt=".3f", log_x=False, caption=None, sort=None):
    emit(log, "metric", stage, name="chart", title=title, rows=rows, x=x, y=y, series=series, chart_type=kind,
         x_title=x_title or x, y_title=y_title or y, fmt=fmt, log_x=log_x, caption=caption, sort=sort)


def training_times(store, every_h: float, offset_h: float = 12.0) -> List[pd.Timestamp]:
    """Sample times for the build/verify stages: every `every_h` hours in the training months.
    Only winter months (the archive has no April-October data).  With several winters the times
    are thinned evenly to one winter's worth, so these demonstration stages keep a fixed cost."""
    start = store.period[0].ceil("h") + pd.Timedelta(hours=offset_h)
    t = pd.date_range(start, pd.Timestamp(C.TRAIN_END) - pd.Timedelta(hours=6), freq=f"{every_h}h")
    t = t[t.month.isin(C.SEASON_MONTHS)]
    cap = int(151 * 24 / every_h)
    if len(t) > cap:
        t = t[np.unique(np.linspace(0, len(t) - 1, cap).round().astype(int))]
    return list(t)


# --------------------------------------------------------------------------- Week 2
def stage_w02_routes(ctx, log) -> Dict:
    """Build the all-pairs diversion route table with A*, compare every frontier rule against
    UCS (optimality, nodes expanded), verify the heuristic is admissible and consistent for
    every origin/goal, and learn how often each airway leg is hazard-penalised by PIREPs."""
    from ..w02_search.airspace import LANDED, Airspace, DiversionProblem, plan_diversion
    from ..w02_search.algorithms import check_admissible, check_consistent
    S, store, cfg = "w02_routes", ctx["store"], ctx["cfg"]
    st = C.STATIONS
    pairs = [(a, b) for a in st for b in st if a != b]
    hz_times = training_times(store, ctx.get("hazard_every_h", 24), offset_h=18)
    emit(log, "start", S, total=len(pairs) + len(hz_times))
    tick = Throttle(log, S, len(pairs) + len(hz_times))
    airspace = Airspace({s: store.coords(s) for s in st}, cfg.cruise_speed_kt, cfg.max_leg_nm)
    algs = ("BFS", "DFS", "IDS", "UCS", "Greedy", "A*")
    agg = {a: {"expanded": 0, "optimal": 0, "found": 0} for a in algs}
    adm, cons, routes = 0, 0, {}
    for i, (a, b) in enumerate(pairs):
        risk = {b: 0.0}
        ucs = plan_diversion(airspace, a, risk, "UCS")
        for alg in algs:
            r = ucs if alg == "UCS" else plan_diversion(airspace, a, risk, alg, dfs_budget=20_000)
            agg[alg]["expanded"] += r.expanded
            agg[alg]["found"] += r.alternate is not None
            agg[alg]["optimal"] += r.alternate is not None and abs(r.minutes - ucs.minutes) < 1e-6
            if alg == "A*":
                routes[f"{a}-{b}"] = {"path": r.path, "minutes": round(r.minutes, 1)}
        prob = DiversionProblem(airspace, a, risk)
        true = {s: (0.0 if s in (LANDED, b) else plan_diversion(airspace, s, risk, "UCS").minutes)
                for s in prob.graph}                       # exact cost-to-goal by UCS
        adm += len(check_admissible(prob, lambda s: true[s]))
        cons += len(check_consistent(prob))
        tick(i + 1, item=f"{a}->{b}")
    rows = [{"algorithm": k, "mean nodes expanded": round(v["expanded"] / len(pairs), 1),
             "routes found %": round(100 * v["found"] / len(pairs), 1),
             "optimal (= UCS cost) %": round(100 * v["optimal"] / len(pairs), 1)} for k, v in agg.items()]
    table(log, S, f"Search algorithms on all {len(pairs)} origin-destination pairs", rows,
          "Optimal = same route cost as uniform-cost search. DFS is tree search with only a path "
          "cycle check; it gives up after 20,000 expansions, which is why it does not always find a route.")
    chart(log, S, "Mean nodes expanded per route search", [{"algorithm": r["algorithm"],
          "nodes": r["mean nodes expanded"]} for r in rows], "algorithm", "nodes", kind="bar",
          x_title="algorithm", y_title="mean nodes expanded", fmt=".1f", sort=list(algs))

    # learned: how often PIREP hazards penalise each leg (training months, once a day)
    hits, pen = Counter(), defaultdict(list)
    for j, t in enumerate(hz_times):
        sp = Airspace({s: store.coords(s) for s in st}, cfg.cruise_speed_kt, cfg.max_leg_nm)
        sp.add_pirep_hazards(store.pireps_near("KBDL", t, 300, cfg.pirep_window_h, 30_000))
        for leg, minutes in sp.leg_penalty_min.items():
            hits["-".join(leg)] += 1
            pen["-".join(leg)].append(minutes)
        tick(len(pairs) + j + 1, item=str(t.date()))
    n_legs = sum(1 for _ in airspace.legs().values() for _ in _) // 2
    leg_rows = [{"leg": k, "hours with hazard %": round(100 * v / len(hz_times), 1),
                 "mean penalty min": round(float(np.mean(pen[k])), 1)} for k, v in hits.most_common(10)]
    table(log, S, "Airway legs most often penalised by PIREP hazards (sampled daily)", leg_rows)
    a_star = agg["A*"]
    headline(log, S, f"Built {len(pairs)} A* routes over {n_legs} airway legs. A* was optimal on "
             f"{a_star['optimal']}/{len(pairs)} pairs, expanding {rows[-1]['mean nodes expanded']} nodes on average "
             f"vs {rows[3]['mean nodes expanded']} for UCS. Heuristic violations: {adm} admissibility, {cons} consistency.")
    emit(log, "end", S)
    return {"routes": routes, "algorithms": rows, "admissibility_violations": adm,
            "consistency_violations": cons, "leg_hazard_frequency": leg_rows}


# --------------------------------------------------------------------------- Week 6
SAFETY_THEOREMS = [
    ("Approach ban: below minimums means no approach", "~ObsAboveMins ==> ~ApproachPermitted", True),
    ("Freezing rain forbids the approach", "FreezingRain ==> ~ApproachPermitted", True),
    ("No holding without an alternate", "~AltAvailable ==> ~HoldPermitted", True),
    ("Below minimums and no holding fuel forces a diversion", "(~ObsAboveMins & ~HoldFuel) ==> MustDivert", True),
    ("Sanity (must FAIL): above minimums always permits the approach", "ObsAboveMins ==> ApproachPermitted", False),
]


def stage_w06_rules(ctx, log) -> Dict:
    """Compile the rule book into a decision table over all 2^8 percept combinations and
    verify that forward chaining, resolution and truth-table model checking agree on every
    one; prove safety theorems from the rules alone; measure how often each rule's trigger
    occurred in the training data."""
    from ..w06_logic.flight_rules import ACTION_SYMBOL, FULL_RULES, PERCEPTS, FlightRulebook
    from ..w06_logic.propositional import clauses_of, conjoin, expr, pl_resolution, tt_entails
    S, store = "w06_rules", ctx["store"]
    combos = list(product([False, True], repeat=len(PERCEPTS)))
    emit(log, "start", S, total=len(combos) + len(SAFETY_THEOREMS))
    tick = Throttle(log, S, len(combos) + len(SAFETY_THEOREMS))
    rb = FlightRulebook()
    agree, permitted, must = 0, Counter(), 0
    decision_table = []
    for i, c in enumerate(combos):
        p = dict(zip(PERCEPTS, c))
        v = rb.evaluate(p, verify=True)
        ok = all(not pr[0].startswith("resolution could not") for pr in v.proofs.values()) and \
            all(m.startswith("entailed") for m in v.model_check.values())
        agree += ok
        for a, allowed in v.permitted.items():
            permitted[a] += allowed
        must += v.must_divert
        decision_table.append({"percepts": [k for k, x in p.items() if x],
                               "permitted": [a for a, x in v.permitted.items() if x]})
        tick(i + 1)
    kb = conjoin([expr(r) for r in FULL_RULES])
    clauses = [cl for r in FULL_RULES for cl in clauses_of(expr(r))]
    thm_rows = []
    for j, (name, goal, expected) in enumerate(SAFETY_THEOREMS):
        tt, visited, _ = tt_entails(kb, expr(goal))
        res, proof = pl_resolution(clauses, expr(goal))
        thm_rows.append({"property": name, "sentence": goal, "truth table": "entailed" if tt else "not entailed",
                         "resolution": "proved" if res else ("not proved (search limit)" if proof else "not proved"),
                         "as expected": (tt == expected) and (res == expected)})
        tick(len(combos) + j + 1)
    table(log, S, "Safety properties proved from the rules alone (no percepts)", thm_rows,
          "The last row is a deliberate non-theorem: it shows the checker does not accept everything.")
    table(log, S, f"Decision table over all {len(combos)} percept combinations",
          [{"action": a, "permitted in % of cases": round(100 * permitted[a] / len(combos), 1)}
           for a in ACTION_SYMBOL] + [{"action": "MustDivert", "permitted in % of cases": round(100 * must / len(combos), 1)}])
    # how often the triggers occurred in the training data (hourly METARs)
    m = store.metar[store.metar["time"] < pd.Timestamp(C.TRAIN_END)]
    m = m[m["time"].dt.minute >= 45]
    trig = m.groupby("station").agg(below_minimums=("below_mins", "mean"),
                                    freezing_precip=("precip", lambda x: (x == 3).mean()))
    trig_rows = [{"airport": s, "approach ban in force %": round(100 * r.below_minimums, 2),
                  "freezing precipitation %": round(100 * r.freezing_precip, 2)} for s, r in trig.iterrows()]
    chart(log, S, "Share of training hours with the approach ban in force", trig_rows, "airport",
          "approach ban in force %", kind="bar", x_title="airport", y_title="% of hourly reports", fmt=".2f")
    all_ok = all(r["as expected"] for r in thm_rows)
    headline(log, S, f"Forward chaining, resolution and truth tables agree on {agree}/{len(combos)} percept "
             f"combinations; {sum(r['as expected'] for r in thm_rows)}/{len(thm_rows)} safety checks behaved as "
             f"expected{'' if all_ok else ' - CHECK THE RULES'}.")
    emit(log, "end", S)
    return {"agreement": f"{agree}/{len(combos)}", "theorems": thm_rows, "decision_table": decision_table,
            "trigger_frequency": trig_rows}


# --------------------------------------------------------------------------- Week 9
def stage_w09_index(ctx, log) -> Dict:
    """GraphRAG indexing: build a knowledge-graph snapshot every 18 h of the training
    months, count facts, defaults (TAF base groups), retractions (amended TAFs), ontology
    concepts and airport communities, and keep each snapshot's hazards for Week 7."""
    from ..w09_knowledge.builder import build_snapshot, hazards_by_airport
    from ..w09_knowledge.graphrag import global_reports
    S, store = "w09_index", ctx["store"]
    times = training_times(store, ctx.get("snapshot_every_h", 18))
    emit(log, "start", S, total=len(times))
    tick = Throttle(log, S, len(times))
    tot, phen, fphen, comm_sizes, withdrawn, worst = Counter(), Counter(), Counter(), Counter(), 0, Counter()
    snapshots = []
    kg = None
    for i, t in enumerate(times):
        kg = build_snapshot(store, t, horizon_h=6)
        for k, v in kg.stats().items():
            tot[k] += v
        phen.update(tr.o for tr in kg.query(p="observed_phenomenon"))
        fphen.update(tr.o for tr in kg.query(p="forecast_phenomenon"))
        comms = kg.communities("near", members=C.STATIONS)
        comm_sizes[len(comms)] += 1
        withdrawn += len(kg.withdrawn)
        for rep in global_reports(kg, t):
            worst[rep["worst"]] += 1
        snapshots.append((t, hazards_by_airport(kg, t + pd.Timedelta(minutes=30))))
        tick(i + 1, item=str(t))
    ctx["snapshots"] = snapshots
    n = len(times)
    table(log, S, "Average snapshot size", [{"quantity": k, "mean per snapshot": round(v / n, 1)}
                                             for k, v in tot.items()] +
          [{"quantity": "superseded TAFs (older issue retracted)", "mean per snapshot": round(withdrawn / n, 2)}])
    concept_rows = [{"phenomenon": p, "observed in snapshots": c, "forecast in snapshots": fphen.get(p, 0),
                     "ontology chain": kg.concept_chain(p)} for p, c in (phen + fphen).most_common(12)]
    table(log, S, "Weather phenomena and their ontology classes", concept_rows)
    chart(log, S, "Community reports by worst category (global GraphRAG map step)",
          [{"worst category": c, "reports": worst.get(c, 0)} for c in C.CATEGORIES], "worst category", "reports",
          kind="bar", x_title="worst category in community", y_title="community reports", fmt=".0f",
          sort=list(C.CATEGORIES))
    headline(log, S, f"Indexed {n} snapshots ({sum(tot.values()) // max(n, 1)} items each on average); "
             f"{withdrawn} superseded TAFs retracted (a newer issue replaces the older one); communities per snapshot: "
             + ", ".join(f"{k} ({v}x)" for k, v in sorted(comm_sizes.items())) + ".")
    emit(log, "end", S)
    return {"snapshots": n, "mean_stats": {k: v / n for k, v in tot.items()}, "phenomena": concept_rows,
            "community_count_histogram": dict(comm_sizes), "retractions": withdrawn}


# --------------------------------------------------------------------------- Week 7
def stage_w07_alternates(ctx, log) -> Dict:
    """Ask the first-order KB for SuitableAlternate(x) for every destination at every indexed
    snapshot; verify forward chaining derives exactly what backward chaining proves; learn
    how often each airport qualifies as an alternate and why rejected ones fail."""
    from ..w07_fol.alternates import find_alternates
    S, store, cfg = "w07_alternates", ctx["store"], ctx["cfg"]
    snaps = ctx["snapshots"]
    total = len(snaps) * len(C.STATIONS)
    emit(log, "start", S, total=total)
    tick = Throttle(log, S, total)
    max_range = 45 / 60 * cfg.cruise_speed_kt
    agree, queries, cand, ok, reasons = 0, 0, Counter(), Counter(), Counter()
    k = 0
    for i, (t, hazards) in enumerate(snaps):
        for dest in C.STATIONS:
            ans = find_alternates(store, dest, t, t + pd.Timedelta(minutes=30), hazards, 6000, max_range,
                                  check_fc=True)
            queries += 1
            agree += ans.fc_agrees
            for f in ans.facts:
                if f.station == dest:
                    continue
                cand[f.station] += 1
                if f.station in ans.suitable:
                    ok[f.station] += 1
                elif i % 4 == 0:
                    reasons.update(ans.why_not(f.station))
            k += 1
            tick(k, item=f"{t:%m-%d %H}Z {dest}")
    rows = [{"airport": s, "suitable when asked %": round(100 * ok[s] / cand[s], 1) if cand[s] else None,
             "times considered": cand[s]} for s in C.STATIONS]
    chart(log, S, "How often each airport qualifies as an alternate (training months)", rows, "airport",
          "suitable when asked %", kind="bar", x_title="airport", y_title="% of queries where suitable", fmt=".1f")
    table(log, S, "Why rejected airports failed (premise that could not be proved)",
          [{"failed premise": r, "count": c} for r, c in reasons.most_common()])
    headline(log, S, f"{queries} FOL queries; forward chaining agreed with backward chaining on {agree}/{queries}. "
             f"Most often unsuitable premise: {reasons.most_common(1)[0][0] if reasons else 'none'}.")
    emit(log, "end", S)
    return {"queries": queries, "fc_bc_agreement": f"{agree}/{queries}", "alternate_prior": rows,
            "rejection_reasons": dict(reasons)}


# --------------------------------------------------------------------------- Week 10
OBSERVED = ["Category", "BelowMins", "Precip", "Crosswind", "Icing", "Windshear"]


def stage_w10_checks(ctx, log) -> Dict:
    """Held-out check of the learned network: log-likelihood of the test-month rows under the
    Bayes net vs a model with the same variables but no edges (all independent); then the
    accuracy of each sampling algorithm against exact inference as the sample count grows."""
    from ..w10_bayes.bayesnet import elimination_ask, gibbs_ask, likelihood_weighting, rejection_sampling
    S, store, bn = "w10_checks", ctx["store"], ctx["bn"].bn
    ns = (100, 300, 1000, 3000)
    seeds = (0, 1)
    emit(log, "start", S, total=len(C.STATIONS) + 1 + len(ns) * len(seeds))
    test_rows = type(ctx["bn"]).collect_rows(store, C.TRAIN_END, C.TEST_END, progress=log, stage=S,
                                             total=len(C.STATIONS) + 1 + len(ns) * len(seeds))
    train_rows = ctx["bn_rows"]
    marg = {}
    for v in OBSERVED:
        dom = bn.domain(v)
        cnt = Counter(r[v] for r in train_rows)
        marg[v] = {x: (cnt[x] + 1) / (len(train_rows) + len(dom)) for x in dom}
    ll_bn = np.zeros(len(OBSERVED))
    ll_ind = np.zeros(len(OBSERVED))
    for r in test_rows:
        for j, v in enumerate(OBSERVED):
            ll_bn[j] += np.log2(bn.nodes[v].p(r[v], r))
            ll_ind[j] += np.log2(marg[v][r[v]])
    n = max(len(test_rows), 1)
    var_rows = [{"variable": v, "parents": ", ".join(bn.nodes[v].parents) or "-",
                 "bits/row (Bayes net)": round(-ll_bn[j] / n, 4), "bits/row (independent)": round(-ll_ind[j] / n, 4)}
                for j, v in enumerate(OBSERVED)]
    table(log, S, f"Held-out fit on {len(test_rows):,} test-month rows (lower = better)", var_rows,
          "Same variables; the independent model has no edges. The gap is what the network structure buys.")
    emit(log, "step", S, done=len(C.STATIONS) + 1, total=len(C.STATIONS) + 1 + len(ns) * len(seeds), item="likelihood")

    e = {"Category": 3, "Precip": 2}
    exact = elimination_ask("Missed", e, bn)[True]
    methods = {"rejection sampling": lambda m, s: rejection_sampling("Missed", e, bn, m, seed=s)[True],
               "likelihood weighting": lambda m, s: likelihood_weighting("Missed", e, bn, m, seed=s)[True],
               "Gibbs sampling": lambda m, s: gibbs_ask("Missed", e, bn, m, burn_in=min(500, m // 5), seed=s)[True]}
    conv, k = [], len(C.STATIONS) + 1
    for m in ns:
        errs = defaultdict(list)
        for s in seeds:
            for name, f in methods.items():
                errs[name].append(abs(f(m, s) - exact))
            k += 1
            emit(log, "step", S, done=k, total=len(C.STATIONS) + 1 + len(ns) * len(seeds), item=f"n={m}")
        for name, v in errs.items():
            conv.append({"method": name, "samples": m, "abs error": float(np.mean(v))})
    chart(log, S, f"Sampling error vs exact P(Missed | LIFR, snow) = {exact:.3f}", conv, "samples", "abs error",
          series="method", x_title="samples", y_title="absolute error", fmt=".4f", log_x=True,
          caption="Rejection sampling and likelihood weighting converge; Gibbs mixes slowly here because "
                  "BelowMins is almost determined by Category.")
    gain = (ll_bn.sum() - ll_ind.sum()) / n
    headline(log, S, f"On unseen Feb-Mar data the network needs {gain:.3f} fewer bits per row than the "
             f"independent model ({-ll_bn.sum() / n:.3f} vs {-ll_ind.sum() / n:.3f}), so the learned "
             f"dependencies generalise. Exact P(Missed | LIFR, snow) = {exact:.3f}.")
    emit(log, "end", S)
    return {"test_rows": len(test_rows), "bits_per_row": {"bayes_net": -ll_bn.sum() / n, "independent": -ll_ind.sum() / n},
            "by_variable": var_rows, "sampling_convergence": conv, "exact_query": exact}


# --------------------------------------------------------------------------- Week 11 (filters)
Q_GRID = (0.01, 0.05, 0.2, 1.0, 5.0, 20.0, 50.0)
R_GRID = (0.001, 0.02, 0.1, 0.5)
ADOPT_MARGIN = 0.98          # learned Kalman noise is used only if it beats persistence by >= 2 %


def stage_w11_freezing(ctx, log) -> Dict:
    """Learn how long freezing precipitation lasts (survival by spell age), training months only.
    The weather HMM tracks only the flight category; this tells the planner how long a
    freezing-rain approach ban is likely to last."""
    from ..w11_temporal.freezing import FreezingPersistence
    S = "w11_freezing"
    emit(log, "start", S, total=1)
    fp = FreezingPersistence.fit(ctx["store"])
    emit(log, "step", S, done=1, total=1)
    names = ["<1 h", "1-2 h", "2-4 h", ">=4 h"]
    rows = [{"spell age": n, "reports": int(c[1]),
             **{f"P(still) {lbl}": round(float(r[k]), 2) for lbl, k in (("30 min", 2), ("1 h", 4), ("2 h", 8), ("4 h", 16))}}
            for n, r, c in zip(names, fp.survival, fp.counts)]
    table(log, S, "P(freezing precipitation still reported later | reported now)", rows,
          caption="Counted over every training-month METAR with FZRA/FZDZ/PL; shrunk toward the all-ages curve.")
    chart(log, S, "Freezing-precipitation survival by spell age",
          [{"minutes ahead": 15 * k, "spell age": n, "P(still freezing)": float(r[k])}
           for n, r in zip(names, fp.survival) for k in range(0, 33, 2)],
          x="minutes ahead", y="P(still freezing)", series="spell age", fmt=".2f")
    headline(log, S, f"{fp.n_reports} training reports with freezing precipitation: a spell that has lasted "
                     f"2-4 h is still going 1 h later with P={fp.survival[2][4]:.2f} (the category HMM alone implied ~0).")
    emit(log, "end", S)
    ctx["freezing"] = fp
    return fp.to_dict()


def stage_w11_blm_hazard(ctx, log) -> Dict:
    """Learn how long below-minimums weather lasts from the conditions now (discrete-time logistic
    hazard over every training spell), compare it with the age-only table by leave-one-winter-out
    log-loss, and adopt it only if it is better."""
    from ..w11_temporal.hazard import BLMHazard
    S = "w11_blm_hazard"
    emit(log, "start", S, total=1)
    model = BLMHazard.fit(ctx["store"])
    emit(log, "step", S, done=1, total=1)
    rep = model.report
    table(log, S, "Held-out log-loss per 15-minute interval (leave one winter out)",
          [{"model": k, "log-loss": v} for k, v in rep["cv_log_loss"].items()])
    table(log, S, "P(landable within 30 / 60 / 90 min), held-out", rep["clear_within"])
    table(log, S, "Coefficients", rep["coefficients"],
          caption="Standardised covariates; airport effects are shrunk toward 0 (partial pooling).")
    chart(log, S, "Reliability of P(landable within 60 min)", rep["reliability_60min"], x="predicted", y="observed",
          kind="line", fmt=".2f")
    if rep.get("venn_abers"):
        table(log, S, "W12 Venn-Abers intervals on P(landable within ...), leave one group out", rep["venn_abers"],
              caption="Width = p1 - p0: the model's own uncertainty about its probability.")
    cv = rep["cv_log_loss"]
    best = min((v for k, v in cv.items() if k.startswith("covariates")))
    headline(log, S, f"{rep['spells']:,} below-minimums spells: held-out log-loss {best:.4f} with covariates vs "
                     f"{cv['age']:.4f} age only (better in {rep['groups_better_than_age_only']} groups) -> "
                     f"{'adopted' if model.adopted else 'not adopted'}.")
    emit(log, "end", S)
    ctx["blm_hazard"] = model
    return rep


def stage_w12_calibration(ctx, log) -> Dict:
    """Recalibrate P(land at destination | hold now) on training-month replays (W12, with W10/W11).
    Data: force HOLD, let the agent fly the rest, record whether it landed (parallel workers).
    Map: none / Platt / beta, chosen by storm-day-grouped CV log-loss; adopted only if it
    beats the raw probability by the ADOPT_MARGIN rule."""
    import pickle
    import tempfile
    from ..evaluation.calibration_data import collect
    from ..w12_decisions.calibration import ADOPT_MARGIN, SCOPE, select
    S = "w12_calibration"
    n = ctx.get("calibration_n", 2000)
    emit(log, "start", S, total=n)
    with tempfile.NamedTemporaryFile(suffix=".pkl", delete=False, dir=C.MODEL_DIR) as fh:
        pickle.dump({"hmm": ctx["hmm"], "bn": ctx["bn"], "freezing": ctx.get("freezing"),
                     "blm_hazard": ctx.get("blm_hazard")}, fh)
        model_file = fh.name
    try:
        df = collect(n=n, workers=ctx.get("workers", 1), progress=log, stage=S, model_file=model_file, echo=None)
    finally:
        os.remove(model_file)
    df.to_csv(C.MODEL_DIR / "calibration_data.csv", index=False)
    hard = df[df["approach_banned"].astype(bool)]           # the decisions the map is used for
    res = select(hard["p_hold"], hard["landed"], hard["day"])
    res["scope"] = SCOPE
    res["n_all_scenarios"] = int(len(df))
    table(log, S, "Calibration candidates (cross-validated, folds = whole storm days)", res["table"],
          caption=f"{res['n']} hard training decisions (approach banned, holding allowed); base rate of landing after a hold "
                  f"{res['base_rate']:.2f}. Adopted only if CV log-loss <= {ADOPT_MARGIN:.0%} of the raw probability's.")
    rows = [{"bin": i + 1, "kind": k, "predicted": r["predicted"], "observed": r["observed"]}
            for k, rel in (("raw", res["reliability_before"]), ("calibrated (CV)", res["reliability_after_cv"]))
            for i, r in enumerate(rel)]
    table(log, S, "Reliability: predicted vs observed P(land after holding), equal-count bins",
          [{"kind": r["kind"], "bin": r["bin"], "predicted": r["predicted"], "observed": r["observed"]} for r in rows])
    headline(log, S, f"P(land | hold): raw log-loss {res['uncalibrated_log_loss']:.3f} -> "
                     f"{res['candidate']} {res['cv_log_loss']:.3f} (CV); "
                     + ("adopted." if res["adopted"] else "not adopted (no clear gain).")
                     + f" {len(hard)} of {len(df)} scenarios had the approach banned.")
    emit(log, "end", S)
    ctx["hold_calibration"] = res
    return res


def stage_w11_filters(ctx, log) -> Dict:
    """Learn the Kalman filter's noise parameters (level process noise q, sensor noise r) by
    minimising one-step-ahead prediction error of log visibility on training METAR windows,
    compared with the persistence forecast (next = last observation); measure how
    particle-filter error shrinks with the number of particles."""
    from ..w11_temporal.flight_hmm import metar_likelihood
    from ..w11_temporal.kalman import one_step_errors
    from ..w11_temporal.particle import particle_filter
    S, store, hmm = "w11_filters", ctx["store"], ctx["hmm"]
    rng = np.random.default_rng(3)
    times = training_times(store, ctx.get("kalman_every_h", 7))
    windows = []
    for t in times:
        st = C.STATIONS[rng.integers(len(C.STATIONS))]
        w = store.metar_window(st, t - pd.Timedelta(hours=8), t)
        if len(w) >= 6 and w["vis"].astype(float).std() > 0:
            z = np.log(w["vis"].values.astype(float) + 0.1)
            dt = np.r_[1.0, np.diff(w["time"].values).astype("timedelta64[m]").astype(float) / 60.0]
            windows.append((st, t, z, dt, w))
    ns = (30, 100, 300, 1000, 3000, 10_000)
    total = len(Q_GRID) * len(R_GRID) + len(ns)
    emit(log, "start", S, total=total)
    persistence = float(np.mean(np.concatenate([z[3:] - z[2:-1] for _, _, z, _, _ in windows]) ** 2))
    grid, k = [], 0
    for q in Q_GRID:
        for r in R_GRID:
            errs = np.concatenate([one_step_errors(z, dt, q_level=q, r=r) for _, _, z, dt, _ in windows])
            grid.append({"q_level": q, "series": f"Kalman, r = {r}", "r_value": r, "MSE": float(np.mean(errs ** 2))})
            k += 1
            emit(log, "step", S, done=k, total=total, item=f"q={q}, r={r}")
    best = min(grid, key=lambda g: g["MSE"])
    default = {"MSE": float(np.mean(np.concatenate([one_step_errors(z, dt) for _, _, z, dt, _ in windows]) ** 2))}
    adopted = best["MSE"] <= ADOPT_MARGIN * persistence
    rows = [{k2: v for k2, v in g.items() if k2 != "r_value"} for g in grid]
    rows += [{"q_level": q, "series": "persistence (last observation)", "MSE": persistence} for q in Q_GRID]
    chart(log, S, "One-step prediction error of log visibility (training windows)", rows, "q_level", "MSE",
          series="series", x_title="level process noise q", y_title="mean squared error", fmt=".4f", log_x=True,
          caption="As q grows the filter follows each new report and converges to persistence.")

    # particle filter vs exact forward filtering on the same windows (Markov chain, METAR evidence)
    pf_rows = []
    sample = windows[:30]
    evs = []
    for _, _, _, _, w in sample:
        evs.append([metar_likelihood(int(c), hmm.obs_accuracy) for c in w["category"].values])
    for m in ns:
        tv = []
        for ev in evs:
            exact = hmm.hmm.forward(ev, hmm.hmm.stationary())[-1]
            pf = particle_filter(hmm.hmm, ev, n=m, seed=1, prior=hmm.hmm.stationary())[-1]
            tv.append(0.5 * np.abs(pf - exact).sum())
        pf_rows.append({"particles": m, "total variation": float(np.mean(tv))})
        k += 1
        emit(log, "step", S, done=k, total=total, item=f"{m} particles")
    chart(log, S, "Particle filter vs exact filtering", pf_rows, "particles", "total variation",
          x_title="particles", y_title="mean total-variation distance", fmt=".4f", log_x=True,
          caption="Error falls roughly as 1/sqrt(particles).")
    headline(log, S, f"Kalman noise searched on {len(windows)} training windows: best q = {best['q_level']}, "
             f"r = {best['r_value']} (MSE {best['MSE']:.4f}); persistence MSE {persistence:.4f}; hand-set "
             f"defaults q = 0.02, r = 0.05: {default['MSE']:.4f}. "
             + ("The learned filter beats persistence and is adopted by the agent. " if adopted else
                "No filter setting beats persistence, so the agent keeps the hand-set noise (the trend is "
                "descriptive, not a better forecast). ")
             + f"Particle filter error: {pf_rows[0]['total variation']:.3f} with {ns[0]} particles, "
             f"{pf_rows[-1]['total variation']:.4f} with {ns[-1]:,}.")
    emit(log, "end", S)
    return {"params": {"q_level": best["q_level"], "r": best["r_value"]} if adopted else {},
            "adopted": adopted, "best": {"q_level": best["q_level"], "r": best["r_value"], "mse": best["MSE"]},
            "persistence_mse": persistence, "default_mse": default["MSE"], "windows": len(windows),
            "particle_convergence": pf_rows}


# --------------------------------------------------------------------------- Week 1
def stage_w01_tournament(ctx, log) -> Dict:
    """Run the five agent programs (simple reflex, model-based reflex, goal-based, learning,
    utility-based) through the replay environment on held-out TRAINING scenarios (not used by
    the tuning stage) and score them with the performance measure."""
    from ..evaluation.backtest import run_agent, summarise
    from ..w01_agents.agents import (GoalBasedAgent, LearningAgent, ModelBasedReflexAgent,
                                     SimpleReflexAgent, UtilityBasedAgent)
    S, store = "w01_tournament", ctx["store"]
    held = ctx["heldout"]
    agents = [SimpleReflexAgent(), ModelBasedReflexAgent(), GoalBasedAgent(),
              LearningAgent(ctx["agent"], ctx["tuned_params"]), UtilityBasedAgent(ctx["agent"])]
    total = len(agents) * len(held)
    emit(log, "start", S, total=total)
    tick = Throttle(log, S, total)
    res, frames = [], {}
    for i, ag in enumerate(agents):
        df = run_agent(store, ag, held, on_episode=lambda j, i=i, n=ag.name: tick(i * len(held) + j + 1, item=n))
        frames[ag.name] = df
        res.append({"agent": ag.name, **summarise(df)})
    tick(total)
    ctx["tournament"] = frames
    table(log, S, f"Performance measure on {len(held)} held-out training scenarios", res)
    chart(log, S, "Mean replayed cost per flight (lower is better)",
          [{"agent": r["agent"], "mean cost $": r["mean_cost_usd"]} for r in res], "agent", "mean cost $",
          kind="bar", x_title="agent program", y_title="mean cost (USD)", fmt="$,.0f")
    best = min(res, key=lambda r: r["mean_cost_usd"])
    headline(log, S, f"Best agent program on held-out training scenarios: {best['agent']} "
             f"(${best['mean_cost_usd']:,.0f} per flight, {best['emergency_%']}% emergencies).")
    emit(log, "end", S)
    return {"scenarios": len(held), "results": res}


# --------------------------------------------------------------------------- Week 12
def stage_w12_decisions(ctx, log) -> Dict:
    """Decision analysis over training situations: how often risk aversion changes the choice,
    how often an action is dominated, the value of perfect information about the weather in
    30 minutes vs the cost of waiting for it (myopic information gathering), and the
    optimizer's curse of the tuning stage (selected training cost vs held-out cost, and the
    Bayesian shrinkage correction)."""
    from ..agent import FlightSituation
    from ..evaluation.backtest import run_agent
    from ..w01_agents.agents import LearningAgent
    from ..w12_decisions.utility import shrink_estimate
    S, store, agent = "w12_decisions", ctx["store"], ctx["agent"]
    sits = ctx["heldout"][: ctx.get("n_decisions", 40)]
    emit(log, "start", S, total=len(sits) + 1)
    tick = Throttle(log, S, len(sits) + 1)
    decisions, rows = [], []
    wait_cost = 30 * (C.CostModel().airborne_per_min + C.CostModel().delay_per_min)
    for i, sc in enumerate(sits):
        d = agent.decide(FlightSituation(sc.dest, sc.start, holding_fuel_min=int(sc.holding_fuel_min)))
        w12 = d.details["week12"]
        dn = w12["decision_network"]
        decisions.append(d)
        rows.append({"dest": sc.dest, "time": str(sc.start), "fuel": sc.holding_fuel_min, "choice": d.action,
                     "risk-neutral choice": w12["risk_neutral_choice"],
                     "risk premium $": w12["risk_premium"].get(d.action, 0.0),
                     "dominated actions": len(w12["dominated_by"]),
                     "VPI weather in 30 min $": round(dn["vpi_cat_later_usd"], 0),
                     "worth waiting for": dn["vpi_cat_later_usd"] > wait_cost})
        tick(i + 1, item=f"{sc.dest} {sc.start}")
    ctx["decisions"] = decisions
    n = len(rows)
    changed = sum(r["choice"] != r["risk-neutral choice"] for r in rows)
    dominated = sum(r["dominated actions"] > 0 for r in rows)
    worth = sum(r["worth waiting for"] for r in rows)
    vpi = [r["VPI weather in 30 min $"] for r in rows]
    table(log, S, f"{n} training decision situations", rows)
    chart(log, S, "Value of knowing the weather 30 min ahead, per situation",
          [{"situation": i + 1, "VPI $": v} for i, v in enumerate(sorted(vpi))], "situation", "VPI $",
          x_title="situations (sorted)", y_title="VPI (USD, certainty equivalent)", fmt="$,.0f",
          caption=f"Waiting 30 min for that information costs about ${wait_cost:,.0f}.")

    # optimizer's curse of the tuning stage
    tuning = ctx["tuning"]
    learner = LearningAgent(agent, ctx["tuned_params"])
    train_costs = run_agent(store, learner, ctx["train"])["cost"].values
    est = float(train_costs.mean())
    est_var = float(train_costs.var(ddof=1) / len(train_costs))
    pol = np.array(tuning["all_policy_costs"], dtype=float)
    shrunk = shrink_estimate(est, est_var, float(pol.mean()), float(pol.var(ddof=1)) if len(pol) > 1 else 0.0)
    held_cost = float(ctx["tournament"]["learning (tuned thresholds)"]["cost"].mean())
    tick(len(sits) + 1)
    curse = [{"estimate": "selected policy, training cost (biased)", "mean cost $": round(est, 0)},
             {"estimate": "after Bayesian shrinkage", "mean cost $": round(shrunk, 0)},
             {"estimate": "same policy on held-out training scenarios", "mean cost $": round(held_cost, 0)}]
    table(log, S, f"Optimizer's curse: best of {len(pol)} policies tried by local search", curse,
          "Picking the best of many noisy estimates makes the winner look better than it is.")
    headline(log, S, f"Risk aversion changed the choice in {changed}/{n} situations; {dominated}/{n} had a "
             f"dominated action; waiting for the 30-min weather was worth its ${wait_cost:,.0f} cost in "
             f"{worth}/{n}. Tuned policy: ${est:,.0f} on training, ${held_cost:,.0f} held-out "
             f"(shrinkage predicts ${shrunk:,.0f}).")
    emit(log, "end", S)
    return {"situations": n, "risk_changed_choice": changed, "dominated": dominated, "worth_waiting": worth,
            "mean_vpi_usd": float(np.mean(vpi)) if vpi else None, "wait_cost_usd": wait_cost,
            "optimizers_curse": curse}


# --------------------------------------------------------------------------- Week 4
def stage_w04_evalfn(ctx, log) -> Dict:
    """Learn the evaluation function for depth-limited game search: a linear function of
    state features fitted (least squares) to the exact expectimax values of every state the
    planner solved in the Week-12 situations.  Then compare depth-limited expectiminimax with
    the hand-written and the learned evaluation against the exact optimal action."""
    from ..w04_games.games import (FLIGHT_FEATURES, FlightGame, expectiminimax, flight_eval_fn,
                                   flight_features, learned_flight_eval_fn)
    S = "w04_evalfn"
    models = [d.model for d in ctx["decisions"] if d.model is not None]
    split = max(1, int(0.7 * len(models)))
    train_m, test_m = models[:split], models[split:] or models[-1:]
    depths = (2, 4, 6)
    emit(log, "start", S, total=len(models) + len(depths))
    X, y, k = [], [], 0
    for m in train_m:
        for s, (v, _) in list(m._memo.items()):
            if not s.terminal and np.isfinite(v):
                X.append(flight_features(m, s))
                y.append(v)
        k += 1
        emit(log, "step", S, done=k, total=len(models) + len(depths), item="fit")
    X, y = np.array(X), np.array(y)
    w, *_ = np.linalg.lstsq(X, y, rcond=None)

    def r2(models_, ev_kind):
        pred, true = [], []
        for m in models_:
            for s, (v, _) in list(m._memo.items()):
                if s.terminal or not np.isfinite(v):
                    continue
                f = flight_features(m, s)
                pred.append(float(np.dot(w, f)) if ev_kind == "learned" else f[3])
                true.append(v)
        pred, true = np.array(pred), np.array(true)
        return 1 - ((true - pred) ** 2).sum() / max(((true - true.mean()) ** 2).sum(), 1e-12), len(true)

    r2_l, n_states = r2(test_m, "learned")
    r2_h, _ = r2(test_m, "hand")
    emit(log, "step", S, done=len(models), total=len(models) + len(depths), item="evaluate")
    rows = []
    for j, d in enumerate(depths):
        for name in ("hand-written (divert now)", "learned"):
            agree = nodes = n = 0
            for m in test_m:
                for p, root in m.initial_states():
                    if p < 0.05:
                        continue
                    ev = learned_flight_eval_fn(m, w) if name == "learned" else flight_eval_fn(m)
                    stats = {}
                    _, a = expectiminimax(FlightGame(m), ("AGENT", root), depth_limit=d, eval_fn=ev, stats=stats)
                    agree += a == m.best_action(root)
                    nodes += stats["nodes"]
                    n += 1
            rows.append({"evaluation": name, "depth": d, "agrees with exact %": round(100 * agree / max(n, 1), 1),
                         "mean nodes": round(nodes / max(n, 1), 0)})
        emit(log, "step", S, done=len(models) + j + 1, total=len(models) + len(depths), item=f"depth {d}")
    chart(log, S, "Depth-limited expectiminimax: same action as the exact solution?",
          [{"evaluation": r["evaluation"], "depth": r["depth"], "agreement %": r["agrees with exact %"]} for r in rows],
          "depth", "agreement %", series="evaluation", x_title="search depth (plies)",
          y_title="% of states with the optimal action", fmt=".1f")
    table(log, S, "Learned weights", [{"feature": f, "weight": round(float(x), 5)} for f, x in zip(FLIGHT_FEATURES, w)])
    table(log, S, "Evaluation functions on unseen situations", rows,
          f"R^2 against exact values on {n_states:,} held-out states: learned {r2_l:.3f}, hand-written {r2_h:.3f}.")
    by_depth = {d: {r["evaluation"]: r["agrees with exact %"] for r in rows if r["depth"] == d} for d in depths}
    adopted = all(v["learned"] >= v["hand-written (divert now)"] for v in by_depth.values())
    headline(log, S, f"Fitted on {len(y):,} solved states. On unseen situations the learned evaluation explains "
             f"R^2 = {r2_l:.3f} of the exact values (hand-written: {r2_h:.3f}). Optimal action chosen (learned vs "
             f"hand-written): " + ", ".join(f"depth {d}: {v['learned']}% vs {v['hand-written (divert now)']}%"
                                            for d, v in by_depth.items())
             + (". Adopted by the agent." if adopted else ". Better values did not give better shallow-search "
                "decisions, so the agent keeps the hand-written evaluation."))
    emit(log, "end", S)
    return {"features": FLIGHT_FEATURES, "weights": [float(x) for x in w], "adopted": adopted,
            "train_states": int(len(y)),
            "r2_learned": float(r2_l), "r2_hand": float(r2_h), "agreement": rows}
