"""Real flights (BTS on-time records): what the weather does to arrivals, learned and tested on real months.

The professor's real-data pointer: estimate P(outcome | weather) from the public BTS records and test it on
months that were not used.  Every flight scheduled to arrive at one of our 12 airports in Nov-Mar of the
winters 2015-16 to 2025-26 (processed/bts_arrivals.parquet, built by flight_agent.data.fetch_bts) is joined
to the destination's latest weather report at the scheduled arrival time (at most 2 h old).

Outcomes, for flights that operated (not cancelled):
    diverted        the flight landed somewhere else
    delay15         arrived 15 min or more late (flights that reached the destination)
    airborne15      airborne 15 min or more longer than the route's median in the training months: holding

Models (Week 10: probability tables learned by counting, with Laplace smoothing), fitted on the months before
each test period and scored on the test months (the same rolling-origin periods as the agent):
    climatology       one rate
    weather           P(y | category, freezing precipitation)
    weather+airport   P(y | airport, category, freezing), shrunk toward the weather table (prior weight 20)

The simulator's rules against real landings (simcheck): how many real flights landed while the destination's
latest report was below CAT I minimums or reported freezing precipitation; the simulator fails every such approach.

Then the agent against what real flights did: at every (airport, 15-min slot) of the headline test months in
which a real flight was due while an approach was banned (below minimums or freezing precipitation), the
agent decides with 60 minutes of holding fuel; we compare its choice with whether the real flights diverted,
and its alternate with the airport they diverted to.

    python -m flight_agent.evaluation.bts_eval learn     (probability tables, all periods)
    python -m flight_agent.evaluation.bts_eval simcheck
    python -m flight_agent.evaluation.bts_eval agent     (headline fold models: FLIGHT_* environment)
    python -m flight_agent.evaluation.bts_eval summarize
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import pandas as pd

from .. import config as C
from .rolling import FOLDS

OUT = C.ROOT / "reports" / "bts"
BTS = C.PROCESSED / "bts_arrivals.parquet"
BLM, FRZ = C.CATEGORIES.index("BLM"), 3
OUTCOMES = ["diverted", "delay15", "airborne15"]
BTS_COLUMNS_EXTRA = ["ArrDelay", "AirTime", "Div1Airport"]          # read by the analysis besides the core columns
EPS = 1e-4


# ------------------------------------------------------------------ data
def flights(store) -> pd.DataFrame:
    b = pd.read_parquet(BTS)
    b = b[b["Dest"].isin({s[1:] for s in C.STATIONS})].copy()
    date = pd.to_datetime(b["FlightDate"])
    arr, dep = b["CRSArrTime"].astype(int), b["CRSDepTime"].astype(int)
    local = (date + pd.to_timedelta((arr // 100) % 24, unit="h") + pd.to_timedelta(arr % 100, unit="m")
             + pd.to_timedelta(((arr < dep) | (arr == 2400)).astype(int), unit="D"))
    b["sched_arr"] = (local.dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="shift_forward")
                      .dt.tz_convert("UTC").dt.tz_localize(None))
    b = b[b["sched_arr"].notna()]
    b["station"] = "K" + b["Dest"]
    m = store.metar[["station", "time", "category", "precip", "below_mins"]].sort_values("time")
    b = pd.merge_asof(b.sort_values("sched_arr"), m, left_on="sched_arr", right_on="time", by="station",
                      direction="backward", tolerance=pd.Timedelta(hours=2))
    b = b[b["category"].notna()].copy()
    b["category"] = b["category"].astype(int)
    b["freezing"] = b["precip"].eq(FRZ)
    b["banned"] = b["below_mins"].astype(bool) | b["freezing"]
    b["operated"] = b["Cancelled"].eq(0)
    b["diverted"] = b["Diverted"].eq(1).astype(float)
    b["delay15"] = np.where(b["Diverted"].eq(1), np.nan, b["ArrDel15"])
    b["day"] = b["sched_arr"].dt.strftime("%Y-%m-%d")
    return b.reset_index(drop=True)


def add_airborne(b: pd.DataFrame, train: pd.Series) -> pd.Series:
    """Airborne 15+ min longer than the route's median airborne time in the training months."""
    med = b[train & b["operated"] & b["Diverted"].eq(0)].groupby(["Origin", "Dest"])["AirTime"].median()
    ref = b[["Origin", "Dest"]].merge(med.rename("ref").reset_index(), on=["Origin", "Dest"], how="left")["ref"].to_numpy()
    ok = b["operated"] & b["Diverted"].eq(0) & b["AirTime"].notna() & ~np.isnan(ref)
    return pd.Series(np.where(ok, (b["AirTime"] - ref >= 15).astype(float), np.nan), index=b.index)


