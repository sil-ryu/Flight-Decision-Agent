"""WeatherStore: one object that loads the project data and answers time-scoped queries.

Every query takes an ``as_of`` time and only returns information that was available at
that moment (latest METAR issued <= as_of, latest TAF issued <= as_of, PIREPs reported
<= as_of).  This is what makes the historical replay (Week 1 environment, backtest) honest.

The only input is data/raw, read exactly as downloaded (never modified).  The METAR
corrections documented by the fix-errors notebook are applied in code (data/metar_fixes.py),
and every change is written to data/processed/metar_corrections_applied.csv.  Derived
tables are cached in data/processed (see reports/data_processing_log.md, section 14).
Files are found by pattern (<ICAO>_metar_*.csv, <ICAO>_taf_*.csv, pireps_*.csv), so more
winters can be added by dropping their raw downloads into the same folders.
"""
from __future__ import annotations

import ast
import bisect
import csv
import logging
import os
import pickle
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .. import config as C
from .weather import (below_minimums, ceiling_ft, flight_category, haversine_nm, state_category,
                      meets_alternate_minimums, precip_class, severity)

CACHE_VERSION = 7   # 7: BOS 2026-03-16 22:46 stray report dropped; 6: several winters; 5: built from data/raw
logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- TAF model
@dataclass
class TafGroup:
    start: pd.Timestamp
    end: pd.Timestamp
    kind: str                 # BASE | TEMPO | PROB30 | PROB40
    raw: str
    vis: float
    ceiling: float
    wx: List[str]
    wind_kt: float
    gust_kt: float
    category: int = 0
    probability: float = 1.0

    def covers(self, t: pd.Timestamp) -> bool:
        return self.start <= t < self.end


@dataclass
class TafProduct:
    station: str
    product_id: str
    issued: pd.Timestamp
    is_amendment: bool
    base: List[TafGroup] = field(default_factory=list)
    exceptions: List[TafGroup] = field(default_factory=list)

    @property
    def valid_end(self) -> pd.Timestamp:
        return self.base[-1].end if self.base else self.issued

    def prevailing(self, t: pd.Timestamp) -> Optional[TafGroup]:
        """Default reasoning (Week 9): the base FM group is the usual forecast..."""
        for g in reversed(self.base):
            if g.start <= t < g.end:
                return g
        return None

    def exceptions_at(self, t: pd.Timestamp) -> List[TafGroup]:
        """...and TEMPO / PROB groups are time-scoped exceptions that override it."""
        return [g for g in self.exceptions if g.covers(t)]


def _parse_list(s) -> list:
    if s is None or (isinstance(s, float) and np.isnan(s)) or s == "":
        return []
    try:
        v = ast.literal_eval(str(s))
        return list(v) if isinstance(v, (list, tuple)) else [v]
    except (ValueError, SyntaxError):
        return []


def _kind(ftype: str) -> str:
    if ftype in ("Observation", "Forecast"):
        return "BASE"
    if ftype == "Temporary":
        return "TEMPO"
    if ftype.startswith("Probability"):
        return "PROB" + ftype.split()[-1]
    return "BASE"


def parse_taf_file(path) -> List[TafProduct]:
    df = pd.read_csv(path)
    df["valid"] = pd.to_datetime(df["valid"])
    df["fx_valid"] = pd.to_datetime(df["fx_valid"])
    df["fx_valid_end"] = pd.to_datetime(df["fx_valid_end"])
    products: List[TafProduct] = []
    for pid, g in df.groupby("product_id", sort=False):
        g = g.sort_values("fx_valid")
        issued = g["valid"].iloc[0]
        prod = TafProduct(station=g["station"].iloc[0], product_id=pid, issued=issued,
                          is_amendment=bool(g["is_amendment"].iloc[0]))
        horizon = issued + pd.Timedelta(hours=30)
        rows = g.to_dict("records")
        base_rows = [r for r in rows if _kind(r["ftype"]) == "BASE"]
        for i, r in enumerate(base_rows):
            start = r["fx_valid"]
            end = base_rows[i + 1]["fx_valid"] if i + 1 < len(base_rows) else horizon
            prod.base.append(_group(r, start, end, "BASE"))
        for r in rows:
            k = _kind(r["ftype"])
            if k == "BASE":
                continue
            end = r["fx_valid_end"] if pd.notna(r["fx_valid_end"]) else r["fx_valid"] + pd.Timedelta(hours=4)
            grp = _group(r, r["fx_valid"], end, k)
            # exceptions inherit missing elements from the prevailing group (default)
            parent = prod.prevailing(r["fx_valid"])
            if parent is not None:
                if np.isnan(grp.vis):
                    grp.vis = parent.vis
                if not _has_sky(r):
                    grp.ceiling = parent.ceiling
            grp.category = state_category(grp.ceiling, grp.vis)
            grp.probability = {"TEMPO": 0.4, "PROB30": 0.3, "PROB40": 0.4}.get(k, 0.3)
            prod.exceptions.append(grp)
        if prod.base:
            products.append(prod)
    products.sort(key=lambda p: p.issued)
    return products


