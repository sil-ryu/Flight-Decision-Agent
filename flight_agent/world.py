"""Which world are we in?  The simulator's landing rule, strict (the original) or realistic (from real flights).

    strict      an approach fails whenever the latest report is below CAT I minimums (200 ft / 0.5 SM) or shows
                freezing precipitation (the original simulator; FLIGHT_WORLD unset or "strict")
    realistic   below CAT I or in freezing precipitation, an approach succeeds if real flights landed while that
                report was the latest one (processed/airport_availability.parquet, from the BTS records); fails if
                flights were due and none landed; and, with no traffic in the window, succeeds with the airport's
                learned relative availability, decided by a draw that depends only on (airport, report time), so
                every agent and the oracle see the same outcome (common random numbers).  Before the table, a
                no-traffic window takes the status of the nearest window with traffic in the same bad-weather
                spell, at most 2 hours away (persistence; data/availability.py)

In both worlds the crosswind limit and the other rules are unchanged, and a report at or above CAT I minimums without
freezing precipitation allows a landing.

Each world also has its own rule book (when may an approach be STARTED; W6):
    strict      only at or above CAT I minimums and never in freezing precipitation (the original rules)
    realistic   the regulations as they are (14 CFR 121.651 tests visibility/RVR only, no ceiling; no rule bans landing
                in freezing precipitation): an approach may be started while the reported visibility is at least the
                airport's lowest published minimum - 1/8 SM at airports with CAT III approaches (600-700 ft RVR) and
                1/4 SM at the others (SA CAT I/II, 1,200-1,400 ft RVR); see research_notes/ and the literature review
In both, a severe-icing pilot report bans the approach.
"""
from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from typing import Optional

import numpy as np
import pandas as pd

from . import config as C

PRIOR_WEIGHT = 20.0          # windows of pseudo-evidence pulling an airport toward the pooled rate


def name() -> str:
    w = os.getenv("FLIGHT_WORLD", "strict").strip().lower()
    if w not in ("strict", "realistic"):
        raise ValueError(f"FLIGHT_WORLD must be strict or realistic, not {w!r}")
    return w


# lowest visibility (statute miles) at which an approach may be started in the realistic world: the airport's lowest
# published RVR (FAA charts, research_notes/Realistic landing rules from real flights/), converted to the coarse METAR
# visibility steps (1/16, 1/8, 1/4 SM).  Low minima that need the tower open (PVD, ORH, ISP, ACK) are not modelled.
CAT3_AIRPORTS = ("KBOS", "KJFK", "KEWR", "KBDL", "KORH", "KPVD", "KMHT")      # 600-700 ft RVR
VIS_FLOOR_SM = {st: (0.125 if st in CAT3_AIRPORTS else 0.25) for st in C.STATIONS}


def _vis(metar) -> float:
    v = metar["vis"]
    return 10.0 if v is None or pd.isna(v) else float(v)


def rule_percepts(station: str, metar: Optional[pd.Series], world: Optional[str] = None) -> tuple:
    """(observation above the world's minimums, freezing precipitation bans the approach) for the rule book."""
    if metar is None:
        return False, False
    if (world or name()) == "strict":
        return (not bool(metar["below_mins"])), int(metar["precip"]) == 3
    return _vis(metar) >= VIS_FLOOR_SM[station] - 0.01, False


def weather_permits(station: str, metar: Optional[pd.Series], world: Optional[str] = None) -> bool:
    """The rule book's weather test: may an approach be started on this report? (PIREPs are checked separately.)"""
    above, fz_ban = rule_percepts(station, metar, world)
    return above and not fz_ban


def approach_permitted(store, station: str, t, cfg=None, world: Optional[str] = None,
                       fuel_min: Optional[float] = None) -> bool:
    """The whole rule book (W6): the world's weather test on the latest report, no severe-icing pilot report, and
    (when the fuel is given) fuel for a possible missed approach - one holding circuit - before the approach."""
    cfg = cfg or C.AgentConfig()
    if fuel_min is not None and fuel_min < cfg.hold_step_min:
        return False
    if not weather_permits(station, store.latest_metar(station, t), world):
        return False
    p = store.pireps_near(station, t, cfg.pirep_radius_nm, cfg.pirep_window_h, cfg.pirep_max_alt_ft)
    return not bool(len(p) and (p["icing"].fillna(0) >= 3).any())


def condition(below_mins: bool, freezing: bool) -> str:
    return ("BLM" if below_mins else "ok") + ("+FZ" if freezing else "")