# ------------------------------------------------------------------ probability tables
def fit(train: pd.DataFrame, y: str, prior_weight: float = 20.0) -> dict:
    t = train[train[y].notna()]
    clim = (t[y].sum() + 1) / (len(t) + 2)
    g = t.groupby(["category", "freezing"])[y].agg(["sum", "count"])
    weather = ((g["sum"] + 1) / (g["count"] + 2)).to_dict()                     # Laplace
    ga = t.groupby(["station", "category", "freezing"])[y].agg(["sum", "count"])
    parent = np.array([weather.get((c, f), clim) for _, c, f in ga.index])
    airport = dict(zip(ga.index, (ga["sum"] + prior_weight * parent) / (ga["count"] + prior_weight)))
    return {"clim": clim, "weather": weather, "airport": airport}


def predict(model: dict, d: pd.DataFrame) -> dict:
    w = np.array([model["weather"].get((c, f), model["clim"]) for c, f in zip(d["category"], d["freezing"])])
    a = np.array([model["airport"].get((s, c, f), wv) for s, c, f, wv in zip(d["station"], d["category"], d["freezing"], w)])
    return {"climatology": np.full(len(d), model["clim"]), "weather": w, "weather+airport": a}


def _scores(p, y) -> dict:
    p = np.clip(p, EPS, 1 - EPS)
    return {"brier": float(np.mean((p - y) ** 2)), "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))}


def learn() -> None:
    from ..data.store import WeatherStore
    from .harness import block_bootstrap
    t0 = time.perf_counter()
    store = WeatherStore.load()
    b = flights(store)
    b = b[b["operated"]].reset_index(drop=True)
    res: dict = {"flights_operated": int(len(b)), "periods": {}}
    pooled = {y: [] for y in OUTCOMES}
    tables = {}
    for f in FOLDS:
        train = b["sched_arr"] < pd.Timestamp(f["train_end"])
        test = (b["sched_arr"] >= pd.Timestamp(f["train_end"])) & (b["sched_arr"] < pd.Timestamp(f["test_end"]))
        b["airborne15"] = add_airborne(b, train)
        per = {"train_flights": int(train.sum()), "test_flights": int(test.sum())}
        for y in OUTCOMES:
            model = fit(b[train], y)
            d = b[test & b[y].notna()]
            yy = d[y].to_numpy(float)
            pr = predict(model, d)
            sc = {k: _scores(v, yy) for k, v in pr.items()}
            ll = lambda p: -(yy * np.log(np.clip(p, EPS, 1 - EPS)) + (1 - yy) * np.log(np.clip(1 - p, EPS, 1 - EPS)))
            per[y] = {"n": int(len(d)), "rate": float(yy.mean()),
                      "rate_when_banned": float(d.loc[d["banned"], y].mean()) if d["banned"].any() else None,
                      "n_banned": int(d["banned"].sum()),
                      "scores": {k: {m: round(v, 5) for m, v in s.items()} for k, s in sc.items()},
                      # log-loss differences in thousandths (milli-nats), so the rounding of the bootstrap keeps them
                      "weather_minus_climatology_logloss_x1000": block_bootstrap(1000 * (ll(pr["weather"]) - ll(pr["climatology"])), d["day"].to_numpy()),
                      "airport_minus_weather_logloss_x1000": block_bootstrap(1000 * (ll(pr["weather+airport"]) - ll(pr["weather"])), d["day"].to_numpy()),
                      "skill_vs_climatology_%": {k: round(100 * (1 - sc[k]["log_loss"] / sc["climatology"]["log_loss"]), 2)
                                                 for k in ("weather", "weather+airport")}}
            pooled[y].append(pd.DataFrame({"fold": f["name"], "y": yy, "day": d["day"].to_numpy(),
                                           "category": d["category"].to_numpy(), "freezing": d["freezing"].to_numpy(),
                                           **{k: v for k, v in pr.items()}}))
            if f["name"] == "headline":
                tables[y] = {f"{C.CATEGORIES[c]}{' +FZ' if z else ''}": round(float(p), 4)
                             for (c, z), p in sorted(model["weather"].items())}
        res["periods"][f["name"]] = per
    rel = {}
    for y in OUTCOMES:
        d = pd.concat(pooled[y])
        d = d[d["fold"] != "headline"]
        rel[y] = {"rolling_pooled": {k: {m: round(v, 5) for m, v in _scores(d[k].to_numpy(), d["y"].to_numpy()).items()}
                                     for k in ("climatology", "weather", "weather+airport")},
                  "by_weather": [{"weather": f"{C.CATEGORIES[c]}{' +FZ' if z else ''}", "n": int(len(g)),
                                  "observed": round(float(g["y"].mean()), 4), "predicted": round(float(g["weather"].mean()), 4)}
                                 for (c, z), g in d.groupby(["category", "freezing"]) if len(g) >= 30]}
    res["pooled_rolling_folds"] = rel
    res["headline_training_tables"] = tables
    res["cancelled_by_weather"] = _cancelled(store)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "learn.json").write_text(json.dumps(res, indent=2, default=str))
    print(f"learned and scored in {time.perf_counter() - t0:.0f}s")


