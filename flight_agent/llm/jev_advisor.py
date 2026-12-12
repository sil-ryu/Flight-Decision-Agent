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
