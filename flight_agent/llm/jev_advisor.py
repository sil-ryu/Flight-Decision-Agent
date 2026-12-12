"""JEV as an independent second opinion (Week 9 RAG -> a decision model).

JEV (TypeSafe) is a decision model, not a text writer.  We give it the same retrieved
evidence the briefing cites (METARs, TAFs, PIREPs, runway facts from the knowledge graph)
plus the flight's situation, and ask three typed questions:

    action            choice  PROCEED / WAIT / REROUTE           -> probabilities per option
    weather_improves  noul    will the destination be landable before the holding fuel runs out?
    approach_risk     score   how risky is an approach right now (low .. very high)

The agent's own computations (records whose source is AGENT:...) are left out of the
state on purpose, so JEV's answer is an independent check rather than an echo of the
agent.  JEV never makes the decision: the rule book stays a hard constraint (an approach
ban overrides a PROCEED from JEV) and the expected-utility analysis keeps the final say.
Disagreement is reported in the briefing so a dispatcher can look twice.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from ..data.weather import MIN_CEILING_FT, MIN_VIS_SM
from ..planning.flight_model import APPROACH, DIVERT, HOLD
from .jev_client import JevClient, choice, noul, score

ACTION_OPTIONS = {
    "PROCEED": "Fly the approach to the destination now.",
    "WAIT": "Hold for one decision interval, then reassess weather and remaining fuel.",
    "REROUTE": "Divert now to the planned alternate airport.",
}
TO_OPTION = {APPROACH: "PROCEED", HOLD: "WAIT", DIVERT: "REROUTE"}
TO_ACTION = {v: k for k, v in TO_OPTION.items()}
RISK_LEVELS = ["low", "moderate", "high", "very high"]
STRONG_DISAGREEMENT = 0.2          # JEV gives the agent's action less than this probability


def build_state(evidence, situation: Dict) -> Dict:
    """What JEV sees: the retrieved records (not the agent's own computations) and the situation."""
    records = [{"id": e.label, "type": e.source_type, "source": e.source_id, "text": e.text,
                "facts": list(e.claims[:8])}
               for e in evidence if not str(e.source_id).startswith("AGENT:")]
    return {"task": "Airline dispatch: an aircraft near its destination must decide whether to fly the "
                    "approach, hold and wait for the weather to improve, or divert to its alternate.",
            "situation": situation, "evidence": records}


def questions(situation: Dict) -> Dict[str, dict]:
    dest, fuel = situation["destination"], situation["holding_fuel_min"]
    step = situation.get("hold_step_min", 15)
    checkpoints = ", ".join(str(m) for m in range(step, fuel + 1, step))
    event = (f"At {dest}, the reported ceiling is at least {MIN_CEILING_FT:g} ft and visibility "
             f"is at least {MIN_VIS_SM:g} statute miles at the same checkpoint at least once "
             f"at these minutes after decision time: {checkpoints or 'none (no full hold interval)'}.")
    return {
        "action": choice(f"Given the evidence and the situation, what should the flight to {dest} do now? "
                         "Respect any action listed as not permitted.", ACTION_OPTIONS),
        "weather_improves": noul(
            f"Will this weather event occur? {event} Consider ceiling and visibility only.",
            true=event, false="None of the listed checkpoints meets both landing minimums."),
        "approach_risk": score(f"How risky would an approach to {dest} be right now "
                               "(chance of a missed approach or an unsafe landing)?", RISK_LEVELS),
    }


def second_opinion(client: JevClient, evidence, situation: Dict, agent_action: str,
                   approach_banned: bool = False) -> Dict:
    """Ask JEV.  Raises LLMError on any API problem; the caller decides how to fall back."""
    res = client.evaluate(build_state(evidence, situation), questions(situation))
    a = res["answers"]
    probs = {k: float(v) for k, v in (a["action"].get("probabilities") or {}).items()}
    rec = a["action"]["choice"]
    mine = TO_OPTION.get(agent_action, agent_action)
    p_mine = probs.get(mine)
    notes = []
    if rec == "PROCEED" and approach_banned:
        notes.append("JEV prefers PROCEED but the rule book bans the approach, so the ban stands")
    if rec != mine:
        strong = p_mine is not None and p_mine < STRONG_DISAGREEMENT
        notes.append(f"JEV {'strongly ' if strong else ''}disagrees: it prefers {rec}"
                     + (f" and gives {mine} only {p_mine:.0%}" if p_mine is not None else ""))
    risk = a["approach_risk"]
    return {
        "model": res.get("model"),
        "recommendation": rec,
        "recommended_action": TO_ACTION.get(rec),
        "probabilities": probs,
        "confidence": _num(a["action"].get("confidence")),
        "p_weather_improves": _num(a["weather_improves"]["noul"]),
        "approach_risk": _level(risk),
        "approach_risk_score": _num(risk.get("score")),          # 0 = low .. 3 = very high, fractional
        "approach_risk_probabilities": _level_probs(risk),
        "agrees": rec == mine,
        "p_agent_action": p_mine,
        "note": "; ".join(notes) or f"JEV agrees with {mine}",
        "usage": res.get("usage"),
    }


def opinion_sentence(op: Dict, dest: str) -> str:
    probs = ", ".join(f"{k} {v:.0%}" for k, v in sorted(op["probabilities"].items(), key=lambda kv: -kv[1]))
    pw = op["p_weather_improves"]
    return (f"Independent second opinion from JEV ({op['model']}): {op['recommendation']}"
            + (f" ({probs})" if probs else "")
            + (f", P({dest} landable before holding fuel runs out)={pw:.2f}" if pw is not None else "")
            + f", approach risk {op['approach_risk']}; {op['note']}")


def _num(x) -> Optional[float]:
    try:
        return round(float(x), 3)
    except (TypeError, ValueError):
        return None


def _legend(ans: Dict) -> Dict[str, str]:
    """Score answers carry {"legend": {"0": lowest level, ...}} with 0-based level indices."""
    leg = ans.get("legend")
    if isinstance(leg, dict) and leg:
        return {str(k): str(v) for k, v in leg.items()}
    return {str(i): lv for i, lv in enumerate(RISK_LEVELS)}


def _level(ans: Dict) -> Optional[str]:
    """Name of the level nearest the expected score (score = probability-weighted level index)."""
    v, leg = _num(ans.get("score")), _legend(ans)
    if v is None:
        return None
    i = max(0, min(len(leg) - 1, int(round(v))))
    return leg.get(str(i))


def _level_probs(ans: Dict) -> Dict[str, float]:
    leg = _legend(ans)
    return {leg.get(str(k), str(k)): float(p) for k, p in (ans.get("probabilities") or {}).items()}


# --------------------------------------------------------------------------- the update question (W12)
# The professor's framing: the same decision as a typed question, with the information-gathering action
# "wait for the next weather update" next to wait and reroute.  Used by evaluation/jev_update_eval.py.
UPDATE_OPTIONS = {
    "PROCEED": "Fly the approach to the destination now.",
    "WAIT": "Enter the hold now and keep holding, committed to the destination: approach as soon as the "
            "weather allows, and divert only when the holding fuel runs out.",
    "WAIT_FOR_UPDATE": "Hold only until the next weather report for the destination is issued, then decide "
                       "with that report: approach if it allows an approach, otherwise divert to the alternate.",
    "REROUTE": "Divert now to the planned alternate airport.",
}
UPDATE_TO_FIRST = {"PROCEED": "APPROACH", "WAIT": "HOLD", "WAIT_FOR_UPDATE": "HOLD", "REROUTE": "DIVERT"}


def cost_facts(costs) -> Dict:
    """The cost assumptions the agent uses, stated to JEV so both answer the same decision problem."""
    return {"airborne_minute_usd": costs.airborne_per_min, "minute_of_delay_usd": costs.delay_per_min,
            "diversion_usd": costs.diversion_fixed, "missed_approach_usd": costs.missed_approach,
            "second_diversion_usd": costs.second_diversion,
            "landing_below_final_fuel_reserve": "unacceptable (a safety event)",
            "attitude": "risk-averse: avoid a small chance of a very bad outcome"}


def mask_years(state):
    """Hide the calendar year of every date in the state, so JEV cannot look up how that storm went."""
    import json
    import re
    text = json.dumps(state, default=str)
    return json.loads(re.sub(r"\b(?:19|20)\d{2}(?=-\d{2}-\d{2})", "YYYY", text))


def landing_minimums() -> str:
    from .. import config as C
    return (f"CAT I ILS: ceiling at least {C.MIN_CEILING_FT} ft and visibility at least {C.MIN_VIS_SM:g} statute mile. "
            "An approach is also not allowed in freezing rain, freezing drizzle or ice pellets, or with a crosswind "
            "of 35 kt or more.")


def update_questions(situation: Dict) -> Dict[str, dict]:
    from .. import config as C
    dest, fuel = situation["destination"], situation["holding_fuel_min"]
    mins = f"(ceiling {C.MIN_CEILING_FT} ft, visibility {C.MIN_VIS_SM:g} statute mile)"
    return {
        "action": choice(f"Given the evidence, the situation and the costs, what should the flight to {dest} do "
                         "now? An action listed as not permitted must not be chosen.", UPDATE_OPTIONS),
        "next_report_ok": noul(f"Will the next weather report issued for {dest} show a ceiling and visibility at "
                               f"or above the landing minimums {mins}?",
                               true=f"The next {dest} report is at or above landing minimums.",
                               false=f"The next {dest} report is below landing minimums."),
        "landable_in_time": noul(f"Will {dest} be at or above landing minimums {mins} within the next {fuel} minutes?",
                                 true=f"{dest} becomes landable within {fuel} minutes.",
                                 false=f"{dest} stays below landing minimums for at least {fuel} minutes."),
    }


def update_opinion(client: JevClient, state: Dict, situation: Dict, permitted: Dict[str, bool]) -> Dict:
    """Ask the three-way (plus approach) question.  Raises LLMError on any API problem."""
    res = client.evaluate(state, update_questions(situation))
    a = res["answers"]
    probs = {k: float(v) for k, v in (a["action"].get("probabilities") or {}).items()}
    rec = a["action"]["choice"]
    legal = {o: p for o, p in probs.items() if permitted.get(UPDATE_TO_FIRST.get(o, ""), True)}
    legal_rec = rec if permitted.get(UPDATE_TO_FIRST.get(rec, ""), True) else (max(legal, key=legal.get) if legal else rec)
    return {"model": res.get("model"), "recommendation": rec, "legal_recommendation": legal_rec,
            "chose_banned_action": rec != legal_rec, "probabilities": probs,
            "confidence": _num(a["action"].get("confidence")),
            "p_next_report_ok": _num(a["next_report_ok"]["noul"]),
            "p_landable_in_time": _num(a["landable_in_time"]["noul"]), "usage": res.get("usage")}