def _cancelled(store) -> list:
    b = flights(store)
    return [{"weather": f"{C.CATEGORIES[c]}{' +FZ' if z else ''}", "n": int(len(g)),
             "cancelled": round(float(g["Cancelled"].mean()), 4)}
            for (c, z), g in b.groupby(["category", "freezing"]) if len(g) >= 30]


# ------------------------------------------------------------------ the simulator's rules against real landings
def _kind(wx: str) -> str:
    wx = str(wx)
    return "freezing rain" if "FZRA" in wx else "freezing drizzle" if "FZDZ" in wx else "ice pellets" if "PL" in wx else "other"


def simcheck() -> None:
    """Did real flights land while the latest report was below CAT I minimums, or reported freezing precipitation?
    The simulator fails every such approach."""
    from ..data.store import WeatherStore
    store = WeatherStore.load()
    b = flights(store)
    m = store.metar[["station", "time", "category", "precip", "below_mins", "vis", "ceiling", "wxcodes"]].sort_values("time")
    land = b[b["operated"] & b["Diverted"].eq(0) & b["ArrDelay"].notna()].copy()
    land["wheels_on"] = land["sched_arr"] + pd.to_timedelta(land["ArrDelay"] - land["TaxiIn"].fillna(0), unit="m")
    land = pd.merge_asof(land.sort_values("wheels_on"), m.add_suffix("_on"), left_on="wheels_on", right_on="time_on",
                         left_by="station", right_by="station_on", direction="backward", tolerance=pd.Timedelta(hours=2))
    land = land[land["category_on"].notna()]
    blm = land["below_mins_on"].astype(bool)
    frz = land["precip_on"].eq(FRZ)
    res = {"landings_with_a_report": int(len(land)),
           "landed_under_below_minimums_report": int(blm.sum()),
           "below_minimums_landings_by_airport": land[blm].groupby("Dest").size().sort_values(ascending=False).to_dict(),
           "visibility_sm_at_those_landings": {k: round(float(v), 2) for k, v in land.loc[blm, "vis_on"].describe().items()},
           "landed_under_freezing_report": int(frz.sum()),
           "freezing_landings_by_kind": land[frz]["wxcodes_on"].map(_kind).value_counts().to_dict(),
           "freezing_landings_by_airport": land[frz].groupby("Dest").size().sort_values(ascending=False).to_dict()}
    # flights scheduled while the report showed freezing precipitation / below minimums: what happened to them
    for name, mask in [("scheduled_into_freezing", b["freezing"]), ("scheduled_below_minimums", b["below_mins"].astype(bool)),
                       ("scheduled_otherwise", ~b["banned"])]:
        g = b[mask]
        op = g[g["operated"]]
        res[name] = {"flights": int(len(g)), "cancelled_%": round(100 * float((~g["operated"]).mean()), 2),
                     "diverted_%_of_operated": round(100 * float(op["diverted"].mean()), 2),
                     "landed_%_of_operated": round(100 * float(1 - op["diverted"].mean()), 2)}
        if name == "scheduled_into_freezing":
            k = g.merge(m.rename(columns={"time": "t"})[["station", "t", "wxcodes"]], left_on=["station", "time"],
                        right_on=["station", "t"], how="left")["wxcodes"].map(_kind)
            res[name]["by_kind"] = {kind: {"flights": int((k == kind).sum()),
                                           "diverted_%_of_operated": round(100 * float(g[(k == kind).to_numpy() & g["operated"].to_numpy()]["diverted"].mean()), 2)}
                                    for kind in ("freezing rain", "freezing drizzle", "ice pellets") if (k == kind).sum()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "simulator_check.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res, indent=1))


# ------------------------------------------------------------------ the agent against real flights
def agent() -> None:
    from ..agent import FlightDecisionAgent, FlightSituation
    from ..data.store import WeatherStore
    from .harness import log_test_look
    store = WeatherStore.load()
    b = flights(store)
    f = next(x for x in FOLDS if x["name"] == C.REPORTS.name)
    b = b[b["operated"] & b["banned"] & (b["sched_arr"] >= pd.Timestamp(f["train_end"]))
          & (b["sched_arr"] < pd.Timestamp(f["test_end"]))].copy()
    b["slot"] = b["sched_arr"].dt.floor("15min")
    ag = FlightDecisionAgent(store)
    rows, t0 = [], time.perf_counter()
    for (st, slot), g in b.groupby(["station", "slot"]):
        d = ag.decide(FlightSituation(st, slot, holding_fuel_min=60))
        alt = d.alternate or d.details.get("route", {}).get("alternate")
        div = g[g["Diverted"].eq(1)]
        rows.append({"station": st, "slot": slot, "day": slot.strftime("%Y-%m-%d"), "freezing": bool(g["freezing"].any()),
                     "agent_action": d.action, "agent_alternate": alt,
                     "agent_p_land_if_hold": d.details["decision_model"]["outcomes"].get("HOLD", {}).get("p_land_destination"),
                     "flights": int(len(g)), "diverted": int(len(div)),
                     "diverted_to": ";".join(div["Div1Airport"].dropna().astype(str)),
                     "delay_min_landed": float(g.loc[g["Diverted"].eq(0), "ArrDelay"].mean()) if g["Diverted"].eq(0).any() else None})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / f"agent_vs_real_{f['name']}.csv", index=False)
    log_test_look("agent vs real BTS flights when an approach was banned",
                  {"episodes": str(OUT / f"agent_vs_real_{f['name']}.csv"), "agents": ["utility-based (full agent)"],
                   "note": f"fold {f['name']}; real flights from BTS"})
    print(f"{len(rows)} situations ({len(b)} real flights) in {time.perf_counter() - t0:.0f}s")