def _has_sky(r) -> bool:
    return len(_parse_list(r.get("skyc"))) > 0


def _group(r, start, end, kind) -> TafGroup:
    covers = _parse_list(r.get("skyc"))
    heights = _parse_list(r.get("skyl"))
    heights = [float(h) if h is not None else None for h in heights]
    ceil = ceiling_ft(covers, heights)
    vis = float(r["visibility"]) if pd.notna(r.get("visibility")) else float("nan")
    grp = TafGroup(start=start, end=end, kind=kind, raw=str(r.get("raw", "")),
                   vis=vis, ceiling=ceil, wx=[str(w) for w in _parse_list(r.get("presentwx"))],
                   wind_kt=float(r["sknt"]) if pd.notna(r.get("sknt")) else float("nan"),
                   gust_kt=float(r["gust"]) if pd.notna(r.get("gust")) else float("nan"))
    grp.category = state_category(ceil, vis)
    return grp


# --------------------------------------------------------------------------- store
class WeatherStore:
    def __init__(self, metar: pd.DataFrame, tafs: Dict[str, List[TafProduct]],
                 pireps: pd.DataFrame, airports: pd.DataFrame):
        self.metar = metar
        self.tafs = tafs
        self.pireps = pireps
        self.airports = airports
        self._metar_by_station = {s: g.reset_index(drop=True) for s, g in metar.groupby("station")}
        self._metar_times = {s: g["time"].values for s, g in self._metar_by_station.items()}
        self._taf_issued = {s: [p.issued for p in ps] for s, ps in tafs.items()}

    # ---------------------------------------------------------------- loading
    @classmethod
    def load(cls, rebuild: bool = False) -> "WeatherStore":
        cache = C.PROCESSED / f"store_v{CACHE_VERSION}.pkl"
        if cache.exists() and not rebuild:
            try:
                with cache.open("rb") as fh:
                    cached = pickle.load(fh)
            except (FileNotFoundError, pickle.UnpicklingError, EOFError, ImportError, AttributeError, TypeError) as exc:
                logger.warning("Rebuilding unreadable weather cache %s: %s", cache, exc)
            else:
                return cls(*cached).restricted(C.TRAIN_START)
        metar = load_metar()
        tafs = {s: load_tafs(s) for s in C.STATIONS}
        pireps = load_pireps()
        airports = load_airports()
        C.PROCESSED.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix(f".{os.getpid()}.tmp")   # one per process: parallel builders do not collide
        with open(tmp, "wb") as fh:
            pickle.dump((metar, tafs, pireps, airports), fh)
        tmp.replace(cache)                       # atomic: parallel readers never see half a file
        return cls(metar, tafs, pireps, airports).restricted(C.TRAIN_START)

    def restricted(self, start) -> "WeatherStore":
        """The same store without anything before `start` (None = unchanged).  Used for learning
        curves: every learner trains on "all data before TRAIN_END", so dropping old winters here
        shortens the training window without touching any model code."""
        if start is None:
            return self
        t0 = pd.Timestamp(start)
        return WeatherStore(self.metar[self.metar["time"] >= t0].reset_index(drop=True),
                            {s: [p for p in ps if p.issued >= t0] for s, ps in self.tafs.items()},
                            self.pireps[self.pireps["time"] >= t0].reset_index(drop=True), self.airports)

    # ---------------------------------------------------------------- METAR
    def latest_metar(self, station: str, as_of, max_age_min: float = 120) -> Optional[pd.Series]:
        as_of = pd.Timestamp(as_of)
        times = self._metar_times.get(station)
        if times is None:
            return None
        i = np.searchsorted(times, np.datetime64(as_of), side="right") - 1
        if i < 0:
            return None
        row = self._metar_by_station[station].iloc[i]
        if (as_of - row["time"]).total_seconds() / 60 > max_age_min:
            return None
        return row

    def metar_window(self, station: str, start, end) -> pd.DataFrame:
        g = self._metar_by_station[station]
        times = self._metar_times[station]
        i = np.searchsorted(times, np.datetime64(pd.Timestamp(start)), side="left")
        j = np.searchsorted(times, np.datetime64(pd.Timestamp(end)), side="right")
        return g.iloc[i:j]

    def actual_category(self, station: str, t) -> Optional[int]:
        row = self.latest_metar(station, t, max_age_min=90)
        return None if row is None else int(row["category"])

    def actual_below_minimums(self, station: str, t) -> Optional[bool]:
        row = self.latest_metar(station, t, max_age_min=90)
        return None if row is None else bool(row["below_mins"])

    @lru_cache(maxsize=64)
    def hourly_categories(self, station: str) -> pd.Series:
        """Category at each clock hour = latest report at or before that hour (<= 90 min old)."""
        g = self._metar_by_station[station].set_index("time")["category"]
        idx = pd.date_range(g.index.min().ceil("h"), g.index.max().floor("h"), freq="h")
        s = g.reindex(g.index.union(idx)).ffill(limit=None)
        last_time = pd.Series(g.index, index=g.index).reindex(g.index.union(idx)).ffill()
        s = s.loc[idx]
        age = (idx - pd.DatetimeIndex(last_time.loc[idx].values)).total_seconds() / 60
        s[age > 90] = np.nan
        return s

    # ---------------------------------------------------------------- TAF
    def latest_taf(self, station: str, as_of) -> Optional[TafProduct]:
        as_of = pd.Timestamp(as_of)
        issued = self._taf_issued.get(station, [])
        i = bisect.bisect_right(issued, as_of) - 1
        if i < 0:
            return None
        prod = self.tafs[station][i]
        if prod.valid_end <= as_of:
            return None
        return prod

    def taf_category(self, station: str, as_of, target) -> Optional[int]:
        prod = self.latest_taf(station, as_of)
        if prod is None:
            return None
        g = prod.prevailing(pd.Timestamp(target))
        return None if g is None else g.category

    def taf_worst_category(self, station: str, as_of, target) -> Optional[int]:
        prod = self.latest_taf(station, as_of)
        if prod is None:
            return None
        t = pd.Timestamp(target)
        g = prod.prevailing(t)
        if g is None:
            return None
        return max([g.category] + [e.category for e in prod.exceptions_at(t)])

    # ---------------------------------------------------------------- PIREP
    def pireps_near(self, station: str, as_of, radius_nm: float = 50, window_h: float = 2,
                    max_alt_ft: float = 12_000) -> pd.DataFrame:
        as_of = pd.Timestamp(as_of)
        lat, lon = self.coords(station)
        p = self.pireps
        lo = np.searchsorted(p["time"].values, np.datetime64(as_of - pd.Timedelta(hours=window_h)))
        hi = np.searchsorted(p["time"].values, np.datetime64(as_of), side="right")
        w = p.iloc[lo:hi]
        if w.empty:
            return w
        d = _haversine_vec(lat, lon, w["lat"].values, w["lon"].values)
        alt_ok = w["fl"].isna() | (w["fl"] <= max_alt_ft)
        return w[(d <= radius_nm) & alt_ok.values].assign(dist_nm=d[(d <= radius_nm) & alt_ok.values])

    # ---------------------------------------------------------------- airports
    def coords(self, station: str):
        r = self.airports.loc[station]
        return float(r["lat"]), float(r["lon"])

    def distance_nm(self, a: str, b: str) -> float:
        return haversine_nm(*self.coords(a), *self.coords(b))

    @property
    def period(self):
        return self.metar["time"].min(), self.metar["time"].max()


