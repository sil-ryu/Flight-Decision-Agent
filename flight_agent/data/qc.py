"""Per-winter data-quality tables and break checks (action-plan item 3).

Adding winters only helps if every winter measures the same thing.  For each station and winter
(Nov-Mar) this reports coverage, missing fields, the flight-category mix, freezing precipitation,
TAF and PIREP counts and the number of plausibility corrections.  It then flags station-winters
that look unlike the same station's other winters:

* coverage: fewer than 90 % of hours have a report at most 90 min old;
* missing visibility or sky cover in more than 5 % of reports;
* category shift: the share of LIFR-or-below hours is more than 3.5 robust standard deviations
  (median absolute deviation) from the station's other winters; this may be real weather, so it
  is a prompt to look, not a reason to drop data;
* TAF or PIREP count below half the station's (or region's) median winter.

    python -m flight_agent.data.qc          -> reports/data_qc_by_winter.csv / .md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config as C

LIFR = C.CAT_INDEX["LIFR"]
BLM = C.CAT_INDEX["BLM"]


def _robust_z(x: pd.Series) -> pd.Series:
    """Leave-one-out robust z-score of each value against the others."""
    out = {}
    for k, v in x.items():
        rest = x.drop(k)
        med = rest.median()
        mad = 1.4826 * (rest - med).abs().median()
        out[k] = (v - med) / max(mad, 0.01)
    return pd.Series(out)


def station_winter_table(store, raw: pd.DataFrame, fixes: pd.DataFrame) -> pd.DataFrame:
    raw = raw.assign(station="K" + raw["station"].astype(str), time=pd.to_datetime(raw["valid"]))
    raw["winter"] = [C.winter_of(t) for t in raw["time"]]
    m = store.metar.assign(winter=[C.winter_of(t) for t in store.metar["time"]])
    fixes = fixes.assign(station="K" + fixes["station"].astype(str),
                         winter=[C.winter_of(t) for t in pd.to_datetime(fixes["valid"])])
    pir = store.pireps.assign(winter=[C.winter_of(t) for t in store.pireps["time"]])
    rows = []
    for st in C.STATIONS:
        hourly = store.hourly_categories(st)
        taf_w = pd.Series([C.winter_of(p.issued) for p in store.tafs.get(st, [])]).value_counts()
        for w, g in m[m["station"] == st].groupby("winter"):
            hours = pd.date_range(f"{w}-11-01", f"{w + 1}-04-01", freq="h", inclusive="left")
            h = hourly.reindex(hours)
            r = raw[(raw["station"] == st) & (raw["winter"] == w)]
            rows.append({
                "station": st, "winter": f"{w}-{(w + 1) % 100:02d}", "w": w,
                "metars": len(g),
                "coverage_%": round(100 * h.notna().mean(), 1),
                "missing_vis_%": round(100 * r["vsby"].isna().mean(), 2),
                "missing_sky_%": round(100 * r["skyc1"].isna().mean(), 2),
                **{f"{c}_%": round(100 * (h == i).sum() / max(h.notna().sum(), 1), 2)
                   for i, c in enumerate(C.CATEGORIES)},
                "lifr_or_below_%": round(100 * (h >= LIFR).sum() / max(h.notna().sum(), 1), 2),
                "freezing_precip_reports": int((g["precip"] == 3).sum()),
                "taf_products": int(taf_w.get(w, 0)),
                "plausibility_fixes": int(((fixes["station"] == st) & (fixes["winter"] == w)).sum()),
            })
    t = pd.DataFrame(rows)
    pw = pir.groupby("winter").size()
    t["pireps_region"] = t["w"].map(pw).fillna(0).astype(int)
    return t


def flag(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    t["z_lifr_or_below"] = np.nan
    flags = {i: [] for i in t.index}
    for st, g in t.groupby("station"):
        if len(g) >= 4:
            z = _robust_z(g["lifr_or_below_%"])
            t.loc[z.index, "z_lifr_or_below"] = z.round(2)
            for i, v in z.items():
                if abs(v) > 3.5:
                    flags[i].append(f"category shift (z={v:+.1f})")
        med_taf = g["taf_products"].median()
        for i, r in g.iterrows():
            if r["taf_products"] < 0.5 * med_taf:
                flags[i].append(f"few TAFs ({r['taf_products']} vs median {med_taf:.0f})")
    med_pir = t.drop_duplicates("w")["pireps_region"].median()
    for i, r in t.iterrows():
        if r["coverage_%"] < 90:
            flags[i].append(f"coverage {r['coverage_%']}%")
        if r["missing_vis_%"] > 5:
            flags[i].append(f"missing visibility {r['missing_vis_%']}%")
        if r["missing_sky_%"] > 5:
            flags[i].append(f"missing sky cover {r['missing_sky_%']}%")
        if r["pireps_region"] < 0.5 * med_pir:
            flags[i].append(f"few PIREPs in region ({r['pireps_region']} vs median {med_pir:.0f})")
    t["flags"] = ["; ".join(flags[i]) for i in t.index]
    return t


def winter_summary(t: pd.DataFrame) -> pd.DataFrame:
    g = t.groupby("winter")
    return pd.DataFrame({
        "stations": g.size(),
        "METARs": g["metars"].sum(),
        "coverage % (mean)": g["coverage_%"].mean().round(1),
        "missing vis % (mean)": g["missing_vis_%"].mean().round(2),
        "LIFR or below % (mean)": g["lifr_or_below_%"].mean().round(2),
        "BLM % (mean)": g["BLM_%"].mean().round(2),
        "freezing-precip reports": g["freezing_precip_reports"].sum(),
        "TAF products": g["taf_products"].sum(),
        "PIREPs (region)": g["pireps_region"].first(),
        "plausibility fixes": g["plausibility_fixes"].sum(),
        "flagged stations": g["flags"].apply(lambda s: int((s != "").sum())),
    }).reset_index()


def to_markdown(summary: pd.DataFrame, t: pd.DataFrame) -> str:
    def md(df):
        cols = list(df.columns)
        lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        lines += ["| " + " | ".join(f"{v:,}" if isinstance(v, (int, np.integer)) else str(v) for v in r) + " |"
                  for r in df.itertuples(index=False)]
        return "\n".join(lines)

    flagged = t[t["flags"] != ""][["station", "winter", "coverage_%", "lifr_or_below_%", "taf_products", "flags"]]
    out = ["# Data quality by winter (Nov-Mar)", "",
           "Generated by `python -m flight_agent.data.qc` from the raw IEM files after the documented "
           "corrections (`data/metar_fixes.py`). Coverage = share of hours with a METAR at most 90 min old. "
           "Category shares are of covered hours. Full per-station table: `reports/data_qc_by_winter.csv`.", "",
           md(summary), "", "## Flagged station-winters", ""]
    if flagged.empty:
        out.append("None.")
    else:
        out += ["A flag is a prompt to look, not an automatic exclusion. A category shift can be real weather.", "",
                md(flagged)]
    return "\n".join(out) + "\n"


def main():
    from .store import WeatherStore, load_raw_metar
    store = WeatherStore.load()
    raw, fixes = load_raw_metar()
    t = flag(station_winter_table(store, raw, fixes))
    s = winter_summary(t)
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    t.drop(columns="w").to_csv(C.REPORTS / "data_qc_by_winter.csv", index=False)
    (C.REPORTS / "data_qc_by_winter.md").write_text(to_markdown(s, t), encoding="utf-8")
    print(to_markdown(s, t))


if __name__ == "__main__":
    main()
