"""JEV (TypeSafe System One) client, second-opinion advisor and cited briefing - no network access."""
import pytest

from flight_agent import config as C
from flight_agent.config import LLMConfig
from flight_agent.llm.jev_advisor import build_state, opinion_sentence, questions, second_opinion
from flight_agent.llm.jev_client import JevClient, LLMError, choice, noul, score
from flight_agent.w09_knowledge.graphrag import Evidence, grounded_briefing

EV = [Evidence("S1", "METAR:KBOS", "METAR", "KBOS 1/4SM +SN VV002", ["KBOS observed category BLM"]),
      Evidence("S2", "AGENT:decision", "computation", "expectimax chose HOLD", ["HOLD"])]
FACTS = {"decision": "WAIT", "decision_source": "AGENT:decision", "dest": "KBOS", "dest_obs": "BLM",
         "dest_obs_source": "METAR:KBOS", "forecast": "f", "approach_risk": "r", "contingency": "c"}
SIT = {"destination": "KBOS", "holding_fuel_min": 60, "not_permitted_by_regulations": ["PROCEED"]}


class Resp:
    def __init__(self, status, body, headers=None):
        self.status_code, self._body, self.headers, self.text = status, body, headers or {}, str(body)

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class FakeSession:
    """Records requests and replays canned responses."""
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def request(self, method, url, json=None, headers=None, timeout=None):
        self.calls.append({"method": method, "url": url, "json": json, "headers": headers})
        return self.responses.pop(0)


def client(*responses):
    return JevClient(LLMConfig(api_key="tk-test", base_url="https://api.typesafe.ai", model="jev-latest"),
                     FakeSession(*responses))


def answers(rec="WAIT", probs=None, p_improve=0.3, risk=2.2):
    return {"model": "jev-1.14.0", "usage": {"input_tokens": 300, "output_tokens": 40}, "answers": {
        "action": {"type": "choice", "choice": rec, "confidence": 0.8,
                   "probabilities": probs or {"WAIT": 0.7, "REROUTE": 0.25, "PROCEED": 0.05}},
        "weather_improves": {"type": "noul", "noul": p_improve},
        "approach_risk": {"type": "score", "score": risk, "confidence": 0.6,
                          "legend": {"0": "low", "1": "moderate", "2": "high", "3": "very high"},
                          "probabilities": {"0": 0.05, "1": 0.15, "2": 0.35, "3": 0.45}}}}


