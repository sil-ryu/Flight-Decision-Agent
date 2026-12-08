"""Week 9 - Knowledge representation: a knowledge graph with provenance and defaults.

* Nodes are named things (airports, weather phenomena, reports); labelled arrows are
  claims (subject -relation-> object).  Swapping relation labels changes the claim.
* Provenance: every arrow carries the id of the record that supports it (a METAR, a
  TAF product, a PIREP, an OurAirports row).  Showing support makes a claim checkable.
* Time scope + default reasoning: a TAF's base group is the *usual* forecast for its
  period (default); a TEMPO/PROB group is an exception scoped to its own window, like the
  "Friday notice".  An amended TAF supersedes the earlier product: conclusions that rested
  only on the withdrawn record are retracted (truth-maintenance style), others survive.
* Knowledge vs. possibility: a claim is *known* only if every world compatible with the
  evidence agrees; when no record supports an answer the graph says "unknown".
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set, Tuple

import pandas as pd

from .ontology import ancestors, is_a


@dataclass(frozen=True)
class Triple:
    s: str
    p: str
    o: str
    source: str
    valid_from: Optional[pd.Timestamp] = None
    valid_to: Optional[pd.Timestamp] = None
    kind: str = "fact"                     # fact | default | exception | derived

    def holds_at(self, t: Optional[pd.Timestamp]) -> bool:
        if t is None:
            return True
        if self.valid_from is not None and t < self.valid_from:
            return False
        if self.valid_to is not None and t >= self.valid_to:
            return False
        return True

    def sentence(self) -> str:
        when = ""
        if self.valid_from is not None:
            end = f"-{self.valid_to:%d %H:%MZ}" if self.valid_to is not None else ""
            when = f" [{self.valid_from:%d %H:%MZ}{end}]"
        return f"{self.s} {self.p.replace('_', ' ')} {self.o}{when}"


@dataclass
class Source:
    id: str
    type: str
    text: str
    time: Optional[pd.Timestamp] = None


class KnowledgeGraph:
    def __init__(self):
        self.triples: List[Triple] = []
        self.sources: Dict[str, Source] = {}
        self.withdrawn: Dict[str, str] = {}             # source -> superseding source
        self._by_entity: Dict[str, List[Triple]] = defaultdict(list)

    # ---------------------------------------------------------------- building
    def add_source(self, sid: str, stype: str, text: str, time=None) -> str:
        self.sources.setdefault(sid, Source(sid, stype, text, time))
        return sid

    def add(self, s, p, o, source: str, valid_from=None, valid_to=None, kind="fact") -> Triple:
        assert source in self.sources, f"unknown source {source}: every claim needs provenance"
        t = Triple(str(s), p, str(o), source, valid_from, valid_to, kind)
        if t not in self.triples:
            self.triples.append(t)
            self._by_entity[t.s].append(t)
            self._by_entity[t.o].append(t)
        return t

    def supersede(self, old_source: str, new_source: str) -> List[Triple]:
        """Retract every claim supported only by old_source (non-monotonic update)."""
        self.withdrawn[old_source] = new_source
        gone = [t for t in self.triples if t.source == old_source]
        self.triples = [t for t in self.triples if t.source != old_source]
        self._by_entity = defaultdict(list)
        for t in self.triples:
            self._by_entity[t.s].append(t)
            self._by_entity[t.o].append(t)
        return gone

    # ---------------------------------------------------------------- querying
    def query(self, s=None, p=None, o=None, at=None) -> List[Triple]:
        pool = self._by_entity[s] if s is not None else (self._by_entity[o] if o is not None else self.triples)
        return [t for t in pool if (s is None or t.s == s) and (p is None or t.p == p)
                and (o is None or t.o == o) and t.holds_at(at)]

    def neighbourhood(self, entity: str, at=None) -> List[Triple]:
        return [t for t in self._by_entity[entity] if t.holds_at(at)]

    def find_kind(self, entity: str, category: str, relation_prefix: str = "", at=None) -> List[Triple]:
        """Two-arrow inference: entity -relation-> X and X kind_of* category."""
        return [t for t in self.neighbourhood(entity, at) if t.s == entity
                and t.p.startswith(relation_prefix) and is_a(t.o, category)]

    def forecast_at(self, airport: str, t: pd.Timestamp) -> Dict:
        """Default reasoning: the base forecast group holds unless a scoped exception covers t."""
        base = [x for x in self.query(airport, "forecast_category", at=t) if x.kind == "default"]
        exc = [x for x in self.query(airport, "forecast_category", at=t) if x.kind == "exception"]
        if not base:
            return {"status": "unknown", "reason": f"no forecast record for {airport} at {t:%d %H:%MZ}"}
        out = {"status": "known", "default": base[-1].o, "default_source": base[-1].source,
               "exceptions": [(x.o, x.source) for x in exc]}
        # a claim is known only if it holds in every compatible world
        worlds = {base[-1].o} | {x.o for x in exc}
        out["known_category"] = base[-1].o if len(worlds) == 1 else None
        out["possible_categories"] = sorted(worlds)
        return out

    def support(self, claim: Triple) -> Source:
        return self.sources[claim.source]

    # ---------------------------------------------------------------- communities
    def communities(self, relation: str = "near", members: Optional[Iterable[str]] = None) -> List[Set[str]]:
        """Connected groups over a relation (graph communities for global GraphRAG)."""
        adj: Dict[str, Set[str]] = defaultdict(set)
        for t in self.triples:
            if t.p == relation:
                adj[t.s].add(t.o)
                adj[t.o].add(t.s)
        nodes = set(members) if members is not None else set(adj)
        seen, groups = set(), []
        for n in sorted(nodes):
            if n in seen:
                continue
            stack, comp = [n], set()
            while stack:
                x = stack.pop()
                if x in seen:
                    continue
                seen.add(x)
                comp.add(x)
                stack.extend(adj[x] & nodes - seen)
            groups.append(comp)
        return groups

    def stats(self) -> Dict[str, int]:
        kinds = defaultdict(int)
        for t in self.triples:
            kinds[t.kind] += 1
        return {"triples": len(self.triples), "sources": len(self.sources),
                "entities": len(self._by_entity), **kinds}

    def concept_chain(self, concept: str) -> str:
        return " -> ".join([concept] + ancestors(concept))