def _haversine_vec(lat, lon, lats, lons):
    r_nm = 3440.065
    p1, p2 = np.radians(lat), np.radians(lats)
    dp, dl = p2 - p1, np.radians(lons - lon)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r_nm * np.arcsin(np.sqrt(a))


# --------------------------------------------------------------------------- loaders
def _raw_files(directory, pattern: str) -> list:
    files = sorted(directory.glob(pattern))
    if not files:
        raise FileNotFoundError(f"no raw files matching {pattern} in {directory}")
    return files


def load_raw_metar(log_path=None):
    """All raw METAR files of the 12 stations, corrected (see data/metar_fixes.py)."""
    from .metar_fixes import clean, read_raw_csv
    frames = [read_raw_csv(f) for s in C.STATIONS for f in _raw_files(C.METAR_DIR, f"{s}_metar_*.csv")]
    m, log = clean(pd.concat(frames, ignore_index=True))
    if log_path is not None:
        log.to_csv(log_path, index=False)
    return m, log


def load_tafs(station: str) -> List[TafProduct]:
    products = [p for f in _raw_files(C.TAF_DIR, f"{station}_taf_*.csv") for p in parse_taf_file(f)]
    unique = {p.product_id: p for p in products}           # overlapping downloads: keep one copy
    return sorted(unique.values(), key=lambda p: p.issued)