def relative_availability(av: pd.DataFrame, before=None, prior_weight: float = PRIOR_WEIGHT) -> dict:
    """P(open | airport, condition) / P(open | airport, ok), from windows in which flights were due, before `before`.

    Dividing by the airport's rate in ordinary weather removes the windows that look closed only because the due
    flights were late.  Each airport is shrunk toward the pooled rate of its condition (Laplace-smoothed)."""
    a = av[av["n_due"] > 0]
    if before is not None:
        a = a[a["time"] < pd.Timestamp(before)]
    a = a.assign(cond=[condition(b, f) for b, f in zip(a["below_mins"], a["freezing"])])
    pooled = a.groupby("cond")["open"].agg(["sum", "count"])
    p_pool = ((pooled["sum"] + 1) / (pooled["count"] + 2)).to_dict()
    g = a.groupby(["station", "cond"])["open"].agg(["sum", "count"])
    out = {}
    for st in C.STATIONS:
        base_n = g.loc[(st, "ok")] if (st, "ok") in g.index else None
        base = ((base_n["sum"] + prior_weight * p_pool["ok"]) / (base_n["count"] + prior_weight)
                if base_n is not None else p_pool["ok"])
        for cond in ("BLM", "BLM+FZ", "ok+FZ"):
            # the prior is the POOLED RELATIVE rate applied to this airport's ordinary-weather rate, so an airport
            # with no traffic in a condition gets the pooled relative availability (not a ratio pushed to 1)
            rel_pool = p_pool.get(cond, p_pool.get("BLM", 0.5)) / p_pool["ok"]
            parent = min(1.0, rel_pool * base)
            if (st, cond) in g.index:
                n = g.loc[(st, cond)]
                p = (n["sum"] + prior_weight * parent) / (n["count"] + prior_weight)
            else:
                p = parent
            out[(st, cond)] = float(min(1.0, p / max(base, 1e-6)))
    return out


@lru_cache(maxsize=1)
def _availability() -> pd.DataFrame:
    p = C.PROCESSED / "airport_availability.parquet"
    if not p.exists():
        raise FileNotFoundError(f"{p} is missing: run python -m flight_agent.data.availability (needs the BTS records)")
    cols = ["station", "time", "below_mins", "freezing", "n_land", "n_due", "open"]
    if persistence():
        cols.append("open_inferred")
    return pd.read_parquet(p, columns=cols)


def persistence() -> bool:
    """Simulator: decide no-traffic windows from the nearest observed window of the same bad-weather spell
    (availability.open_inferred) before falling back to the table.  FLIGHT_WORLD_PERSISTENCE=0 switches it off."""
    return os.getenv("FLIGHT_WORLD_PERSISTENCE", "1") != "0"


@lru_cache(maxsize=1)
def _index() -> dict:
    av = _availability()
    inf = av["open_inferred"] if "open_inferred" in av else pd.Series(pd.NA, index=av.index, dtype="boolean")
    return {(s, t): (int(nl), int(nd), None if pd.isna(i) else bool(i)) for s, t, nl, nd, i in
            zip(av["station"], av["time"], av["n_land"], av["n_due"], inf)}


@lru_cache(maxsize=1)
def learned_table() -> dict:
    """What the AGENT knows: the same relative availability, learned only from windows before TRAIN_END."""
    return relative_availability(_availability(), before=C.TRAIN_END)


@lru_cache(maxsize=1)
def _world_table() -> dict:
    return relative_availability(_availability())          # the world itself: all months


def draw(station: str, report_time) -> float:
    """A uniform number fixed by (airport, report time): the same for every agent and for the oracle."""
    h = hashlib.sha256(f"{station}|{pd.Timestamp(report_time):%Y-%m-%d %H:%M}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64


def realistic_open(station: str, metar: pd.Series) -> bool:
    """Realistic world: could an aircraft land while this (below CAT I or freezing) report was the latest?"""
    n_land, n_due, inferred = _index().get((station, pd.Timestamp(metar["time"])), (0, 0, None))
    if n_land > 0:
        return True
    if n_due > 0:
        return False
    if inferred is not None:
        return inferred
    cond = condition(bool(metar["below_mins"]), int(metar["precip"]) == 3)
    return draw(station, metar["time"]) < min(1.0, fallback_scale() * _world_table()[(station, cond)])


def fallback_scale() -> float:
    """Stress test of the simulator: FLIGHT_WORLD_FALLBACK_SCALE multiplies the no-traffic availability (default 1)."""
    return float(os.getenv("FLIGHT_WORLD_FALLBACK_SCALE", "1"))


def approach_allowed_by_weather(station: str, metar: Optional[pd.Series], world: Optional[str] = None) -> bool:
    """The simulator's weather test (crosswind is checked separately)."""
    if metar is None:
        return False
    legal = not bool(metar["below_mins"]) and int(metar["precip"]) != 3
    if legal:
        return True
    if (world or name()) == "strict":
        return False
    return realistic_open(station, metar)
