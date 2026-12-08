"""Week 9 - Retrieval-augmented generation over the knowledge graph (GraphRAG).

* Local GraphRAG: start at the entities named in the question (destination, chosen
  alternate) and gather their graph neighbourhood *with the supporting records*;
  label each record [S1], [S2]... so every statement in the briefing can cite its source.
* Global GraphRAG: for a collection-wide question ("what is the weather picture across
  the region?") group airports into communities, write one report per community
  (map), then combine the partial answers (reduce).
* Generation: the briefing is assembled from the agent's computed facts, each sentence
  citing the record it came from.  The retrieved records are also handed to JEV
  (TypeSafe's decision model, llm/jev_advisor.py) for an independent second opinion,
  which enters the briefing as one more cited record.
* Grounding check: every sentence of the answer must cite at least one existing [S#];
  uncited sentences and unknown citations are flagged.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from .. import config as C
from .graph import KnowledgeGraph, Triple


@dataclass
class Evidence:
    label: str            # S1, S2, ...
    source_id: str
    source_type: str
    text: str
    claims: List[str] = field(default_factory=list)

    def render(self) -> str:
        claims = "; ".join(self.claims[:8])
        return f"[{self.label}] ({self.source_type} {self.source_id}) {self.text}\n      claims: {claims}"


def local_retrieve(kg: KnowledgeGraph, entities: Sequence[str], at=None,
                   relations: Optional[Sequence[str]] = None, extra: Sequence[Tuple[str, str]] = ()) -> List[Evidence]:
    """Collect the neighbourhood of each entity grouped by supporting record."""
    by_source: Dict[str, List[Triple]] = {}
    for e in entities:
        for t in kg.neighbourhood(e):
            if t.s != e:
                continue
            if relations and t.p not in relations:
                continue
            if at is not None and t.p.startswith("forecast") and not t.holds_at(pd.Timestamp(at)):
                continue
            by_source.setdefault(t.source, []).append(t)
    evidence = []
    for i, (sid, triples) in enumerate(by_source.items(), 1):
        src = kg.sources[sid]
        evidence.append(Evidence(f"S{i}", sid, src.type, src.text, [t.sentence() for t in triples]))
    n = len(evidence)
    for j, (stype, text) in enumerate(extra, 1):          # agent's own computations, cited too
        evidence.append(Evidence(f"S{n + j}", f"AGENT:{stype}", "computation", text, [text]))
    return evidence


def global_reports(kg: KnowledgeGraph, at) -> List[Dict]:
    """Map step of global GraphRAG: one report per community of nearby airports."""
    reports = []
    for comp in kg.communities("near", members=C.STATIONS):
        lines, worst = [], 0
        for st in sorted(comp):
            obs = kg.query(st, "observed_category")
            cat = obs[-1].o if obs else "unknown"
            worst = max(worst, C.CATEGORIES.index(cat) if cat in C.CATEGORIES else 0)
            hz = sorted({t.o for t in kg.query(st, "observed_phenomenon")})
            lines.append(f"{st}: {cat}" + (f" ({', '.join(hz)})" if hz else ""))
        reports.append({"members": sorted(comp), "worst": C.CATEGORIES[worst], "summary": "; ".join(lines)})
    return reports


def global_answer(reports: List[Dict]) -> str:
    """Reduce step: combine community reports into a regional picture."""
    worst = max(reports, key=lambda r: C.CATEGORIES.index(r["worst"]))
    ok = [r for r in reports if r["worst"] in ("VFR", "MVFR")]
    return (f"{len(reports)} airport communities. Worst conditions in {', '.join(worst['members'])} "
            f"({worst['worst']}). Communities with VFR/MVFR everywhere: "
            f"{'; '.join(', '.join(r['members']) for r in ok) or 'none'}.")


_CITE = re.compile(r"\[(S\d+)\]")


def verify_citations(answer: str, evidence: List[Evidence]) -> Dict[str, List[str]]:
    valid = {e.label for e in evidence}
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if len(s.strip()) > 3]
    uncited = [s for s in sentences if not _CITE.search(s)]
    unknown = sorted({c for c in _CITE.findall(answer) if c not in valid})
    return {"uncited_sentences": uncited, "unknown_citations": unknown}


def template_briefing(facts: Dict[str, str], evidence: List[Evidence]) -> str:
    """Deterministic grounded briefing: one cited sentence per computed fact."""
    cite = {e.source_type: e.label for e in evidence}
    by_sid = {e.source_id: e.label for e in evidence}

    def c(key, default=None):
        sid = facts.get(key + "_source")
        return f"[{by_sid.get(sid, default or cite.get('computation', 'S1'))}]"

    parts = [f"Recommendation: {facts['decision']} {c('decision')}.",
             f"Destination {facts['dest']} is {facts['dest_obs']} {c('dest_obs')}."]
    if facts.get("dest_taf"):
        parts.append(f"The TAF for arrival time gives {facts['dest_taf']} {c('dest_taf')}.")
    parts.append(f"Weather model: {facts['forecast']} {c('forecast')}.")
    parts.append(f"Approach risk: {facts['approach_risk']} {c('approach_risk')}.")
    if facts.get("alternate"):
        parts.append(f"Best alternate: {facts['alternate']} {c('alternate')}.")
    parts.append(f"Contingency: {facts['contingency']} {c('contingency')}.")
    if facts.get("second_opinion"):
        parts.append(f"{facts['second_opinion'].rstrip('.')} {c('second_opinion')}.")
    return " ".join(parts)


def grounded_briefing(question: str, evidence: List[Evidence], facts: Dict[str, str],
                      generator: str = "cited template") -> Dict[str, object]:
    text = template_briefing(facts, evidence)
    return {"text": text, "generator": generator, "check": verify_citations(text, evidence)}
