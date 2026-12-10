"""Corrections applied to the raw IEM METAR files (dataset/data/raw/metar/*.csv).

The agent reads the raw files directly.  Two layers of cleaning happen in code:

1. KNOWN_FIXES - the report-by-report corrections found and documented by the notebook
   `metar_02_errors.ipynb` (earlier `1.0-gs-metar-fix-errors.ipynb`; see dataset/reports/data_processing_log.md,
   section 1).
   Each one was checked against the raw METAR text.  Applying them to the raw files
   reproduces data/interim/metar_fixed.parquet exactly.
2. plausibility_checks - generic range rules, so that raw files added later (more
   winters) are also screened: an impossible value is set to missing (never guessed) and
   logged.  On the 2025-26 files they change nothing beyond KNOWN_FIXES.

Every change is returned as a log row (station, valid, column, old, new, reason).
"""
from __future__ import annotations

from typing import List, Tuple

import numpy as np
import pandas as pd

NA = None
DROP = "__drop__"

# (station, valid, column, new value, reason)   - from the fix-errors notebook
KNOWN_FIXES: List[Tuple[str, str, str, object, str]] = [
    ("ORH", "2026-03-21 16:54", "sknt", 10.0, "typo in COR wind group 310101G25KT -> 31010G25KT"),
    ("ORH", "2026-03-21 16:54", "feel", 40.55, "recalculated after sknt fix"),
    ("ALB", "2025-11-19 21:51", "alti", 30.21, "typo A2021 -> A3021 (neighbours 30.21/30.22)"),
    ("ALB", "2025-11-19 21:51", "mslp", 1023.5, "taken from SLP235 in the same report"),
    ("LGA", "2026-03-12 07:20", "vsby", 2.5, "typo in COR report 62 1/2SM -> 2 1/2SM"),
    *[(("BOS", t, c, NA, "broken remark PK WND 020121/1715"))
      for t in ("2026-02-23 17:37", "2026-02-23 17:46", "2026-02-23 17:54")
      for c in ("peak_wind_gust", "peak_wind_drct", "peak_wind_time")],
    ("ORH", "2026-03-20 16:54", "dwpf", 32.0, "T-group typo; main group 09/00 -> dew point 0 C"),
    ("ORH", "2026-03-20 16:54", "relh", 53.67, "recalculated after dwpf fix"),
    ("ISP", "2026-01-01 13:56", "tmpf", 27.0, "COR text M03/M10, T10281100 -> -2.8 C"),
    ("ISP", "2026-01-01 13:56", "dwpf", 14.0, "COR text M03/M10, T10281100 -> -10.0 C"),
    ("ISP", "2026-01-01 13:56", "relh", 57.53, "recalculated after tmpf/dwpf fix"),
    ("ISP", "2026-01-01 13:56", "feel", 12.86, "recalculated after tmpf/dwpf fix"),
    ("HPN", "2025-12-14 03:56", "dwpf", 24.8, "COR text 00/M04 -> -4 C"),
    ("ALB", "2026-03-01 12:54", "(row)", DROP, "stray report inconsistent with 12:51 and 13:07"),
    ("BOS", "2026-03-16 22:46", "(row)", DROP,
     "stray report: 0SM FG but RVR P6000FT; 22:10/22:48/22:54 reports 9SM (user decision 2026-12-09)"),
    ("ORH", "2026-01-05 22:54", "drct", NA, "VRB wind in COR report has no direction"),
    ("ORH", "2026-02-25 13:10", "drct", NA, "VRB wind in COR report has no direction"),
    ("ORH", "2026-03-03 19:01", "drct", NA, "VRB wind in COR report has no direction"),
]

NUMERIC = ["lon", "lat", "elevation", "tmpf", "dwpf", "relh", "drct", "sknt", "alti", "mslp", "vsby", "gust",
           "skyl1", "skyl2", "skyl3", "skyl4", "peak_wind_gust", "peak_wind_drct", "feel", "snowdepth"]

# column: (min, max) physically plausible for these stations; outside -> missing
RANGES = {"vsby": (0, 15), "sknt": (0, 120), "gust": (0, 150), "drct": (0, 360), "tmpf": (-40, 115),
          "dwpf": (-60, 90), "alti": (27.5, 31.5), "peak_wind_gust": (0, 150)}


def read_raw_csv(path) -> pd.DataFrame:
    """One IEM ASOS file exactly as downloaded: 'M' = missing, 'T' (trace) kept as text."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=["M"])
    for c in NUMERIC:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def apply_known_fixes(df: pd.DataFrame) -> Tuple[pd.DataFrame, list]:
    log = []
    key = df["station"] + "|" + df["valid"]
    index = pd.Series(df.index, index=key)
    drop = []
    for st, valid, col, new, reason in KNOWN_FIXES:
        k = f"{st}|{valid}"
        if k not in index.index:
            continue                     # the report is not in the loaded files (other period)
        i = index[k]
        if new == DROP:
            drop.append(i)
            log.append((st, valid, col, "row present", "row dropped", reason))
            continue
        old = df.at[i, col]
        df.at[i, col] = np.nan if new is NA else new
        log.append((st, valid, col, old, new, reason))
    return df.drop(index=drop).reset_index(drop=True), log


def plausibility_checks(df: pd.DataFrame) -> Tuple[pd.DataFrame, list]:
    log = []
    for col, (lo, hi) in RANGES.items():
        bad = df[col].notna() & ~df[col].between(lo, hi)
        for i in df.index[bad]:
            log.append((df.at[i, "station"], df.at[i, "valid"], col, df.at[i, col], None,
                        f"outside plausible range {lo}-{hi}: set to missing"))
        df.loc[bad, col] = np.nan
    # a variable wind (VRB) has no direction
    vrb = df["metar"].fillna("").str.contains(r"\sVRB\d{2,3}(?:G\d{2,3})?KT", regex=True) & df["drct"].notna()
    for i in df.index[vrb]:
        log.append((df.at[i, "station"], df.at[i, "valid"], "drct", df.at[i, "drct"], None,
                    "VRB wind has no direction: set to missing"))
    df.loc[vrb, "drct"] = np.nan
    return df, log


def clean(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Known fixes, de-duplication, plausibility checks.  Returns (data, change log)."""
    df = df.drop_duplicates(["station", "valid"], keep="last").reset_index(drop=True)
    df, log1 = apply_known_fixes(df)
    df, log2 = plausibility_checks(df)
    log = pd.DataFrame(log1 + log2, columns=["station", "valid", "column", "old", "new", "reason"])
    return df, log
