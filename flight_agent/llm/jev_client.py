"""Client for JEV, TypeSafe AI's decision model (System One API).

JEV is not a text generator.  You send a `state` (any text or JSON describing the
situation) and named `questions`, each of one type:
    noul    yes/no            -> {"noul": P(yes)}
    choice  one of N options  -> {"choice": best, "confidence": c, "probabilities": {option: p}}
    score   ordered levels    -> {"score": expected level, "confidence": c, "legend": ..., "probabilities": ...}
and it returns a typed answer with probabilities for each question.

    POST {base_url}/v1/systemone      Authorization: Bearer <key>
    GET  {base_url}/v1/models         (used by `llm-check`)

Configuration (.env): only JEV_API_KEY is required (TYPESAFE_API_KEY also works); the base URL
defaults to https://api.typesafe.ai and the model to jev-latest.  The agent never depends
on JEV for its decision: it is asked for an independent second opinion, and the rule book
and the agent's own expected-utility analysis stay in charge.
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional, Sequence

import requests

from ..config import LLMConfig

RETRY_STATUS = {429, 529}          # rate limited / overloaded: retry with backoff (official docs)


class LLMError(RuntimeError):
    pass


# --------------------------------------------------------------------------- question builders
def noul(instructions: str, true: Optional[str] = None, false: Optional[str] = None) -> dict:
    q = {"type": "noul", "instructions": instructions}
    if true or false:
        q["criteria"] = {"true": true, "false": false}
    return q


def choice(instructions: str, options: Dict[str, str]) -> dict:
    if not 1 <= len(options) <= 255:
        raise ValueError("a choice question needs 1-255 options")
    return {"type": "choice", "instructions": instructions, "criteria": dict(options)}


def score(instructions: str, levels: Sequence[str]) -> dict:
    if not 1 <= len(levels) <= 10:
        raise ValueError("a score question needs 1-10 levels, lowest first")
    return {"type": "score", "instructions": instructions, "criteria": list(levels)}


# --------------------------------------------------------------------------- client
class JevClient:
    def __init__(self, cfg: Optional[LLMConfig] = None, session: Optional[requests.Session] = None):
        self.cfg = cfg or LLMConfig()
        self.http = session or requests.Session()

    @property
    def enabled(self) -> bool:
        return self.cfg.enabled

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.cfg.api_key}", "Content-Type": "application/json"}

    def _request(self, method: str, path: str, body: Optional[dict] = None, max_retries: int = 3) -> dict:
        if not self.enabled:
            raise LLMError("JEV is not configured: set JEV_API_KEY in .env")
        url = f"{self.cfg.base_url}{path}"
        for attempt in range(max_retries + 1):
            try:
                r = self.http.request(method, url, json=body, headers=self._headers(), timeout=self.cfg.timeout_s)
            except requests.RequestException as exc:
                if attempt < max_retries:
                    time.sleep(2 ** attempt)
                    continue
                raise LLMError(f"request failed: {type(exc).__name__}") from exc
            if r.status_code in RETRY_STATUS and attempt < max_retries:
                wait = r.headers.get("retry-after")
                time.sleep(float(wait) if wait and wait.replace(".", "", 1).isdigit() else 2 ** attempt)
                continue
            if r.status_code != 200:
                raise LLMError(f"HTTP {r.status_code}: {_detail(r)}")
            try:
                return r.json()
            except ValueError as exc:
                raise LLMError("response is not JSON") from exc
        raise LLMError("retries exhausted")

    def evaluate(self, state, questions: Dict[str, dict]) -> dict:
        """One System One call.  Returns the response with every question's answer checked."""
        if not questions:
            raise ValueError("at least one question is required")
        data = self._request("POST", "/v1/systemone",
                             {"model": self.cfg.model, "state": state, "questions": questions})
        answers = data.get("answers") if isinstance(data, dict) else None
        if not isinstance(answers, dict):
            raise LLMError(f"unexpected response shape: {str(data)[:200]}")
        for name, q in questions.items():
            a = answers.get(name)
            if not isinstance(a, dict) or a.get("type") != q["type"] or q["type"] not in a:
                raise LLMError(f"answer for '{name}' is missing or has the wrong type")
        return data

    def models(self) -> List[str]:
        data = self._request("GET", "/v1/models")
        items = data.get("data", data.get("models", data)) if isinstance(data, dict) else data
        if isinstance(items, list):
            return [m.get("id") or m.get("name") or str(m) if isinstance(m, dict) else str(m) for m in items]
        return [str(items)]

    def ping(self) -> str:
        """Check the key end to end: list models, then ask one tiny yes/no question."""
        names = self.models()
        res = self.evaluate("The runway at the destination is closed for snow removal.",
                            {"closed": noul("Is the runway closed?")})
        p = res["answers"]["closed"]["noul"]
        return (f"models: {', '.join(n for n in names if n) or '?'}; answered by {res.get('model')}; "
                f"P(runway closed) = {p:.2f}; usage {res.get('usage')}")


def _detail(r) -> str:
    try:
        d = r.json().get("detail")
    except ValueError:
        return r.text[:200]
    if isinstance(d, list):          # 422 validation errors
        return "; ".join(f"{'.'.join(map(str, e.get('loc', [])))}: {e.get('msg')}" for e in d[:3])
    return str(d)[:200]