def load_metar() -> pd.DataFrame:
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    m, _ = load_raw_metar(C.PROCESSED / "metar_corrections_applied.csv")
    m["station"] = "K" + m["station"].astype(str)
    m["time"] = pd.to_datetime(m["valid"])
    covers = m[["skyc1", "skyc2", "skyc3", "skyc4"]].values
    heights = m[["skyl1", "skyl2", "skyl3", "skyl4"]].values
    m["ceiling"] = [ceiling_ft(c, h) for c, h in zip(covers, heights)]
    m["vis"] = m["vsby"].fillna(10.0)
    m["faa_category"] = [flight_category(c, v) for c, v in zip(m["ceiling"], m["vis"])]
    m["category"] = [state_category(c, v) for c, v in zip(m["ceiling"], m["vis"])]
    m["below_mins"] = [below_minimums(c, v) for c, v in zip(m["ceiling"], m["vis"])]
    m["alt_mins_ok"] = [meets_alternate_minimums(c, v) for c, v in zip(m["ceiling"], m["vis"])]
    m["precip"] = [precip_class(w) for w in m["wxcodes"]]
    m["gust_kt"] = m["gust"].fillna(m["sknt"])
    m["source_id"] = "METAR:" + m["station"] + ":" + m["time"].dt.strftime("%Y-%m-%dT%H:%MZ")
    keep = ["station", "time", "lat", "lon", "elevation", "tmpf", "dwpf", "drct", "sknt", "gust_kt",
            "vis", "ceiling", "faa_category", "category", "below_mins", "alt_mins_ok", "precip", "wxcodes",
            "metar", "source_id"]
    return m[keep].sort_values(["station", "time"]).reset_index(drop=True)


def load_pireps() -> pd.DataFrame:
    # IEM never quotes PIREP fields (no field contains a comma), but some report texts start with a
    # double quote ("STILL IN THE SOUP" ...), which a CSV reader takes as an opening quote: QUOTE_NONE.
    p = pd.concat([pd.read_csv(f, quoting=csv.QUOTE_NONE) for f in _raw_files(C.PIREP_DIR, "pireps_*.csv")],
                  ignore_index=True)
    p["time"] = pd.to_datetime(p["VALID"].astype(str), format="%Y%m%d%H%M")
    p = p.rename(columns={"LAT": "lat", "LON": "lon", "FL": "fl", "REPORT": "report"})
    p["icing"] = p["ICING"].map(severity)
    p["turb"] = p["TURBULENCE"].map(severity)
    rep = p["report"].astype(str).str.upper()
    p["llws"] = rep.str.contains(r"LLWS|WIND ?SHEAR|\bWS\b|LOSS ON FINAL|GAIN ON FINAL", regex=True)
    p["urgent"] = p["URGENT"].astype(str).eq("T")
    # the same report is often re-broadcast in several products: keep one copy
    p = p.drop_duplicates(subset=["time", "AIRCRAFT", "lat", "lon", "fl"])
    p["source_id"] = "PIREP:" + p["time"].dt.strftime("%Y-%m-%dT%H:%MZ") + ":" + p["AIRCRAFT"].astype(str)
    p = p.sort_values("time").reset_index(drop=True)
    return p[["time", "lat", "lon", "fl", "icing", "turb", "llws", "urgent", "report", "source_id"]]


def load_airports() -> pd.DataFrame:
    a = pd.read_csv(C.AIRPORTS_FILE, usecols=["ident", "name", "latitude_deg", "longitude_deg",
                                               "elevation_ft", "municipality", "type"])
    a = a[a["ident"].isin(C.STATIONS)].set_index("ident")
    r = pd.read_csv(C.RUNWAYS_FILE, usecols=["airport_ident", "length_ft", "width_ft", "surface",
                                              "closed", "le_ident", "he_ident", "le_heading_degT"])
    r = r[r["airport_ident"].isin(C.STATIONS) & (r["closed"] == 0)]
    longest = r.groupby("airport_ident")["length_ft"].max()
    rwy_list = r.groupby("airport_ident").apply(
        lambda g: [f"{x}/{y} {int(l) if pd.notna(l) else '?'}ft"
                   for x, y, l in zip(g["le_ident"], g["he_ident"], g["length_ft"])],
        include_groups=False)
    headings = r.groupby("airport_ident")["le_heading_degT"].apply(
        lambda s: [float(h) % 180 for h in s.dropna()])
    a = a.assign(lat=a["latitude_deg"], lon=a["longitude_deg"],
                 longest_rwy_ft=longest, runways=rwy_list, rwy_headings=headings)
    a["source_id"] = "OURAIRPORTS:" + a.index
    return a[["name", "municipality", "type", "lat", "lon", "elevation_ft",
              "longest_rwy_ft", "runways", "rwy_headings", "source_id"]]
