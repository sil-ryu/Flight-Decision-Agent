"""Download the BTS on-time records for flights to our 12 airports (the professor's real-data pointer).

Source: US Bureau of Transportation Statistics, "Reporting Carrier On-Time Performance (1987-present)",
one zip per month at transtats.bts.gov/PREZIP.  Each month (about 25 MB zipped) is downloaded into
raw/bts_download/, reduced to the flights scheduled to arrive at one of our airports (or diverted to
one), and deleted; the reduced months are kept in processed/bts_arrivals.parquet and every download is
appended to raw/downloads_manifest.csv.

    python -m flight_agent.data.fetch_bts --winters 2015-2025     (Nov-Mar of each winter; 2025 = 2025-26)
"""
from __future__ import annotations

import argparse
import csv
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

from .. import config as C

URL = "https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{y}_{m}.zip"
DOWNLOAD = C.RAW / "bts_download"
OUT = C.PROCESSED / "bts_arrivals.parquet"
MANIFEST = C.RAW / "downloads_manifest.csv"
AIRPORTS = {s[1:] for s in C.STATIONS}                        # BTS uses the 3-letter codes
COLUMNS = ["FlightDate", "Reporting_Airline", "Flight_Number_Reporting_Airline", "Tail_Number", "Origin", "Dest",
           "CRSDepTime", "DepTime", "DepDelay", "WheelsOff", "WheelsOn", "TaxiIn", "CRSArrTime", "ArrTime",
           "ArrDelay", "ArrDel15", "Cancelled", "CancellationCode", "Diverted", "CRSElapsedTime",
           "ActualElapsedTime", "AirTime", "Distance", "WeatherDelay", "NASDelay", "DivAirportLandings",
           "DivReachedDest", "DivArrDelay", "Div1Airport", "Div1WheelsOn", "Div2Airport"]


def months(first_winter: int, last_winter: int):
    for w in range(first_winter, last_winter + 1):
        yield from [(w, 11), (w, 12), (w + 1, 1), (w + 1, 2), (w + 1, 3)]


def fetch_month(y: int, m: int, tries: int = 4) -> pd.DataFrame:
    DOWNLOAD.mkdir(parents=True, exist_ok=True)
    url, path = URL.format(y=y, m=m), DOWNLOAD / f"{y}_{m}.zip"
    for k in range(tries):
        try:
            with requests.get(url, stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(path, "wb") as fh:
                    for chunk in r.iter_content(1 << 20):
                        fh.write(chunk)
            break
        except requests.RequestException:
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))
    size = path.stat().st_size
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(name) as fh:
            df = pd.read_csv(fh, usecols=COLUMNS, dtype={"Div1Airport": str, "Div2Airport": str,
                                                          "CancellationCode": str, "Tail_Number": str},
                             low_memory=False)
    n_all = len(df)
    df = df[df["Dest"].isin(AIRPORTS) | df["Div1Airport"].isin(AIRPORTS)].copy()
    path.unlink()
    new = not MANIFEST.exists()
    with open(MANIFEST, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["file", "url", "rows_incl_header", "bytes", "downloaded_utc"])
        w.writerow([f"processed/bts_arrivals.parquet ({y}-{m:02d}: {len(df)} of {n_all} flights kept)", url,
                    n_all + 1, size, pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M:%S")])
    return df


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--winters", default="2015-2025", help="first-last winter start years, e.g. 2015-2025")
    a = ap.parse_args(argv)
    lo, hi = map(int, a.winters.split("-"))
    have = pd.read_parquet(OUT) if OUT.exists() else pd.DataFrame(columns=COLUMNS)
    done = set(pd.to_datetime(have["FlightDate"]).dt.to_period("M").astype(str)) if len(have) else set()
    parts = [have] if len(have) else []
    for y, m in months(lo, hi):
        if f"{y}-{m:02d}" in done:
            continue
        t = time.time()
        try:
            df = fetch_month(y, m)
        except Exception as exc:                                    # month not published yet, or network
            print(f"{y}-{m:02d}: failed ({type(exc).__name__}: {str(exc)[:120]})", flush=True)
            continue
        parts.append(df)
        pd.concat(parts, ignore_index=True).to_parquet(OUT, index=False)     # save as we go
        print(f"{y}-{m:02d}: {len(df):,} flights kept ({time.time() - t:.0f}s)", flush=True)
    print(f"{OUT}: {sum(len(p) for p in parts):,} flights")


if __name__ == "__main__":
    main()
