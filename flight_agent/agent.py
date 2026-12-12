"""The Flight Decision Agent: WAIT (hold) or REROUTE (divert) under uncertain weather.

A utility-based agent (Week 1) whose program runs this pipeline every decision epoch:

  percepts  -> knowledge graph with provenance + ontology + default reasoning   (Week 9)
            -> rule book: which actions are permitted (approach ban, fuel)      (Week 6)
            -> first-order KB: which airports are suitable alternates            (Week 7)
            -> A* over the airway graph to the best alternate                    (Week 2)
            -> HMM filtering/smoothing: destination category over time           (Week 11)
            -> Bayesian network: P(missed approach | category, hazards)          (Week 10)
            -> expectimax over HOLD/APPROACH/DIVERT vs nature, risk-averse MEU   (Weeks 4, 12)
            -> cross-checks: minimax+alpha-beta, MCTS, AND-OR contingency plan   (Weeks 3, 4)
            -> value of information, dominance, sensitivity, decision network    (Week 12)
            -> grounded, cited briefing + JEV second opinion from the evidence    (Week 9)
"""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, field, replace
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import config as C
from . import world as W
from .data.store import WeatherStore
from .planning.flight_model import (ACTIONS, APPROACH, DIVERT, EMERGENCY, HOLD, LANDED,
                                    FlightDecisionModel, FState)
from .w02_search.airspace import Airspace, compare_algorithms, plan_diversion
from .w03_beyond.and_or import FlightContingencyProblem, and_or_search, plan_to_lines
from .w03_beyond.belief import category_belief_after_holding
from .w03_beyond.mcts import greedy_rollout_policy, uct_search
from .w04_games.games import (FLIGHT_MINIMAX_DEPTH, FLIGHT_MINIMAX_EPS, FlightGame,
                             alphabeta_search, flight_eval_fn, learned_flight_eval_fn)
from .w06_logic.flight_rules import FlightRulebook
from .w07_fol.alternates import find_alternates
from .w09_knowledge.builder import build_snapshot, hazards_by_airport
from .w09_knowledge.graphrag import Evidence, global_answer, global_reports, grounded_briefing, local_retrieve
from .w10_bayes.bayesnet import (elimination_ask, enumeration_ask, gibbs_ask, likelihood_weighting,
                                 rejection_sampling)
from .w10_bayes.flight_bn import ApproachBN, evidence_from_observation
from .w10_bayes.fuzzy import marginal_conditions
from .w11_temporal.flight_hmm import WeatherHMM
from .w11_temporal.kalman import visibility_trend
from .w11_temporal.particle import particle_filter
from .w12_decisions.calibration import HoldCalibration, recalibrated_value
from .w12_decisions.decision_network import sensitivity_threshold
from .w12_decisions.flight_dn import analyse_flight_dn, build_flight_dn
from .w12_decisions.update_value import (analyse_update, minutes_to_routine, report_gaps, routine_minutes,
                                         wait_distribution)
from .w12_decisions.utility import exponential, prune_dominated, risk_neutral

ACTION_LABEL = {APPROACH: "PROCEED - fly the approach now", HOLD: "WAIT - hold 15 min and re-evaluate",
                DIVERT: "REROUTE - divert to the alternate"}


@dataclass
class FlightSituation:
    dest: str
    time: pd.Timestamp                 # decision time (aircraft at / near the approach fix)
    holding_fuel_min: int = 60         # discretionary fuel beyond alternate fuel + final reserve
    alternate_fuel_min: int = 45       # planned fuel to the alternate (sets diversion range)
    eta_min: int = 0                   # minutes until reaching the approach fix
    required_runway_ft: int = 6000
    missed_so_far: int = 0
    flight_id: str = "DEMO101"
    last_miss_report: Optional[pd.Timestamp] = None   # time of the report under which the last approach was missed

    def __post_init__(self):
        self.time = pd.Timestamp(self.time)


@dataclass
class Decision:
    action: str
    label: str
    alternate: Optional[str]
    q_values: Dict[str, float]
    certainty_equivalent_cost: Dict[str, float]
    permitted: Dict[str, bool]
    details: Dict = field(default_factory=dict)
    briefing: Optional[Dict] = None
    timings: Dict[str, float] = field(default_factory=dict)
    model: Optional[object] = field(default=None, repr=False)     # solved FlightDecisionModel

    def summary(self) -> str:
        alt = f" ({self.alternate})" if self.action == DIVERT and self.alternate else ""
        ce = ", ".join(f"{a}: ${v:,.0f}" for a, v in sorted(self.certainty_equivalent_cost.items(),
                                                              key=lambda kv: kv[1]))
        return f"{self.label}{alt}\n  certainty-equivalent cost -> {ce}"


