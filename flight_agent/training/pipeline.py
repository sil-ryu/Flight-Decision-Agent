"""One training pipeline for the whole course (AI Principles, weeks 1-12).

    python -m flight_agent train            # watch it: streamlit run training_dashboard.py

Everything is fitted, built or verified on the training months (before config.TRAIN_END);
the only stages that touch Feb-Mar are labelled "held-out" and they never feed back into
a fitted parameter.  Stages run in dependency order:

  week  stage            kind      what happens
  -     data             build     load the cached METAR / TAF / PIREP / airport store
  W2    w02_routes       build     all-pairs A* route table; BFS/DFS/IDS/UCS/greedy/A* compared;
                         verify    heuristic admissible + consistent for every origin/goal;
                         learn     how often PIREP hazards penalise each airway leg
  W6    w06_rules        verify    rule book compiled over all 256 percept cases; forward chaining,
                                   resolution and truth tables must agree; safety theorems proved
  W9    w09_index        build     GraphRAG index: knowledge-graph snapshots every 18 h, ontology,
                                   retractions, communities, community reports
  W7    w07_alternates   build     SuitableAlternate(x) for every airport at every snapshot;
                         verify    forward chaining = backward chaining; learn alternate availability
  W11   hmm_*            learn     transitions, TAF sensor model, semi-Markov hazards, TAF weight
  W10   bn               learn     Bayes-net CPTs from ~27k hourly observations
  W10   w10_checks       evaluate  held-out log-likelihood vs an edgeless model; sampling accuracy
  W11   w11_freezing     learn     how long freezing precipitation (an approach ban) lasts, by spell age
  W11   w11_blm_hazard   learn     how long below-minimums weather lasts given the conditions now
                                   (covariate hazard; adopted only if it beats the age-only table)
  W12   w12_calibration  learn     recalibrate P(land | hold) on training replays (parallel workers)
  W11   w11_filters      learn     Kalman noise (q, r) by one-step prediction error; particle-filter
                                   accuracy vs number of particles
  W3    tuning           learn     learning agent's thresholds by five local-search algorithms
  W1    w01_tournament   evaluate  five agent programs scored by the performance measure on
                                   held-out training scenarios
  W12   w12_decisions    evaluate  risk attitude, dominance, VPI vs cost of waiting, optimizer's
                                   curse of the tuning stage (+ Bayesian shrinkage)
  W4    w04_evalfn       learn     evaluation function for depth-limited game search, fitted to
                                   exact expectimax values; compared with the hand-written one
  W11   validation       evaluate  held-out: forecast log-loss on the test months
  -     save             build     models + course_artifacts.json (only if every stage succeeded)

Every stage reports through a ProgressLog (JSON lines in reports/training/) that the
training dashboard shows live.
"""
from __future__ import annotations

import json
import pickle
import time
import traceback
from dataclasses import asdict
from typing import Optional

from .. import config as C
from ..progress import ProgressLog, emit

RUN_DIR = C.REPORTS / "training"

# (key, label, week, kind, seconds measured on a full run - used only to weight the overall progress bar)
STAGES = [
    ("data", "Load data store", "-", "build", 1),
    ("w02_routes", "Airway graph, all-pairs A* routes, heuristic checks", "W2", "build + verify", 14),
    ("w06_rules", "Rule book over all 256 percept cases + safety theorems", "W6", "verify", 4),
    ("w09_index", "Knowledge graph + GraphRAG index", "W9", "build", 14),
    ("w07_alternates", "FOL alternate KB at every snapshot", "W7", "build + verify", 69),
    ("hmm_transitions", "HMM: transition model", "W11", "learn", 1),
    ("hmm_taf", "HMM: TAF sensor model", "W11", "learn", 16),
    ("hmm_durations", "HMM: semi-Markov durations", "W11", "learn", 1),
    ("hmm_calibration", "HMM: TAF weight calibration", "W11", "learn", 184),
    ("bn", "Bayes net CPTs", "W10", "learn", 76),
    ("w10_checks", "Bayes net held-out fit + sampling accuracy", "W10", "evaluate", 50),
    ("w11_freezing", "Freezing-precipitation persistence (approach-ban duration)", "W11", "learn", 1),
    ("w11_blm_hazard", "Below-minimums hazard with covariates (time until landable)", "W11", "learn", 45),
    ("w11_filters", "Kalman noise + particle-filter accuracy", "W11", "learn", 5),
    ("w12_calibration", "Recalibrate P(land | hold) on training replays", "W12", "learn", 300),
    ("tuning", "Learning agent: five local-search algorithms", "W3", "learn", 45),
    ("w01_tournament", "Agent tournament (five agent programs)", "W1", "evaluate", 54),
    ("w12_decisions", "Decision analysis + optimizer's curse", "W12", "evaluate", 34),
    ("w04_evalfn", "Learned evaluation function for game search", "W4", "learn", 2),
    ("validation", "Held-out forecast check (test months)", "W11", "evaluate", 18),
    ("save", "Save models and artifacts", "-", "build", 1),
]


