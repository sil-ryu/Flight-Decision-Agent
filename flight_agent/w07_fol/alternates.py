"""Week 7 applied: which airports are SUITABLE ALTERNATES?  A first-order knowledge base.

One rule describes every airport, instead of one propositional symbol per airport:

  RunwayLength(a, l) & GreaterEq(l, 6000)                        => LongRunway(a)
  Destination(d) & DistanceFrom(d, a, n) & LessEq(n, R)          => InRange(a)
  ForecastCeiling(a, c) & GreaterEq(c, 600)
      & ForecastVis(a, v) & GreaterEq(v, 2)                      => MeetsAltMins(a)
  Airport(a) & Destination(d) & NotEqual(a, d) & LongRunway(a)
      & InRange(a) & MeetsAltMins(a) & NoSevereHazard(a)         => SuitableAlternate(a)

Facts come from OurAirports (runways), the TAF valid at the alternate's ETA (ceiling and
visibility) and the knowledge graph (hazards).  Backward chaining answers
SuitableAlternate(x) with all bindings; prove_tree() explains a chosen alternate.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd

from .. import config as C
from ..data.weather import UNLIMITED_CEILING
from .fol import Compound, FolKB, fol_bc_ask, fol_fc_ask, parse_term, prove_tree


def alternate_rules(required_rwy_ft: int, max_range_nm: float) -> List[str]:
    return [
        f"RunwayLength(a, l) & GreaterEq(l, {int(required_rwy_ft)}) => LongRunway(a)",
        f"Destination(d) & DistanceFrom(d, a, n) & LessEq(n, {int(max_range_nm)}) => InRange(a)",
        f"ForecastCeiling(a, c) & GreaterEq(c, {C.ALT_MIN_CEILING_FT}) & ForecastVis(a, v) "
        f"& GreaterEq(v, {C.ALT_MIN_VIS_SM}) => MeetsAltMins(a)",
        "Airport(a) & Destination(d) & NotEqual(a, d) & LongRunway(a) & InRange(a) "
        "& MeetsAltMins(a) & NoSevereHazard(a) => SuitableAlternate(a)",
    ]


@dataclass
class AlternateFacts:
    station: str
    runway_ft: int
    distance_nm: int
    fc_ceiling: int
    fc_vis: float
    severe_hazards: List[str]
    sources: List[str]


def gather_alternate_facts(store, dest: str, as_of, arrival_time, hazards_by_airport: Dict[str, List[str]]
                           ) -> List[AlternateFacts]:
    out = []
    for st in C.STATIONS:
        info = store.airports.loc[st]
        prod = store.latest_taf(st, as_of)
        sources = [info["source_id"]]
        ceil, vis = None, None
        if prod is not None:
            g = prod.prevailing(pd.Timestamp(arrival_time))
            if g is not None:
                # worst case over the prevailing group and its TEMPO/PROB exceptions
                groups = [g] + prod.exceptions_at(pd.Timestamp(arrival_time))
                ceil = min(x.ceiling for x in groups)
                vis = min(x.vis for x in groups if x.vis == x.vis) if any(x.vis == x.vis for x in groups) else 10
                sources.append("TAF:" + prod.product_id)
        if ceil is None:                                 # no TAF: fall back to the latest METAR
            m = store.latest_metar(st, as_of)
            if m is not None:
                ceil, vis = m["ceiling"], m["vis"]
                sources.append(m["source_id"])
        if ceil is None:
            continue
        out.append(AlternateFacts(st, int(info["longest_rwy_ft"]), int(round(store.distance_nm(dest, st))),
                                  int(min(ceil, UNLIMITED_CEILING)), round(float(vis), 2),
                                  hazards_by_airport.get(st, []), sources))
    return out


def build_kb(dest: str, facts: List[AlternateFacts], required_rwy_ft: int, max_range_nm: float) -> FolKB:
    kb = FolKB(alternate_rules(required_rwy_ft, max_range_nm))
    kb.tell(Compound("Destination", (dest,)))
    for f in facts:
        kb.tell(Compound("Airport", (f.station,)))
        kb.tell(Compound("RunwayLength", (f.station, f.runway_ft)))
        if f.station != dest:
            kb.tell(Compound("DistanceFrom", (dest, f.station, f.distance_nm)))
        kb.tell(Compound("ForecastCeiling", (f.station, f.fc_ceiling)))
        kb.tell(Compound("ForecastVis", (f.station, f.fc_vis)))
        if f.severe_hazards:
            for h in f.severe_hazards:
                kb.tell(Compound("HasHazard", (f.station, h)))
        else:
            kb.tell(Compound("NoSevereHazard", (f.station,)))   # closed world from the KG
    return kb


@dataclass
class AlternateAnswer:
    suitable: List[str]
    facts: List[AlternateFacts]
    kb: FolKB
    fc_agrees: bool

    def proof(self, station: str) -> List[str]:
        return prove_tree(self.kb, Compound("SuitableAlternate", (station,))) or \
            [f"SuitableAlternate({station}) cannot be proved"]

    def why_not(self, station: str) -> List[str]:
        """Which premise fails for a rejected airport (useful in the briefing)."""
        reasons = []
        for name in ("LongRunway", "InRange", "MeetsAltMins", "NoSevereHazard"):
            q = Compound(name, (station,))
            if not any(True for _ in fol_bc_ask(self.kb, q)):
                reasons.append(name)
        return reasons


def find_alternates(store, dest: str, as_of, arrival_time, hazards_by_airport: Dict[str, List[str]],
                    required_rwy_ft: int = 6000, max_range_nm: float = 250,
                    check_fc: bool = False) -> AlternateAnswer:
    facts = gather_alternate_facts(store, dest, as_of, arrival_time, hazards_by_airport)
    kb = build_kb(dest, facts, required_rwy_ft, max_range_nm)
    q = parse_term("SuitableAlternate(x)")
    bc = sorted({str(t[next(iter(t))]) for t in fol_bc_ask(kb, q)})
    agrees = True
    if check_fc:
        fc, _ = fol_fc_ask(kb, q)
        agrees = sorted({str(t[next(iter(t))]) for t in fc}) == bc
    return AlternateAnswer(bc, facts, kb, agrees)
