"""Command-line interface.

  python -m flight_agent build                       # (re)build data cache, HMM and BN
  python -m flight_agent train                       # retrain all models with live progress
                                                     #   (watch: streamlit run training_dashboard.py)
  python -m flight_agent decide --dest KBOS --time "2026-01-25 21:50" --fuel 60 --full --brief
  python -m flight_agent backtest --n-test 120 --n-train 100
  python -m flight_agent llm-check                   # test the JEV API key from .env
  python -m flight_agent course-map                  # which module covers which week
"""
from __future__ import annotations

import argparse
import os
import json
import sys

COURSE_MAP = [
    ("W1  Intelligent agents", "w01_agents/", "PEAS, environment properties, reflex -> model -> goal -> utility -> learning agents; replay environment + performance measure"),
    ("W2  Search", "w02_search/", "BFS, DFS, IDS, UCS, greedy, A* (admissible + consistent h) for the diversion route"),
    ("W3  Beyond classical search", "w03_beyond/", "hill climbing, simulated annealing, local beam, GA (policy tuning); AND-OR contingency plans; belief states; LRTA*; MCTS"),
    ("W4  Adversarial search", "w04_games/ + planning/", "minimax, alpha-beta, cutoff + eval fn, iterative deepening, expectiminimax vs nature"),
    ("W6  Propositional logic", "w06_logic/", "KB of flight rules, TT-entails, CNF, resolution, forward/backward chaining; safety shield"),
    ("W7  First-order logic", "w07_fol/", "unification, FOL forward/backward chaining, resolution; suitable-alternate KB"),
    ("W9  Knowledge representation + RAG", "w09_knowledge/ + llm/", "knowledge graph, ontology, provenance, default reasoning (TAF TEMPO/AMD), local & global GraphRAG, cited briefing + JEV decision-model second opinion"),
    ("W10 Bayesian networks", "w10_bayes/", "CPTs learned from data, noisy-OR, enumeration, variable elimination, rejection/likelihood weighting/Gibbs; fuzzy & Dempster-Shafer"),
    ("W11 Reasoning over time", "w11_temporal/", "HMM filtering, prediction, smoothing, Viterbi, TAF as sensor; semi-Markov durations (state augmentation); Kalman filter with fault gate; particle filter"),
    ("W12 Simple decisions", "w12_decisions/", "expected utility, MEU, risk attitude & certainty equivalent, dominance, multi-attribute utility, decision network, VPI, sensitivity, optimizer's curse"),
]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="flight_agent", description="Wait-or-reroute flight decision agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--rebuild", action="store_true")
    tr = sub.add_parser("train", help="course-wide training pipeline (W1-W12) with progress log")
    tr.add_argument("--rebuild-data", action="store_true", help="re-parse the raw data first")
    tr.add_argument("--no-tune", action="store_true", help="skip the local-search tuning stage")
    tr.add_argument("--n-train", type=int, default=80, help="training scenarios for tuning")
    tr.add_argument("--n-heldout", type=int, default=60, help="held-out training scenarios (W1 tournament)")
    tr.add_argument("--n-decisions", type=int, default=40, help="decision situations analysed (W12, W4)")
    tr.add_argument("--n-validation", type=int, default=150, help="test-month points for validation")
    tr.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 1)),
                    help="parallel processes for the calibration replays (HPC: set by Slurm)")
    tr.add_argument("--no-calibrate", action="store_true", help="skip the W12 hold calibration stage")
    tr.add_argument("--calibration-n", type=int, default=2000, help="training scenarios for the calibration")
    d = sub.add_parser("decide")
    d.add_argument("--dest", default="KBOS")
    d.add_argument("--time", required=True, help="UTC, e.g. '2026-01-25 21:50'")
    d.add_argument("--fuel", type=int, default=60, help="discretionary holding fuel (min)")
    d.add_argument("--alt-fuel", type=int, default=45, help="planned fuel to alternate (min)")
    d.add_argument("--eta", type=int, default=0, help="minutes until the approach fix")
    d.add_argument("--full", action="store_true", help="run every teaching cross-check")
    d.add_argument("--brief", action="store_true", help="write the cited briefing (+ JEV second opinion if a key is set)")
    d.add_argument("--json", action="store_true")
    bt = sub.add_parser("backtest")
    bt.add_argument("--n-test", type=int, default=120)
    bt.add_argument("--n-train", type=int, default=100)
    sub.add_parser("llm-check")
    ev = sub.add_parser("evaluate", help="decision-grade evaluation of reports/backtest_episodes.csv")
    ev.add_argument("--note", default="", help="what is being evaluated (recorded in the test-set log)")
    sub.add_parser("course-map")
    args = ap.parse_args(argv)

    if args.cmd == "course-map":
        for week, path, what in COURSE_MAP:
            print(f"{week:38s} flight_agent/{path:24s} {what}")
        return 0
    if args.cmd == "evaluate":
        from .evaluation.harness import main as evaluate_main
        evaluate_main(["--note", args.note])
        return 0
    if args.cmd == "llm-check":
        from .llm.jev_client import JevClient, LLMError
        c = JevClient()
        if not c.enabled:
            print("JEV not configured: put your TypeSafe key in .env as JEV_API_KEY=...")
            return 1
        try:
            print(f"JEV OK ({c.cfg.base_url}, model {c.cfg.model}):", c.ping())
            return 0
        except LLMError as exc:
            print("JEV error:", exc)
            return 1

    if args.cmd == "train":
        from .training.pipeline import run_training
        run_training(rebuild_data=args.rebuild_data, tune=not args.no_tune, n_train=args.n_train,
                     n_heldout=args.n_heldout, n_decisions=args.n_decisions, n_validation=args.n_validation,
                     workers=args.workers, calibrate=not args.no_calibrate, calibration_n=args.calibration_n)
        return 0

    from .data.store import WeatherStore
    if args.cmd == "build":
        from .w10_bayes.flight_bn import ApproachBN
        from .w11_temporal.flight_hmm import WeatherHMM
        store = WeatherStore.load(rebuild=args.rebuild)
        hmm = WeatherHMM.load_or_fit(store, rebuild=args.rebuild)
        bn = ApproachBN.load_or_fit(store, rebuild=args.rebuild)
        print(f"store: {len(store.metar)} METARs, {sum(len(v) for v in store.tafs.values())} TAFs, "
              f"{len(store.pireps)} PIREPs; HMM temper={hmm.temper}; BN rows={bn.n_rows}")
        return 0

    from .agent import FlightDecisionAgent, FlightSituation
    agent = FlightDecisionAgent(WeatherStore.load())
    if args.cmd == "decide":
        sit = FlightSituation(args.dest, args.time, holding_fuel_min=args.fuel,
                              alternate_fuel_min=args.alt_fuel, eta_min=args.eta)
        dec = agent.decide(sit, full=args.full, briefing=args.brief)
        if args.json:
            print(json.dumps({"action": dec.action, "label": dec.label, "alternate": dec.alternate,
                              "q_values": dec.q_values, "details": dec.details,
                              "briefing": dec.briefing}, indent=2, default=str))
            return 0
        print_decision(dec)
        return 0
    if args.cmd == "backtest":
        from .evaluation.backtest import run_backtest
        rep = run_backtest(agent.store, agent, args.n_test, args.n_train)
        print("\nreport written to reports/backtest_report.md")
        return 0
    return 1


