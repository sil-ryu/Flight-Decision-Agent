"""Build the decision-time knowledge graph from the data store (only records issued <= as_of)."""
from __future__ import annotations

from typing import Dict, List

import pandas as pd

from .. import config as C
from ..data.weather import haversine_nm
from .graph import KnowledgeGraph
from .ontology import SEVERE, is_a, phenomena_from_wxcodes, severity_concept


def build_snapshot(store, as_of, horizon_h: float = 6, stations=None, previous_taf: bool = True) -> KnowledgeGraph:
    as_of = pd.Timestamp(as_of)
    kg = KnowledgeGraph()
    stations = stations or C.STATIONS
    for st in stations:
        a = store.airports.loc[st]
        src = kg.add_source(a["source_id"], "airport", f"{a['name']} ({a['municipality']}), runways: "
                            f"{', '.join(a['runways'])}")
        kg.add(st, "is_a", "Airport", src)
        kg.add(st, "named", a["name"], src)
        kg.add(st, "longest_runway_ft", int(a["longest_rwy_ft"]), src)

        m = store.latest_metar(st, as_of)
        if m is not None:
            src = kg.add_source(m["source_id"], "METAR", m["metar"], m["time"])
            cat = C.CATEGORIES[int(m["category"])]
            kg.add(st, "observed_category", cat, src, m["time"])
            kg.add(st, "observed_visibility_sm", m["vis"], src, m["time"])
            kg.add(st, "observed_ceiling_ft", "none" if m["ceiling"] > 50_000 else int(m["ceiling"]), src, m["time"])
            for ph in phenomena_from_wxcodes(m["wxcodes"]):
                kg.add(st, "observed_phenomenon", ph, src, m["time"])
            if m["below_mins"]:
                kg.add(st, "observed_condition", "BelowApproachMinimums", src, m["time"])

        _add_taf(kg, store, st, as_of, horizon_h, previous_taf)

        pr = store.pireps_near(st, as_of, 50, 2, 12_000)
        for r in pr.itertuples(index=False):
            src = kg.add_source(r.source_id, "PIREP", r.report, r.time)
            for kind, level in (("Icing", r.icing), ("Turbulence", r.turb)):
                c = severity_concept(kind, level)
                if c:
                    kg.add(st, "pirep_reports", c, src, r.time)
            if r.llws:
                kg.add(st, "pirep_reports", "LLWS", src, r.time)

    # geography: "near" edges (also the graph used to form communities)
    geo = kg.add_source("OURAIRPORTS:geometry", "derived", "great-circle distances from OurAirports coordinates")
    for i, a in enumerate(stations):
        for b in stations[i + 1:]:
            d = haversine_nm(*store.coords(a), *store.coords(b))
            if d <= 50:
                kg.add(a, "near", b, geo)
    return kg


def _add_taf(kg: KnowledgeGraph, store, st, as_of, horizon_h, previous_taf):
    prod = store.latest_taf(st, as_of)
    if prod is None:
        return
    if previous_taf:
        # record the product it replaced, then retract it (amendment = non-monotonic update)
        issued = store._taf_issued[st]
        idx = issued.index(prod.issued) if prod.issued in issued else -1
        if idx > 0:
            old = store.tafs[st][idx - 1]
            old_id = kg.add_source("TAF:" + old.product_id, "TAF", _taf_text(old), old.issued)
            for g in old.base:
                if g.end > as_of:
                    kg.add(st, "forecast_category", C.CATEGORIES[g.category], old_id, g.start, g.end, "default")
            new_id = "TAF:" + prod.product_id
            kg.add_source(new_id, "TAF", _taf_text(prod), prod.issued)
            kg.supersede(old_id, new_id)
    src = kg.add_source("TAF:" + prod.product_id, "TAF", _taf_text(prod), prod.issued)
    end = as_of + pd.Timedelta(hours=horizon_h)
    for g in prod.base:
        if g.end > as_of and g.start < end:
            kg.add(st, "forecast_category", C.CATEGORIES[g.category], src, g.start, g.end, "default")
            for ph in g.wx:
                for p in phenomena_from_wxcodes(ph):
                    kg.add(st, "forecast_phenomenon", p, src, g.start, g.end, "default")
            if "WS0" in g.raw or " WS" in g.raw:
                kg.add(st, "forecast_phenomenon", "WS", src, g.start, g.end, "default")
    for g in prod.exceptions:
        if g.end > as_of and g.start < end:
            kg.add(st, "forecast_category", C.CATEGORIES[g.category], src, g.start, g.end, "exception")
            for ph in g.wx:
                for p in phenomena_from_wxcodes(ph):
                    kg.add(st, "forecast_phenomenon", p, src, g.start, g.end, "exception")


def _taf_text(prod) -> str:
    lines = [g.raw for g in prod.base] + [g.raw for g in prod.exceptions]
    return f"TAF {prod.station} issued {prod.issued:%d%H%MZ}{' AMD' if prod.is_amendment else ''}: " + " / ".join(lines)


def severe_hazards(kg: KnowledgeGraph, airport: str, at) -> List[str]:
    """Severe hazards (ontology class) observed, forecast at `at`, or reported by PIREP."""
    out = []
    for t in kg.neighbourhood(airport):
        if t.s != airport or t.p not in ("observed_phenomenon", "pirep_reports", "forecast_phenomenon"):
            continue
        if t.p == "forecast_phenomenon" and not t.holds_at(pd.Timestamp(at)):
            continue
        if any(is_a(t.o, s) for s in SEVERE):
            out.append(t.o)
    return sorted(set(out))


def hazards_by_airport(kg: KnowledgeGraph, at) -> Dict[str, List[str]]:
    return {st: severe_hazards(kg, st, at) for st in C.STATIONS}