def summarize() -> None:
    res = json.loads((OUT / "learn.json").read_text())
    if (OUT / "simulator_check.json").exists():
        res["simulator_check"] = json.loads((OUT / "simulator_check.json").read_text())
    p = OUT / "agent_vs_real_headline.csv"
    if p.exists():
        a = pd.read_csv(p)
        a["any_diverted"] = a["diverted"] > 0
        a["share_diverted"] = a["diverted"] / a["flights"]
        out = {"situations": int(len(a)), "real_flights": int(a["flights"].sum()),
               "real_flights_diverted": int(a["diverted"].sum()),
               "agent_actions": a["agent_action"].value_counts().to_dict(),
               "real_share_diverted_by_agent_action": {
                   k: {"situations": int(len(g)), "flights": int(g["flights"].sum()),
                       "share_of_flights_diverted": round(float(g["diverted"].sum() / g["flights"].sum()), 3)}
                   for k, g in a.groupby("agent_action")}}
        hd = a[a["agent_action"].isin(["HOLD", "DIVERT"])]
        if hd["agent_action"].nunique() == 2:
            out["divert_minus_hold_share"] = round(float(hd.loc[hd.agent_action.eq("DIVERT"), "share_diverted"].mean()
                                                         - hd.loc[hd.agent_action.eq("HOLD"), "share_diverted"].mean()), 3)
        dv = a[a["agent_action"].eq("DIVERT") & (a["diverted"] > 0)]
        if len(dv):
            match = [alt in str(to).split(";") for alt, to in zip(dv["agent_alternate"].str[1:], dv["diverted_to"])]
            out["agent_alternate_among_real_diversion_airports_%"] = round(100 * float(np.mean(match)), 1)
            out["n_situations_for_alternate_match"] = int(len(dv))
        allto = pd.Series(";".join(a["diverted_to"].fillna("")).split(";"))
        out["real_diversion_airports_top"] = allto[allto != ""].value_counts().head(8).to_dict()
        lp = a[a["agent_p_land_if_hold"].notna()]
        if len(lp) >= 10:
            out["agent_p_land_if_hold_vs_real_landed_share"] = {
                "mean_p": round(float(lp["agent_p_land_if_hold"].mean()), 3),
                "real_landed_share": round(float(1 - lp["diverted"].sum() / lp["flights"].sum()), 3)}
        res["agent_vs_real_headline"] = out
    (OUT / "summary.json").write_text(json.dumps(res, indent=2, default=str))
    (OUT / "summary.md").write_text(to_markdown(res), encoding="utf-8")
    print(to_markdown(res))