class FlightDecisionAgent:
    """Utility-based agent.  `full=True` also runs every teaching cross-check and the briefing."""

    def __init__(self, store: Optional[WeatherStore] = None, cfg: Optional[C.AgentConfig] = None,
                 hmm: Optional[WeatherHMM] = None, bn: Optional[ApproachBN] = None,
                 durations: str = "semi-markov", blm_hazard=None, tuned_policy: bool = True,
                 world: Optional[str] = None):
        self.store = store or WeatherStore.load()
        # strict: CAT I minimums and the freezing-precipitation ban, expert BN numbers below minimums.
        # realistic: the regulations' visibility-only minimums per airport, and landing chances below CAT I and in
        # freezing precipitation learned from real flights before TRAIN_END (flight_agent/world.py; W6, W10)
        self.world = world or W.name()
        self.real_rates = W.learned_table() if self.world == "realistic" else None
        self.durations = durations          # weather duration model: "semi-markov" or "markov"
        from .training.artifacts import load_artifacts
        self.artifacts = load_artifacts()   # results of the course training pipeline (may be empty)
        self.cfg = cfg or C.AgentConfig()
        # W3/W12: tuned risk tolerance and planning hold penalty (only for the default configuration)
        self.policy = None
        if cfg is None and tuned_policy and C.APPLY_POLICY_TUNING:
            from .evaluation.policy_tuning import load_policy
            pol = load_policy()
            if pol and pol.get("adopted"):
                self.policy = pol
                self.cfg = replace(self.cfg, costs=replace(self.cfg.costs, risk_tolerance=pol["risk_tolerance"],
                                                           hold_penalty_per_min=pol["hold_penalty_per_min"]))
        self.jev = None                     # optional JevClient override (tests); default reads .env
        from .w11_temporal.freezing import FreezingPersistence
        fz = self.artifacts.get("w11_freezing")
        self.freezing = FreezingPersistence.from_dict(fz) if fz else FreezingPersistence.fit(self.store)
        # W12: the learned map is kept for the ablation; it is applied only if switched on (config)
        self.learned_hold_calibration = HoldCalibration.from_artifact(self.artifacts.get("w12_calibration"))
        self.hold_calibration = self.learned_hold_calibration if C.APPLY_HOLD_CALIBRATION else HoldCalibration()
        self.hmm = hmm or WeatherHMM.load_or_fit(self.store)
        self.bn = bn or ApproachBN.load_or_fit(self.store)
        # W11: covariate hazard of the below-minimums state; replaces the age-only hazard if adopted
        self.blm_hazard = None
        if durations == "semi-markov":
            from .w11_temporal.hazard import BLMHazard
            self.blm_hazard = blm_hazard or BLMHazard.load_or_fit(self.store)
        self.use_covariate_hazard = bool(self.blm_hazard is not None and self.blm_hazard.adopted
                                         and C.APPLY_COVARIATE_HAZARD)
        self.rules = FlightRulebook()
        self._pmiss_cache: Dict = {}

    # ------------------------------------------------------------------ helpers
    def routine_minute(self, station: str) -> int:
        """Minute of the hour of the station's routine report, learned from training data only."""
        if not hasattr(self, "_routine"):
            self._routine = routine_minutes(self.store.metar, C.TRAIN_END)
        return self._routine.get(station, 51)

    def report_gaps(self) -> Dict:
        """Minutes between consecutive reports by category, from training data only (W12 update timing)."""
        if not hasattr(self, "_gaps"):
            self._gaps = report_gaps(self.store.metar, C.TRAIN_END)
        return self._gaps

    def _p_missed_table(self, evidence: Dict) -> np.ndarray:
        key = tuple(sorted(evidence.items()))
        if key not in self._pmiss_cache:
            self._pmiss_cache[key] = self.bn.p_missed_by_category(evidence)
        return self._pmiss_cache[key]

    def _alternate_risk(self, alt: str, as_of, arrival) -> float:
        """P(missed approach at the alternate on arrival) via HMM forecast + BN marginal."""
        steps = max(1, int(round((pd.Timestamp(arrival) - pd.Timestamp(as_of)).total_seconds() / 900)))
        fc = self.hmm.forecast(self.store, alt, as_of, horizon_steps=steps, history_h=3,
                               durations=self.durations)
        return float(fc.beliefs[-1] @ self._p_missed_table({}))

    # ------------------------------------------------------------------ main program
    def decide(self, sit: FlightSituation, full: bool = False, briefing: bool = False,
               model_override: Optional[Dict] = None, *, briefing_jev: bool = True) -> Decision:
        t0 = time.perf_counter()
        timings: Dict[str, float] = {}
        store, cfg = self.store, self.cfg
        arrival = sit.time + pd.Timedelta(minutes=sit.eta_min)
        eta_steps = int(round(sit.eta_min / cfg.hold_step_min))
        det: Dict = {"situation": {k: (str(v) if isinstance(v, pd.Timestamp) else v) for k, v in asdict(sit).items()}}

        # ---- percepts
        metar = store.latest_metar(sit.dest, sit.time)
        pireps = store.pireps_near(sit.dest, sit.time, cfg.pirep_radius_nm, cfg.pirep_window_h, cfg.pirep_max_alt_ft)
        taf = store.latest_taf(sit.dest, sit.time)
        taf_group = taf.prevailing(arrival) if taf else None
        taf_ws = bool(taf_group and ("WS0" in taf_group.raw or " WS" in taf_group.raw))
        det["percepts"] = {
            "metar": None if metar is None else metar["metar"],
            "metar_category": None if metar is None else C.CATEGORIES[int(metar["category"])],
            "below_minimums": None if metar is None else bool(metar["below_mins"]),
            "taf_at_eta": None if taf_group is None else taf_group.raw,
            "taf_category_at_eta": None if taf_group is None else C.CATEGORIES[taf_group.category],
            "pireps_nearby": int(len(pireps)),
        }

        # ---- Week 9: knowledge graph snapshot
        t = time.perf_counter()
        kg = build_snapshot(store, sit.time, horizon_h=6)
        hazards = hazards_by_airport(kg, arrival)
        det["knowledge_graph"] = {"stats": kg.stats(), "dest_forecast_at_eta": kg.forecast_at(sit.dest, arrival),
                                  "severe_hazards": {k: v for k, v in hazards.items() if v},
                                  "withdrawn_sources": kg.withdrawn}
        timings["knowledge_graph"] = time.perf_counter() - t

        # ---- Week 7: suitable alternates (FOL backward chaining)
        t = time.perf_counter()
        max_range = sit.alternate_fuel_min / 60 * cfg.cruise_speed_kt
        alt_arrival = arrival + pd.Timedelta(minutes=30)
        alts = find_alternates(store, sit.dest, sit.time, alt_arrival, hazards, sit.required_runway_ft,
                               max_range, check_fc=full)
        det["alternates"] = {"suitable": alts.suitable, "fc_agrees_with_bc": alts.fc_agrees,
                             "rejected": {f.station: alts.why_not(f.station) for f in alts.facts
                                          if f.station not in alts.suitable and f.station != sit.dest}}
        timings["fol_alternates"] = time.perf_counter() - t

        # ---- Week 2: A* diversion route (landing risk of each alternate from HMM + BN)
        t = time.perf_counter()
        airspace = Airspace({s: store.coords(s) for s in C.STATIONS}, cfg.cruise_speed_kt, cfg.max_leg_nm)
        region_pireps = store.pireps_near(sit.dest, sit.time, 250, cfg.pirep_window_h, 30_000)
        airspace.add_pirep_hazards(region_pireps)
        # no airport meets alternate minimums -> best available airport within range (flagged)
        candidates = alts.suitable or [s for s in C.STATIONS if s != sit.dest
                                       and store.distance_nm(sit.dest, s) <= max_range]
        alt_risk = {a: self._alternate_risk(a, sit.time, alt_arrival) for a in candidates}
        landing_risk_min = {a: 60.0 * r for a, r in alt_risk.items()}      # expected extra minutes
        route = plan_diversion(airspace, sit.dest, landing_risk_min) if candidates else None
        if route is None or route.alternate is None:
            nearest = min((s for s in C.STATIONS if s != sit.dest), key=lambda s: store.distance_nm(sit.dest, s))
            divert_minutes, p_alt, alt_name = airspace.minutes(sit.dest, nearest), 0.5, nearest
        else:
            divert_minutes, p_alt, alt_name = route.flight_minutes, 1 - alt_risk[route.alternate], route.alternate
        det["route"] = {"alternate": alt_name, "path": route.path if route else [],
                        "meets_alternate_minimums": bool(alts.suitable),
                        "flight_minutes": round(divert_minutes, 1), "p_alternate_usable": round(p_alt, 3),
                        "landing_risk": {a: round(r, 3) for a, r in alt_risk.items()},
                        "leg_hazards": {f"{a}-{b}": v for (a, b), v in airspace.leg_penalty_why.items()},
                        "expanded": route.expanded if route else 0}
        if full and candidates:
            det["route"]["algorithm_comparison"] = compare_algorithms(airspace, sit.dest, landing_risk_min)
        timings["search"] = time.perf_counter() - t

        # ---- Week 11: HMM forecast of the destination
        t = time.perf_counter()
        horizon = eta_steps + sit.holding_fuel_min // cfg.hold_step_min + 6
        hz = (self.blm_hazard.hazard_table(self.hmm.hazard_for(sit.dest), store, sit.dest, sit.time)
              if self.use_covariate_hazard else None)
        fc = self.hmm.forecast(store, sit.dest, sit.time, horizon_steps=horizon, durations=self.durations,
                               hazard=hz)
        det["forecast"] = {
            "p_meets_minimums_within_hold": fc.p_meets_minimums_within(sit.holding_fuel_min // cfg.hold_step_min),
            "durations": fc.durations,
            "current_category_age_min": round(fc.expected_dwell_min(0), 0),
            "times": [str(x) for x in fc.times],
            "beliefs": np.round(fc.beliefs, 4).tolist(),
            "prediction_without_taf": np.round(fc.prediction_only, 4).tolist(),
            "viterbi": [C.CATEGORIES[c] for c in fc.viterbi],
            "taf_categories": [None if c is None else C.CATEGORIES[c] for c in fc.taf_categories],
            "clearing_step": fc.expected_clearing_step(2),
            "temper": self.hmm.temper_by_model.get(fc.durations, self.hmm.temper),
        }
        if self.durations == "semi-markov":
            blm = C.CATEGORIES.index("BLM")
            det["forecast"]["blm_hazard"] = {
                "model": "covariates" if hz is not None else "age only",
                "p_ends_in_15_min_by_age": dict(zip(["<1 h", "1-2 h", "2-4 h", ">=4 h"],
                                                    np.round((hz if hz is not None else self.hmm.hazard_for(sit.dest))[blm], 3).tolist())),
                "age_only": dict(zip(["<1 h", "1-2 h", "2-4 h", ">=4 h"], np.round(self.hmm.hazard_for(sit.dest)[blm], 3).tolist())),
                "airport_model": self.hmm.use_station_models()}
            if hz is not None and self.blm_hazard.venn_abers:
                # W12 Venn-Abers: how sure is the hazard model that the weather lifts before the fuel runs out?
                from .w12_decisions.venn_abers import break_even_hold_probability, flag
                dwell = int(fc.expected_dwell_min(0, blm) // cfg.hold_step_min)
                lw = self.blm_hazard.landable_within(store, sit.dest, sit.time, dwell,
                                                     sit.holding_fuel_min // cfg.hold_step_min)
                p_star = break_even_hold_probability(lw["within_min"], cfg.costs, divert_minutes)
                lw.update(break_even_p=round(p_star, 4),
                          low_confidence=bool("interval" in lw and flag(tuple(lw["interval"]), p_star)))
                det["forecast"]["blm_hazard"]["landable_before_fuel_runs_out"] = lw
        timings["hmm"] = time.perf_counter() - t

        # ---- Week 10: Bayesian network approach risk
        t = time.perf_counter()
        headings = store.airports.loc[sit.dest, "rwy_headings"]
        ev_now = evidence_from_observation(metar, pireps, headings, taf_ws)
        pm_now = self._p_missed_table(ev_now)
        pm_later = self._p_missed_table({})
        steps_total = horizon + 1
        # current hazard evidence (precip, crosswind, PIREPs) is trusted for one hour
        p_land = np.array([1 - (pm_now if k * cfg.hold_step_min <= 60 else pm_later)
                           for k in range(eta_steps, steps_total)])
        blm, lifr = C.CATEGORIES.index("BLM"), C.CATEGORIES.index("LIFR")
        rr = self.real_rates
        if rr is not None:
            # W10 learned from real flights: below CAT I an approach succeeds as often as real flights landed there,
            # relative to ordinary weather at this airport, times the BN's chance in the lowest landable category
            p_land[:, blm] = p_land[:, lifr] * rr[(sit.dest, "BLM")]
        # Week 11: freezing precipitation lasts for a learned time (survival curve).  Strict world: the approach is
        # banned while it lasts.  Realistic world: while it lasts an approach succeeds as often as real flights
        # landed in freezing precipitation (relative to ordinary weather), and normally once it ends.
        fz_age = self.freezing.current_age_min(store, sit.dest, sit.time)
        if fz_age is not None:
            still = self.freezing.still_freezing(fz_age, steps_total)[eta_steps:]
            pm_thaw = self._p_missed_table({k: v for k, v in ev_now.items() if k != "Precip"})
            thaw = np.array([1 - (pm_thaw if k * cfg.hold_step_min <= 60 else pm_later)
                             for k in range(eta_steps, steps_total)])
            if rr is None:
                p_land = (1 - still)[:, None] * thaw
            else:
                fz = np.full(thaw.shape[1], rr[(sit.dest, "ok+FZ")])
                fz[blm] = rr[(sit.dest, "BLM+FZ")]
                normal = np.ones(thaw.shape[1]); normal[blm] = rr[(sit.dest, "BLM")]
                thaw[:, blm] = thaw[:, lifr]
                p_land = thaw * (still[:, None] * fz + (1 - still)[:, None] * normal)
            det["freezing_precip"] = {"spell_age_min": fz_age,
                                      "p_still_freezing": {f"{15 * k} min": round(float(still[k]), 3)
                                                           for k in (0, 1, 2, 4, 8) if k < len(still)}}
        # W10/W11 realistic world: a missed approach is evidence.  If no new report has come since the miss, the
        # airport was closed under the report that is still current, so an approach before the next routine report
        # is expected to fail too (the runway was below what aircraft could use, not unlucky).
        if (rr is not None and sit.last_miss_report is not None and metar is not None
                and pd.Timestamp(metar["time"]) <= pd.Timestamp(sit.last_miss_report)):
            to_next = minutes_to_routine(sit.time, self.routine_minute(sit.dest))
            closed = [i for i, k in enumerate(range(eta_steps, steps_total)) if k * cfg.hold_step_min < to_next]
            p_land[closed, :] = 0.0
            det["missed_approach_evidence"] = {"report_closed": str(sit.last_miss_report),
                                               "closed_for_min": round(to_next), "steps_zeroed": len(closed)}
        belief_eta = fc.beliefs[eta_steps]
        det["bayes_net"] = {"evidence_now": {k: (bool(v) if isinstance(v, (bool, np.bool_)) else v) for k, v in ev_now.items()},
                            "p_missed_by_category_now": np.round(pm_now, 4).tolist(),
                            "p_missed_by_category_later": np.round(pm_later, 4).tolist(),
                            "p_missed_at_eta": float(belief_eta @ pm_now),
                            "cause_posteriors": self.bn.explain(belief_eta, ev_now)}
        timings["bayes_net"] = time.perf_counter() - t

        # ---- Week 6: rule book (permitted actions)
        t = time.perf_counter()
        fc123 = False
        if taf is not None:
            for dt in (-60, 0, 60):
                g = taf.prevailing(arrival + pd.Timedelta(minutes=dt))
                if g is not None and (g.ceiling < C.RULE123_CEILING_FT or g.vis < C.RULE123_VIS_SM):
                    fc123 = True
        above_mins, fz_ban = W.rule_percepts(sit.dest, metar, self.world)
        percepts = {
            "ObsAboveMins": bool(above_mins),
            "FreezingRain": bool(fz_ban),
            "SevereIcing": bool(len(pireps) and (pireps["icing"].fillna(0) >= 3).any()),
            "Windshear": bool((len(pireps) and pireps["llws"].any()) or taf_ws),
            "HoldFuel": sit.holding_fuel_min >= cfg.hold_step_min,
            "MissedApproachFuel": sit.holding_fuel_min >= cfg.hold_step_min,
            "DivertFuel": sit.holding_fuel_min >= 0,
            "AltAvailable": bool(alts.suitable),
            "Forecast123": fc123,
        }
        verdict = self.rules.evaluate(percepts, verify=full)
        det["rules"] = {"percepts": percepts, "permitted": verdict.permitted, "derived": verdict.derived,
                        "trace": verdict.fc_trace, "must_divert": verdict.must_divert,
                        "alternate_required": verdict.alternate_required, "caution": verdict.caution}
        if full:
            det["rules"]["resolution_proofs"] = verdict.proofs
            det["rules"]["model_check"] = verdict.model_check
        timings["logic"] = time.perf_counter() - t

        # ---- Weeks 4 + 12: sequential decision model solved by expectimax
        t = time.perf_counter()
        costs = C.CostModel(**{**asdict(cfg.costs), **(model_override or {})})
        model = self._make_model(fc, eta_steps, p_land, sit, divert_minutes, p_alt, costs)
        q = model.root_q()
        # Week 12: recalibrated P(land at destination | hold now) - learned on training replays
        if HOLD in q and self.hold_calibration.applies(verdict.permitted.get(APPROACH, True)):
            dist_h = model.outcome_distribution(HOLD)
            p_raw = sum(p for p, s in dist_h if s.terminal == LANDED)
            p_cal = self.hold_calibration(p_raw)
            q[HOLD] = recalibrated_value(dist_h, model.utility, LANDED, p_cal)
            det["hold_calibration"] = {"method": self.hold_calibration.method,
                                       "p_land_if_hold_raw": round(p_raw, 4), "p_land_if_hold": round(p_cal, 4)}
        allowed = [a for a in q if verdict.permitted.get(a, True)]
        if not allowed:
            # nothing fully permitted (e.g. no airport meets alternate minimums): the approach
            # ban and severe-hazard rules stay HARD constraints; hold/divert become best-effort.
            allowed = [a for a in q if a != APPROACH or verdict.permitted[APPROACH]] or list(q)
            det["rules"]["best_effort"] = True
        best = max(allowed, key=lambda a: q[a])
        det["decision_model_allowed"] = allowed
        U = model.utility_fn
        ce_cost = {a: -U.inverse(v) for a, v in q.items()}
        outcome = {}
        for a in q:
            dist = model.outcome_distribution(a)
            outcome[a] = {
                "p_land_destination": round(sum(p for p, s in dist if s.terminal == LANDED), 4),
                "p_divert": round(sum(p for p, s in dist if s.terminal.startswith("DIVERT")), 4),
                "p_emergency": round(sum(p for p, s in dist if s.terminal == EMERGENCY), 6),
                "expected_cost": round(sum(p * model.cost(s) for p, s in dist), 0),
                "expected_delay_min": round(sum(p * model.attributes(s)["delay_min"] for p, s in dist), 1)}
        det["decision_model"] = {"q_values": q, "certainty_equivalent_cost": ce_cost, "outcomes": outcome,
                                 "policy_tree": model.policy_tree(), "utility": U.name,
                                 "solved_states": len(model._memo)}
        timings["expectimax"] = time.perf_counter() - t

        # ---- Week 12 analyses
        t = time.perf_counter()
        attrs = {a: {"expected_cost": o["expected_cost"], "p_emergency": o["p_emergency"],
                     "expected_delay_min": o["expected_delay_min"]} for a, o in outcome.items()}
        nondom, removed = prune_dominated(attrs, lower_is_better=["expected_cost", "p_emergency", "expected_delay_min"])
        neutral = self._make_model(fc, eta_steps, p_land, sit, divert_minutes, p_alt, costs, risk_neutral())
        qn = neutral.root_q()
        trans30 = model.category_transition(0) @ model.category_transition(1)
        dn = build_flight_dn(belief_eta, trans30, p_land[0], p_land[min(2, len(p_land) - 1)], p_alt,
                             divert_minutes, costs, U)
        dn_res = analyse_flight_dn(dn, U)
        # W12 information gathering: wait for the destination's next routine report, and its value
        last_cat = int(metar["category"]) if metar is not None else C.CATEGORIES.index("BLM")
        elapsed = (sit.time - metar["time"]).total_seconds() / 60 if metar is not None else 0.0
        q_wait = wait_distribution(self.report_gaps().get(last_cat, np.array([])), elapsed,
                                   minutes_to_routine(sit.time, self.routine_minute(sit.dest)), cfg.hold_step_min)
        trans_k, acc = [], np.eye(len(C.CATEGORIES))
        for k in range(len(q_wait)):
            acc = acc @ model.category_transition(k)
            trans_k.append(acc.copy())
        p_land_k = [p_land[min(k, len(p_land) - 1)] for k in range(1, len(q_wait) + 1)]
        upd = analyse_update(belief_eta, q_wait, trans_k, p_land[0], p_land_k, p_alt, divert_minutes, costs, U,
                             approach_allowed=bool(verdict.permitted.get(APPROACH, True)),
                             fuel_min=sit.holding_fuel_min, step_min=cfg.hold_step_min)
        det["week12"] = {
            "non_dominated": nondom, "dominated_by": removed,
            "risk_neutral_choice": max((a for a in qn if a in allowed), key=lambda a: qn[a]),
            "risk_neutral_expected_cost": {a: -v for a, v in qn.items()},
            "risk_premium": {a: round(ce_cost[a] - (-qn[a]), 0) for a in q},
            "decision_network": dn_res,
            "wait_for_update": upd,
        }
        if full:
            det["week12"]["sensitivity_diversion_cost"] = self._sensitivity(
                fc, eta_steps, p_land, sit, divert_minutes, p_alt, costs, allowed)
        timings["week12"] = time.perf_counter() - t

        if full:
            self._teaching_cross_checks(det, model, fc, metar, ev_now, belief_eta, sit, best)
        timings["total"] = time.perf_counter() - t0
        decision = Decision(best, ACTION_LABEL[best], alt_name, q, ce_cost,
                            verdict.permitted, det, None, timings, model)
        if briefing:
            decision.briefing = self._briefing(decision, kg, sit, arrival, alt_name, include_jev=briefing_jev)
        self._last_kg = kg
        return decision

    # ------------------------------------------------------------------ model construction
    def _make_model(self, fc, eta_steps, p_land, sit, divert_minutes, p_alt, costs, U=None):
        base = fc.base_transition if fc.base_transition is not None else self.hmm.chain(fc.durations)[0].T
        # (beyond the TAF window: the unconditioned chain, with the covariate hazard if one was used)
        trans = list(fc.transitions[eta_steps:]) + [base]
        cat_base = base if fc.n_dwell == 1 else fc.cat_transitions[-1]
        cat_trans = list(fc.cat_transitions[eta_steps:]) + [cat_base]
        return FlightDecisionModel(transitions=trans, p_land=p_land, initial_belief=fc.joint_beliefs[eta_steps],
                                   fuel0=int(sit.holding_fuel_min), divert_minutes=divert_minutes, p_alt=p_alt,
                                   costs=costs, utility_fn=U or exponential(costs.risk_tolerance),
                                   step_min=self.cfg.hold_step_min, missed0=sit.missed_so_far,
                                   n_dwell=fc.n_dwell, category_transitions=cat_trans)

    def _sensitivity(self, fc, eta_steps, p_land, sit, divert_minutes, p_alt, costs, allowed):
        """Diversion fixed cost at which the best non-divert action and DIVERT tie."""
        def q_of(action, x):
            m = self._make_model(fc, eta_steps, p_land, sit, divert_minutes, p_alt,
                                 C.CostModel(**{**asdict(costs), "diversion_fixed": x}))
            q = m.root_q()
            if action == "BEST_OTHER":
                return max(v for a, v in q.items() if a != DIVERT and a in allowed) if any(
                    a != DIVERT and a in allowed for a in q) else -math.inf
            return q[DIVERT]
        thr = sensitivity_threshold(lambda x: q_of("BEST_OTHER", x), lambda x: q_of(DIVERT, x), 1_000, 300_000, tol=250)
        return {"diversion_cost_threshold_usd": None if thr is None else round(thr, -2),
                "current_diversion_cost_usd": costs.diversion_fixed}

    def _eval_fn(self, model):
        """Week 4 cutoff evaluation: learned by the training pipeline if available, else hand-written."""
        learned = self.artifacts.get("w04_eval_fn", {})
        if learned.get("adopted") and learned.get("weights"):
            return learned_flight_eval_fn(model, learned["weights"])
        return flight_eval_fn(model)

    def _teaching_cross_checks(self, det, model, fc, metar, ev_now, belief_eta, sit, best):
        t = time.perf_counter()
        root_cat = int(np.argmax(belief_eta))
        root = model.likely_state(root_cat)
        # Week 4: robust plan (nature adversarial among plausible outcomes) with alpha-beta
        stats: Dict = {}
        game = FlightGame(model, adversarial=True, eps=FLIGHT_MINIMAX_EPS)
        v_mm, a_mm = alphabeta_search(game, ("AGENT", root), stats,
                                      cutoff=lambda s, d: d >= FLIGHT_MINIMAX_DEPTH,
                                      eval_fn=self._eval_fn(model))
        # Week 3/4: MCTS on the generative model
        mc = uct_search(model, root, iterations=1500, rollout_policy=greedy_rollout_policy(model))
        # Week 3: AND-OR guaranteed-safe contingency plan (prefer the optimal action first)
        prob = FlightContingencyProblem(model, root, preferred_first=model.best_action, eps=0.05)
        plan = and_or_search(prob, acyclic=True)
        # Week 3: sensorless belief-state growth while holding without new reports
        sets = category_belief_after_holding({root_cat}, model.category_transition(0), 4)
        det["cross_checks"] = {
            "most_likely_category_at_eta": C.CATEGORIES[root_cat],
            "expectimax_action_for_that_state": model.best_action(root),
            "minimax_alphabeta": {"action": a_mm, "value": v_mm, "nodes": stats.get("nodes"),
                                  "pruned": stats.get("pruned")},
            "mcts": mc,
            "and_or_plan": plan_to_lines(plan, describe=lambda s: s.describe())[:25],
            "belief_sets_while_holding": [[C.CATEGORIES[c] for c in sorted(b)] for b in sets],
        }
        # Week 10: inference-method comparison on P(Missed | evidence now, category belief)
        bn = self.bn.bn.replace_prior("Category", {c: float(p) for c, p in enumerate(belief_eta)})
        det["inference_comparison"] = {
            "enumeration": enumeration_ask("Missed", ev_now, bn)[True],
            "variable_elimination": elimination_ask("Missed", ev_now, bn)[True],
            "rejection_sampling": rejection_sampling("Missed", ev_now, bn, 20_000)[True],
            "likelihood_weighting": likelihood_weighting("Missed", ev_now, bn, 20_000)[True],
            "gibbs": gibbs_ask("Missed", ev_now, bn, 5_000)[True],
        }
        if metar is not None:
            det["fuzzy"] = marginal_conditions(metar["vis"], metar["ceiling"], metar["gust_kt"])
        # Week 11: Kalman trend + particle filter check
        win = self.store.metar_window(sit.dest, sit.time - pd.Timedelta(hours=6), sit.time)
        kt = visibility_trend(win, **self.artifacts.get("w11_kalman", {}).get("params", {}))
        if kt is not None:
            lvl, sd = kt.forecast(1)
            det["kalman"] = {"vis_now_sm": round(float(np.exp(kt.level[-1]) - 0.1), 2),
                             "vis_trend_per_h": round(float(kt.slope[-1]), 3),
                             "vis_in_1h_sm": round(float(np.exp(lvl) - 0.1), 2),
                             "possible_sensor_faults": [str(kt.times[i]) for i in kt.faults]}
        ev = []
        grid = pd.date_range(sit.time - pd.Timedelta(hours=6), sit.time, freq="15min")
        from .w11_temporal.flight_hmm import metar_likelihood
        for a, b in zip(grid[:-1], grid[1:]):
            obs = win[(win["time"] > a) & (win["time"] <= b)]
            ev.append(metar_likelihood(int(obs["category"].iloc[-1])) if len(obs) else None)
        if ev:
            pf = particle_filter(self.hmm.hmm, ev, n=3000, prior=self.hmm.hmm.stationary())[-1]
            det["particle_filter"] = {"particles": np.round(pf, 3).tolist(),
                                      "exact": np.round(fc.filtered_now, 3).tolist()}
        det["global_graphrag"] = global_answer(global_reports(self._kg_for_global(sit), sit.time))
        det["timing_cross_checks_s"] = round(time.perf_counter() - t, 3)

    def _kg_for_global(self, sit):
        return build_snapshot(self.store, sit.time, horizon_h=3, previous_taf=False)

    # ------------------------------------------------------------------ Week 9 briefing
    def ask_jev(self, decision: Decision) -> Optional[Dict]:
        """Ask JEV about an analyzed flight using the reports available at its decision time."""
        sit = FlightSituation(**decision.details["situation"])
        arrival = sit.time + pd.Timedelta(minutes=sit.eta_min)
        kg = build_snapshot(self.store, sit.time, horizon_h=6)
        evidence = self._briefing_evidence(kg, sit, arrival, decision.alternate)
        opinion, _ = self._jev_opinion(decision, evidence, sit, arrival, decision.alternate)
        return opinion

    def _briefing_evidence(self, kg, sit, arrival, alt, extra=()):
        return local_retrieve(kg, [sit.dest, alt], at=arrival, extra=extra,
                              relations=["observed_category", "observed_visibility_sm", "observed_ceiling_ft",
                                         "observed_phenomenon", "observed_condition", "forecast_category",
                                         "forecast_phenomenon", "pirep_reports", "longest_runway_ft"])

    def _briefing(self, d: Decision, kg, sit, arrival, alt, *, include_jev: bool) -> Dict:
        det = d.details
        mdl = det["decision_model"]
        out = mdl["outcomes"][d.action]
        fcd = det["forecast"]
        beliefs = np.array(fcd["beliefs"])
        k1 = min(len(beliefs) - 1, int(sit.eta_min / 15) + 4)
        computations = [
            ("decision", f"expectimax over HOLD/APPROACH/DIVERT chose {d.action}; certainty-equivalent costs "
                         + ", ".join(f"{a} ${v:,.0f}" for a, v in d.certainty_equivalent_cost.items())
                         + f"; P(land at {sit.dest})={out['p_land_destination']:.2f}, P(divert)={out['p_divert']:.2f}"),
            ("forecast", f"HMM+TAF: P(IFR or better at ETA)={beliefs[int(sit.eta_min / 15)][:3].sum():.2f}, "
                         f"one hour later={beliefs[k1][:3].sum():.2f}; most likely sequence "
                         + "-".join(fcd["viterbi"][:9])),
            ("approach_risk", f"Bayesian network P(missed approach at ETA)={det['bayes_net']['p_missed_at_eta']:.2f}"),
            ("contingency", " / ".join(mdl["policy_tree"][:3])),
            ("route", f"A* route {' -> '.join(det['route']['path'])}, {det['route']['flight_minutes']} min, "
                      f"P(alternate usable)={det['route']['p_alternate_usable']:.2f}"),
        ]
        evidence = self._briefing_evidence(kg, sit, arrival, alt, extra=computations)
        metar_src = next((t.source for t in kg.query(sit.dest, "observed_category")), None)
        fat = det["knowledge_graph"]["dest_forecast_at_eta"]
        facts = {
            "decision": d.label + (f" {alt}" if d.action == DIVERT else ""), "decision_source": "AGENT:decision",
            "dest": sit.dest, "dest_obs": f"{det['percepts']['metar_category']} in the latest report",
            "dest_obs_source": metar_src,
            "dest_taf": (f"{fat['default']}" + (f" with temporary {', '.join(c for c, _ in fat['exceptions'])}"
                                                 if fat.get("exceptions") else "")) if fat.get("status") == "known" else "",
            "dest_taf_source": fat.get("default_source"),
            "forecast": computations[1][1], "forecast_source": "AGENT:forecast",
            "approach_risk": computations[2][1], "approach_risk_source": "AGENT:approach_risk",
            "alternate": computations[4][1], "alternate_source": "AGENT:route",
            "contingency": computations[3][1], "contingency_source": "AGENT:contingency",
        }
        q = (f"Flight {sit.flight_id} is arriving at {sit.dest} at {arrival:%Y-%m-%d %H:%MZ} with "
             f"{sit.holding_fuel_min} min of holding fuel. Should it wait (hold) or reroute, and why?")
        opinion, generator = self._jev_opinion(d, evidence, sit, arrival, alt) if include_jev else (None, "cited template")
        if opinion and "error" not in opinion:
            from .llm.jev_advisor import opinion_sentence
            text = opinion_sentence(opinion, sit.dest)
            evidence.append(Evidence(f"S{len(evidence) + 1}", "JEV:second_opinion", "decision model", text, [text]))
            facts.update(second_opinion=text, second_opinion_source="JEV:second_opinion")
        res = grounded_briefing(q, evidence, facts, generator)
        res["jev"] = opinion
        res["evidence"] = [e.render() for e in evidence]
        res["question"] = q
        d.details["jev_second_opinion"] = opinion
        return res

    def _jev_opinion(self, d: Decision, evidence, sit, arrival, alt):
        """Ask JEV (TypeSafe decision model) for an independent opinion; never fatal."""
        from .llm.jev_advisor import second_opinion
        from .llm.jev_client import JevClient, LLMError
        client = self.jev or JevClient()
        if not client.enabled:
            return None, "cited template (JEV not configured: set JEV_API_KEY in .env)"
        rules = d.details.get("rules", {})
        situation = {
            "destination": sit.dest, "decision_time_utc": f"{sit.time:%Y-%m-%d %H:%MZ}",
            "arrival_at_approach_fix_utc": f"{arrival:%Y-%m-%d %H:%MZ}",
            "holding_fuel_min": int(sit.holding_fuel_min),
            "hold_step_min": self.cfg.hold_step_min,
            "fuel_to_alternate_min": int(sit.alternate_fuel_min),
            "missed_approaches_so_far": int(sit.missed_so_far),
            "planned_alternate": alt,
            "required_runway_ft": int(sit.required_runway_ft),
            "not_permitted_by_regulations": [ACTION_LABEL[a].split(" - ")[0] for a, ok in d.permitted.items()
                                             if not ok and a in ACTION_LABEL],
            "caution": rules.get("caution"),
        }
        try:
            op = second_opinion(client, evidence, situation, d.action,
                                approach_banned=not d.permitted.get(APPROACH, True))
            op["model"] = op["model"] or client.cfg.model
            return op, f"cited template + JEV second opinion ({op['model']})"
        except LLMError as exc:
            return {"error": str(exc)}, f"cited template (JEV error: {exc})"