def run_training(rebuild_data: bool = False, tune: bool = True, n_train: int = 80, n_heldout: int = 60,
                 n_decisions: int = 40, n_validation: int = 150, seed: int = 7, workers: int = 1,
                 calibrate: bool = True, calibration_n: int = 2000,
                 log: Optional[ProgressLog] = None, echo=print) -> dict:
    from . import course_stages as W
    from .artifacts import save_artifacts

    log = log or ProgressLog(RUN_DIR)
    stages = [s for s in STAGES if (tune or s[0] not in ("tuning", "w01_tournament", "w12_decisions", "w04_evalfn"))
              and (calibrate or s[0] != "w12_calibration")]

    def say(msg, stage=None):
        log("log", stage, msg=msg)
        if echo:
            echo(msg)

    log("run_start", None,
        stages=[{"key": k, "label": l, "week": wk, "kind": kd, "weight": w} for k, l, wk, kd, w in stages],
        config={"train_end": C.TRAIN_END, "test_end": C.TEST_END, "train_start": C.TRAIN_START,
                "model_dir": str(C.MODEL_DIR), "rebuild_data": rebuild_data, "tune": tune, "n_train": n_train,
                "n_heldout": n_heldout, "n_decisions": n_decisions, "n_validation": n_validation, "seed": seed,
                "workers": workers, "calibrate": calibrate, "calibration_n": calibration_n})
    stage = None
    art: dict = {"run": log.run_id, "train_end": C.TRAIN_END, "test_end": C.TEST_END, "train_start": C.TRAIN_START}
    C.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    try:
        from ..agent import FlightDecisionAgent
        from ..data.store import WeatherStore
        from ..evaluation.backtest import duration_model_check, make_scenarios, tune_thresholds
        from ..w10_bayes.flight_bn import ApproachBN
        from ..w11_temporal.flight_hmm import WeatherHMM

        stage = "data"
        emit(log, "start", stage, total=1)
        store = WeatherStore.load(rebuild=rebuild_data)
        n_taf = sum(len(v) for v in store.tafs.values())
        emit(log, "step", stage, done=1, total=1)
        emit(log, "metric", stage, name="data_summary", metars=len(store.metar), tafs=n_taf,
             pireps=len(store.pireps), stations=len(C.STATIONS))
        W.headline(log, stage, f"{len(store.metar):,} METARs, {n_taf:,} TAFs, {len(store.pireps):,} PIREPs, "
                               f"{len(C.STATIONS)} airports; training months end {C.TRAIN_END}.")
        emit(log, "end", stage)
        ctx = {"store": store, "cfg": C.AgentConfig(), "n_decisions": n_decisions, "workers": workers,
               "calibration_n": calibration_n}

        for stage, fn in (("w02_routes", W.stage_w02_routes), ("w06_rules", W.stage_w06_rules),
                          ("w09_index", W.stage_w09_index), ("w07_alternates", W.stage_w07_alternates)):
            art[stage] = fn(ctx, log)
            say(f"{stage} done", stage)
        ctx.pop("snapshots", None)

        stage = "hmm"
        t = time.time()
        hmm = WeatherHMM.fit(store, progress=log)
        ctx["hmm"] = hmm
        art["w11_hmm"] = {"temper": hmm.temper_by_model, "hazard": hmm.hazard.round(4).tolist(),
                          "pooling": getattr(hmm, "pooling", None)}
        say(f"HMM fitted in {time.time() - t:.0f} s; TAF weight {hmm.temper_by_model}", "hmm_calibration")

        stage = "bn"
        emit(log, "start", stage, total=len(C.STATIONS) + 1)
        rows = ApproachBN.collect_rows(store, None, C.TRAIN_END, progress=log, stage=stage,
                                       total=len(C.STATIONS) + 1)
        bn = ApproachBN.from_rows(rows, progress=log)
        ctx.update(bn=bn, bn_rows=rows)
        say(f"Bayes net: {bn.n_rows:,} training rows", stage)

        stage = "w10_checks"
        art[stage] = W.stage_w10_checks(ctx, log)
        stage = "w11_freezing"
        art["w11_freezing"] = W.stage_w11_freezing(ctx, log)
        stage = "w11_blm_hazard"
        art["w11_blm_hazard"] = W.stage_w11_blm_hazard(ctx, log)
        stage = "w11_filters"
        art["w11_kalman"] = W.stage_w11_filters(ctx, log)
        if calibrate:
            stage = "w12_calibration"
            art["w12_calibration"] = W.stage_w12_calibration(ctx, log)

        agent = FlightDecisionAgent(store, hmm=hmm, bn=bn, blm_hazard=ctx["blm_hazard"])
        agent.freezing = ctx["freezing"]
        from ..w12_decisions.calibration import HoldCalibration
        agent.learned_hold_calibration = HoldCalibration.from_artifact(art.get("w12_calibration"))
        agent.hold_calibration = agent.learned_hold_calibration if C.APPLY_HOLD_CALIBRATION else HoldCalibration()
        ctx["agent"] = agent
        if tune:
            stage = "tuning"
            train = make_scenarios(store, n_train, store.period[0], C.TRAIN_END, seed)
            taken = {(s.dest, s.start.floor("h")) for s in train}
            pool = make_scenarios(store, 3 * n_heldout, store.period[0], C.TRAIN_END, seed + 100)
            heldout = [s for s in pool if (s.dest, s.start.floor("h")) not in taken][:n_heldout]
            ctx.update(train=train, heldout=heldout)
            say(f"tuning on {len(train)} training scenarios ({len(heldout)} more held out for evaluation)", stage)
            res = tune_thresholds(store, agent, train, seed, progress=log)
            ctx.update(tuning=res, tuned_params=res["params"])
            art["tuning"] = {"best_algorithm": res["best_algorithm"], "params": asdict(res["params"]),
                             "table": res["table"], "distinct_policies": res["distinct_policies_evaluated"]}
            say(f"tuning: best {res['best_algorithm']} -> {res['params'].as_tuple()}", stage)

            for stage, fn, key in (("w01_tournament", W.stage_w01_tournament, "w01_tournament"),
                                   ("w12_decisions", W.stage_w12_decisions, "w12_decisions"),
                                   ("w04_evalfn", W.stage_w04_evalfn, "w04_eval_fn")):
                art[key] = fn(ctx, log)
                say(f"{stage} done", stage)

        stage = "validation"
        emit(log, "start", stage, total=n_validation)
        check = duration_model_check(store, hmm, n=n_validation, progress=log, stage=stage)
        emit(log, "metric", stage, name="validation", overall=check["overall"], by_age=check["by_age"],
             points=check["points"])
        emit(log, "end", stage)
        art["validation"] = check["overall"]
        say(f"validation log-loss: {check['overall']}", stage)

        stage = "save"
        emit(log, "start", stage, total=3)
        hmm.save()
        ctx["blm_hazard"].save()
        with open(C.MODEL_DIR / "approach_bn.pkl", "wb") as fh:
            pickle.dump(bn, fh)
        emit(log, "step", stage, done=1, total=3, item="models")
        if tune:
            (C.MODEL_DIR / "tuned_thresholds.json").write_text(json.dumps(art["tuning"]["params"], indent=2))
        save_artifacts(art)
        emit(log, "step", stage, done=2, total=3, item="course_artifacts.json")
        (RUN_DIR / f"{log.run_id}_summary.json").write_text(json.dumps(
            {k: v for k, v in art.items() if k not in ("w02_routes", "w06_rules")}, indent=2, default=str))
        emit(log, "step", stage, done=3, total=3, item="summary")
        emit(log, "end", stage)
        log("run_end", None, status="done")
        say("training finished; models and course artifacts saved to " + str(C.MODEL_DIR))
        return art
    except BaseException as exc:          # also KeyboardInterrupt: the dashboard must see the end
        log("run_end", stage, status="failed", error=f"{type(exc).__name__}: {exc}",
            traceback=traceback.format_exc()[-3000:])
        raise
    finally:
        log.close()