def to_markdown(res: dict) -> str:
    L = ["# Real flights (BTS): diversions, delays and holding against the weather", "",
         f"{res['flights_operated']:,} operated flights scheduled to arrive at the 12 airports (Nov-Mar, 2015-16 to 2025-26), "
         "joined to the destination's latest weather report at the scheduled arrival time.", ""]
    for y in OUTCOMES:
        L += [f"## {y}", "", "| Period | test flights | rate | rate when an approach is banned | log-loss climatology | weather | weather+airport | weather minus climatology, x1000 [95% CI] |",
              "|---|---|---|---|---|---|---|---|"]
        for name, per in res["periods"].items():
            s, d = per[y]["scores"], per[y]["weather_minus_climatology_logloss_x1000"]
            rb = per[y]["rate_when_banned"]
            L.append(f"| {name} | {per[y]['n']:,} | {per[y]['rate']:.4f} | {'' if rb is None else f'{rb:.3f}'} ({per[y]['n_banned']:,}) | "
                     f"{s['climatology']['log_loss']:.4f} | {s['weather']['log_loss']:.4f} | {s['weather+airport']['log_loss']:.4f} | "
                     f"{d['mean']:+.2f} [{d['ci95'][0]:+.2f}, {d['ci95'][1]:+.2f}] |")
        L += ["", "Pooled rolling folds, observed vs predicted by weather:", "",
              "| weather | n | observed | predicted |", "|---|---|---|---|"]
        L += [f"| {r['weather']} | {r['n']:,} | {r['observed']} | {r['predicted']} |" for r in res["pooled_rolling_folds"][y]["by_weather"]]
        L.append("")
    if "simulator_check" in res:
        L += ["## The simulator's rules against real landings", "", "```", json.dumps(res["simulator_check"], indent=1), "```", ""]
    if "agent_vs_real_headline" in res:
        a = res["agent_vs_real_headline"]
        L += ["## The agent against real flights (headline months, approach banned at the scheduled arrival)", "",
              "```", json.dumps(a, indent=1), "```", ""]
    return "\n".join(L)


if __name__ == "__main__":
    {"learn": learn, "simcheck": simcheck, "agent": agent, "summarize": summarize}[sys.argv[1]]()