def print_decision(dec):
    d = dec.details
    print("=" * 78)
    print(f"DECISION: {dec.summary()}")
    print("=" * 78)
    p = d["percepts"]
    print(f"METAR : {p['metar']}\nTAF@ETA: {p['taf_at_eta']}   PIREPs nearby: {p['pireps_nearby']}")
    print(f"Rules : permitted={d['rules']['permitted']}  must_divert={d['rules']['must_divert']}  "
          f"alternate_required={d['rules']['alternate_required']}")
    print(f"FOL   : suitable alternates={d['alternates']['suitable']}")
    r = d["route"]
    print(f"A*    : {' -> '.join(r['path'])}  {r['flight_minutes']} min, P(alternate usable)={r['p_alternate_usable']}")
    f = d["forecast"]
    print(f"HMM   : viterbi={'-'.join(f['viterbi'][:13])}")
    print(f"BN    : P(missed at ETA)={d['bayes_net']['p_missed_at_eta']:.3f}  evidence={d['bayes_net']['evidence_now']}")
    print("Outcomes per first action (then optimal):")
    for a, o in d["decision_model"]["outcomes"].items():
        print(f"   {a:9s} {o}")
    print("Policy (contingency tree):")
    for line in d["decision_model"]["policy_tree"][:12]:
        print("   " + line)
    w = d["week12"]
    dn = w["decision_network"]
    print(f"W12   : risk-neutral choice={w['risk_neutral_choice']}  non-dominated={w['non_dominated']}  "
          f"one-shot DN={dn['best']}  VPI(category in 30 min)=${dn['vpi_cat_later_usd']:,.0f}")
    if "sensitivity_diversion_cost" in w:
        print(f"        sensitivity: {w['sensitivity_diversion_cost']}")
    if "cross_checks" in d:
        cc = d["cross_checks"]
        print(f"W3/W4 : minimax+alpha-beta={cc['minimax_alphabeta']['action']}  MCTS={cc['mcts']['action']}  "
              f"expectimax={cc['expectimax_action_for_that_state']}")
        print("AND-OR guaranteed-safe plan:")
        for line in cc["and_or_plan"][:10]:
            print("   " + line)
        print(f"W10   : inference comparison {json.dumps({k: round(v, 4) for k, v in d['inference_comparison'].items()})}")
        print(f"W9    : {d['global_graphrag']}")
    if dec.briefing:
        print("-" * 78)
        print(f"BRIEFING ({dec.briefing['generator']}):\n{dec.briefing['text']}")
        print(f"citation check: {dec.briefing['check']}")
    print(f"timings: { {k: round(v, 2) for k, v in dec.timings.items()} }")


if __name__ == "__main__":
    sys.exit(main())