# ------------------------------------------------------------------ configuration: only the key
def test_key_alone_is_enough(monkeypatch):
    for k in ("JEV_BASE_URL", "JEV_MODEL", "JEV_TIMEOUT", "TYPESAFE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("JEV_API_KEY", "tk-123")
    cfg = LLMConfig()
    assert cfg.enabled and cfg.base_url == C.JEV_DEFAULT_URL and cfg.model == "jev-latest"


def test_placeholders_fall_back_to_defaults(monkeypatch):
    monkeypatch.setenv("JEV_BASE_URL", "https://your-jev-endpoint/v1")
    monkeypatch.setenv("JEV_MODEL", "your-jev-model-name")
    cfg = LLMConfig(api_key="tk")
    assert cfg.base_url == "https://api.typesafe.ai" and cfg.model == "jev-latest"


def test_trailing_v1_is_stripped(monkeypatch):
    monkeypatch.setenv("JEV_BASE_URL", "https://api.typesafe.ai/v1/")
    assert LLMConfig(api_key="tk").base_url == "https://api.typesafe.ai"


def test_placeholder_or_missing_key_is_disabled():
    assert not LLMConfig(api_key="your-jev-api-key-here").enabled
    assert not LLMConfig(api_key="").enabled
    with pytest.raises(LLMError):
        JevClient(LLMConfig(api_key=""), FakeSession()).evaluate("s", {"q": noul("?")})


# ------------------------------------------------------------------ System One request / response
def test_request_follows_system_one_schema():
    c = client(Resp(200, {"model": "jev-1.14.0", "answers": {"q": {"type": "noul", "noul": 0.9}}}))
    out = c.evaluate({"x": 1}, {"q": noul("Is it?", true="yes", false="no")})
    call = c.http.calls[0]
    assert call["method"] == "POST" and call["url"] == "https://api.typesafe.ai/v1/systemone"
    assert call["headers"]["Authorization"] == "Bearer tk-test"
    assert call["json"] == {"model": "jev-latest", "state": {"x": 1}, "questions": {
        "q": {"type": "noul", "instructions": "Is it?", "criteria": {"true": "yes", "false": "no"}}}}
    assert out["answers"]["q"]["noul"] == 0.9


def test_question_builders_validate():
    assert choice("pick", {"a": "A"})["criteria"] == {"a": "A"}
    assert score("rate", ["low", "high"])["criteria"] == ["low", "high"]
    with pytest.raises(ValueError):
        score("rate", [str(i) for i in range(11)])
    with pytest.raises(ValueError):
        choice("pick", {})


def test_wrong_answer_type_is_rejected():
    c = client(Resp(200, {"answers": {"q": {"type": "choice", "choice": "a"}}}))
    with pytest.raises(LLMError):
        c.evaluate("s", {"q": noul("?")})


def test_rate_limit_is_retried(monkeypatch):
    monkeypatch.setattr("flight_agent.llm.jev_client.time.sleep", lambda s: None)
    c = client(Resp(429, {"detail": "slow down"}, {"retry-after": "1"}),
               Resp(200, {"answers": {"q": {"type": "noul", "noul": 0.1}}}))
    assert c.evaluate("s", {"q": noul("?")})["answers"]["q"]["noul"] == 0.1 and len(c.http.calls) == 2


def test_validation_error_detail_is_reported():
    c = client(Resp(422, {"detail": [{"loc": ["body", "questions"], "msg": "field required"}]}))
    with pytest.raises(LLMError, match="body.questions: field required"):
        c.evaluate("s", {"q": noul("?")})


def test_bad_key_is_not_retried():
    c = client(Resp(401, {"detail": "invalid api key"}))
    with pytest.raises(LLMError, match="HTTP 401"):
        c.evaluate("s", {"q": noul("?")})
    assert len(c.http.calls) == 1


# ------------------------------------------------------------------ second opinion
def test_state_excludes_agent_computations():
    st = build_state(EV, SIT)
    assert [r["source"] for r in st["evidence"]] == ["METAR:KBOS"] and st["situation"] == SIT
    q = questions(SIT)
    assert q["action"]["type"] == "choice" and set(q["action"]["criteria"]) == {"PROCEED", "WAIT", "REROUTE"}
    assert q["weather_improves"]["type"] == "noul" and q["approach_risk"]["type"] == "score"


def test_agreeing_opinion_is_parsed():
    op = second_opinion(client(Resp(200, answers())), EV, SIT, "HOLD")
    assert op["agrees"] and op["recommended_action"] == "HOLD" and op["p_agent_action"] == 0.7
    assert op["approach_risk"] == "high" and op["approach_risk_probabilities"]["very high"] == 0.45
    assert op["p_weather_improves"] == 0.3 and op["model"] == "jev-1.14.0"


def test_strong_disagreement_and_rule_ban_are_flagged():
    op = second_opinion(client(Resp(200, answers("PROCEED", {"PROCEED": 0.8, "WAIT": 0.1, "REROUTE": 0.1}))),
                        EV, SIT, "HOLD", approach_banned=True)
    assert not op["agrees"] and "strongly disagrees" in op["note"] and "ban stands" in op["note"]


# ------------------------------------------------------------------ cited briefing
def test_briefing_cites_every_sentence_including_jev():
    op = second_opinion(client(Resp(200, answers())), EV, SIT, "HOLD")
    text = opinion_sentence(op, "KBOS")
    ev = EV + [Evidence("S3", "JEV:second_opinion", "decision model", text, [text])]
    out = grounded_briefing("q", ev, {**FACTS, "second_opinion": text, "second_opinion_source": "JEV:second_opinion"})
    assert "[S3]" in out["text"] and "JEV" in out["text"]
    assert out["check"] == {"uncited_sentences": [], "unknown_citations": []}


def test_briefing_without_jev():
    out = grounded_briefing("q", EV, FACTS)
    assert out["generator"] == "cited template" and out["check"]["unknown_citations"] == []


# ------------------------------------------------------------------ the update question (professor's pointer)
def update_answers(rec="WAIT_FOR_UPDATE", probs=None, p_next=0.6, p_land=0.4):
    return {"model": "jev-1.14.0", "usage": {"input_tokens": 300, "output_tokens": 40}, "answers": {
        "action": {"type": "choice", "choice": rec, "confidence": 0.5,
                   "probabilities": probs or {"PROCEED": 0.1, "WAIT": 0.2, "WAIT_FOR_UPDATE": 0.5, "REROUTE": 0.2}},
        "next_report_ok": {"type": "noul", "noul": p_next},
        "landable_in_time": {"type": "noul", "noul": p_land}}}


def test_update_question_offers_the_information_action_and_states_minimums():
    from flight_agent.llm.jev_advisor import update_questions
    q = update_questions(SIT)
    assert set(q["action"]["criteria"]) == {"PROCEED", "WAIT", "WAIT_FOR_UPDATE", "REROUTE"}
    assert "200 ft" in q["next_report_ok"]["instructions"] and "60 minutes" in q["landable_in_time"]["instructions"]


def test_update_opinion_is_parsed():
    from flight_agent.llm.jev_advisor import update_opinion
    c = client(Resp(200, update_answers()))
    op = update_opinion(c, {"situation": SIT}, SIT, {"APPROACH": False, "HOLD": True, "DIVERT": True})
    assert op["recommendation"] == op["legal_recommendation"] == "WAIT_FOR_UPDATE" and not op["chose_banned_action"]
    assert op["p_next_report_ok"] == 0.6 and op["p_landable_in_time"] == 0.4
    assert set(c.http.calls[0]["json"]["questions"]) == {"action", "next_report_ok", "landable_in_time"}


def test_banned_choice_falls_back_to_the_likeliest_permitted_option():
    from flight_agent.llm.jev_advisor import update_opinion
    probs = {"PROCEED": 0.6, "WAIT": 0.1, "WAIT_FOR_UPDATE": 0.1, "REROUTE": 0.2}
    op = update_opinion(client(Resp(200, update_answers("PROCEED", probs))), {}, SIT,
                        {"APPROACH": False, "HOLD": True, "DIVERT": True})
    assert op["chose_banned_action"] and op["legal_recommendation"] == "REROUTE"


def test_years_are_masked_but_days_and_times_kept():
    from flight_agent.llm.jev_advisor import mask_years
    out = mask_years({"t": "2026-02-23 12:51Z", "e": [{"text": "KPVD 231251Z 1/4SM +SN"}]})
    assert out == {"t": "YYYY-02-23 12:51Z", "e": [{"text": "KPVD 231251Z 1/4SM +SN"}]}
