"""Was the airport open?  Airport availability per weather report, from real landings (BTS).

For every METAR at our 12 airports, the report's window runs from its time to the next report at that station
(at most 90 minutes, the age after which the simulator ignores a report).  In that window we count
    n_land     real flights whose touchdown falls in the window: the recorded wheels-on time (local, converted to UTC
               and placed on the day nearest to scheduled arrival + arrival delay - taxi-in, which is used when
               wheels-on is missing)
    n_due      operated flights scheduled to arrive in the window (landed or diverted)
    n_div      of those, flights that diverted
    n_cancel   flights scheduled to arrive in the window that were cancelled (kept apart: a cancelled flight never
               tried, so it says nothing about whether an aircraft could land; see the literature review)
A window with n_land > 0 was open: real aircraft landed while that report was the latest one.

    open_inferred  for a below-CAT-I or freezing window with no scheduled traffic (mostly at night): the status of the
                   nearest window with traffic in the same spell of such reports, at most 2 hours away (weather
                   persists, W11); missing when there is none, and then the simulator falls back to its table

    python -m flight_agent.data.availability           -> processed/airport_availability.parquet
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from .. import config as C

OUT = C.PROCESSED / "airport_availability.parquet"
MAX_WINDOW_MIN = 90
PERSIST_MIN = 120


def infer_from_spell(m: pd.DataFrame, max_gap_min: float = PERSIST_MIN) -> pd.Series:
    """open/closed of no-traffic non-legal windows, borrowed from the nearest observed window in the same spell."""
    out = pd.Series(pd.NA, index=m.index, dtype="boolean")
    nonlegal = m["below_mins"].astype(bool) | m["freezing"].astype(bool)
    for _, g in m.groupby("station"):
        nl = nonlegal.loc[g.index]
        spell = (nl != nl.shift()).cumsum()
        g = g.assign(spell=spell.to_numpy(), nl=nl.to_numpy())
        g = g[g["nl"]]
        obs = g[g["n_due"] > 0][["time", "spell", "open"]].sort_values("time")
        need = g[g["n_due"] == 0][["time", "spell"]].sort_values("time").reset_index()
        if not len(obs) or not len(need):
            continue
        tol = pd.Timedelta(minutes=max_gap_min)
        o = obs.rename(columns={"time": "t_obs"})
        back = pd.merge_asof(need, o, left_on="time", right_on="t_obs", by="spell", direction="backward", tolerance=tol)
        fwd = pd.merge_asof(need, o, left_on="time", right_on="t_obs", by="spell", direction="forward", tolerance=tol)
        db = (back["time"] - back["t_obs"]).abs()
        df = (fwd["t_obs"] - fwd["time"]).abs()
        use_fwd = back["t_obs"].isna() | (fwd["t_obs"].notna() & (df < db))
        val = back["open"].where(~use_fwd, fwd["open"])
        ok = val.notna()
        out.loc[need.loc[ok, "index"].to_numpy()] = val[ok].astype(bool).to_numpy()
    return out


def _touchdowns(flights: pd.DataFrame) -> pd.DataFrame:
    f = flights[flights["operated"] & flights["Diverted"].eq(0) & flights["ArrDelay"].notna()]
    est = f["sched_arr"] + pd.to_timedelta(f["ArrDelay"] - f["TaxiIn"].fillna(0), unit="m")
    won = pd.to_numeric(f["WheelsOn"], errors="coerce")
    est_local = est.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
    base = est_local.dt.normalize() + pd.to_timedelta((won // 100) % 24, unit="h") + pd.to_timedelta(won % 100, unit="m")
    # the wheels-on clock time on the calendar day (before, of, after) that lies nearest to the estimate
    cands = [base + pd.Timedelta(days=d) for d in (-1, 0, 1)]
    gap = np.stack([np.abs((c - est_local).dt.total_seconds().to_numpy()) for c in cands])
    pick = np.nanargmin(np.where(np.isnan(gap), np.inf, gap), axis=0)
    local = pd.Series(np.choose(pick, [c.to_numpy() for c in cands]), index=f.index)
    utc = (local.dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="shift_forward")
           .dt.tz_convert("UTC").dt.tz_localize(None))
    ok = won.notna() & utc.notna() & (np.abs((utc - est).dt.total_seconds()) <= 3 * 3600)
    t = utc.where(ok, est)
    return pd.DataFrame({"station": f["station"].to_numpy(), "t": t.to_numpy()})


def _count_in_windows(win: pd.DataFrame, events: pd.DataFrame) -> np.ndarray:
    """Number of events of the same station with time in [time, end) of each window."""
    out = np.zeros(len(win), dtype=np.int32)
    for st, w in win.groupby("station"):
        ev = np.sort(events.loc[events["station"] == st, "t"].to_numpy())
        lo = np.searchsorted(ev, w["time"].to_numpy(), side="left")
        hi = np.searchsorted(ev, w["end"].to_numpy(), side="left")
        out[w.index.to_numpy()] = hi - lo
    return out


def build(store=None) -> pd.DataFrame:
    from ..evaluation.bts_eval import flights
    from .store import WeatherStore
    store = store or WeatherStore.load()
    m = store.metar[["station", "time", "category", "precip", "below_mins", "vis", "ceiling", "wxcodes"]] \
        .sort_values(["station", "time"]).reset_index(drop=True)
    nxt = m.groupby("station")["time"].shift(-1)
    m["end"] = nxt.where(nxt.notna(), m["time"] + pd.Timedelta(minutes=MAX_WINDOW_MIN))
    m["end"] = m[["end"]].assign(cap=m["time"] + pd.Timedelta(minutes=MAX_WINDOW_MIN)).min(axis=1)
    b = flights(store)
    m["n_land"] = _count_in_windows(m, _touchdowns(b))
    due = b[b["operated"]]
    m["n_due"] = _count_in_windows(m, pd.DataFrame({"station": due["station"].to_numpy(), "t": due["sched_arr"].to_numpy()}))
    div = due[due["Diverted"].eq(1)]
    m["n_div"] = _count_in_windows(m, pd.DataFrame({"station": div["station"].to_numpy(), "t": div["sched_arr"].to_numpy()}))
    can = b[~b["operated"]]
    m["n_cancel"] = _count_in_windows(m, pd.DataFrame({"station": can["station"].to_numpy(), "t": can["sched_arr"].to_numpy()}))
    m["freezing"] = m["precip"].eq(3)
    m["open"] = m["n_land"] > 0
    m["open_inferred"] = infer_from_spell(m)
    return m


def main():
    t = time.perf_counter()
    m = build()
    m.to_parquet(OUT, index=False)
    print(f"{len(m):,} report windows -> {OUT} ({time.perf_counter() - t:.0f}s)")


if __name__ == "__main__":
    main()
