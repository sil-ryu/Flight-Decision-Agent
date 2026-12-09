"""Download more winters (Nov-Mar) of METAR, TAF and PIREP from the IEM archive.

The queries are exactly the ones recorded in dataset/data/raw/README.md for winter 2025-26; only
sts/ets change.  Files are saved byte-for-byte as the server returned them, next to the existing
ones and with the same naming, so the loaders (glob patterns) pick them up without code changes:

    metar/<ICAO>_metar_<YYYY>-11_<YYYY+1>-03.csv
    taf/<ICAO>_taf_<YYYY>-11_<YYYY+1>-03.csv
    pirep/pireps_NE_r3deg_<YYYY>-11_<YYYY+1>-03.csv

Requests are sequential with a pause between them (IEM is a free public service), retried with
back-off on errors, and an existing non-empty file is never downloaded again.  Every download is
appended to raw/downloads_manifest.csv (url, rows, bytes, UTC time).

    python -m flight_agent.data.fetch_iem --winters 2015-2024
"""
from __future__ import annotations

import argparse
import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from .. import config as C

BASE = "https://mesonet.agron.iastate.edu/cgi-bin/request"
HEADERS = {"User-Agent": "flight-decision-agent course project (python-requests)"}
MANIFEST = C.RAW / "downloads_manifest.csv"


def window(year: int):
    """Winter starting in November of `year`: [Nov 1, Apr 1)."""
    return f"{year}-11-01T00:00Z", f"{year + 1}-04-01T00:00Z", f"{year}-11_{year + 1}-03"


def jobs(year: int, kinds=("metar", "taf", "pirep")):
    sts, ets, tag = window(year)
    out = []
    if "metar" in kinds:
        for s in C.STATIONS:
            url = (f"{BASE}/asos.py?station={s[1:]}&data=all&tz=Etc/UTC&format=onlycomma&latlon=yes&elev=yes"
                   f"&missing=M&trace=T&report_type=3&report_type=4&sts={sts}&ets={ets}")
            out.append((url, C.METAR_DIR / f"{s}_metar_{tag}.csv"))
    if "taf" in kinds:
        for s in C.STATIONS:
            url = f"{BASE}/taf.py?station={s}&fmt=csv&tz=Etc/UTC&sts={sts}&ets={ets}"
            out.append((url, C.TAF_DIR / f"{s}_taf_{tag}.csv"))
    if "pirep" in kinds:
        url = (f"{BASE}/gis/pireps.py?fmt=csv&artcc=_ALL&filter=1&lat=41.5&lon=-72.5&degrees=3"
               f"&sts={sts}&ets={ets}")
        out.append((url, C.PIREP_DIR / f"pireps_NE_r3deg_{tag}.csv"))
    return out


def fetch(url: str, path: Path, tries: int = 6, pause: float = 2.0) -> bool:
    """Download url to path.  Returns True if a new file was written."""
    if path.exists() and path.stat().st_size > 0:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    for k in range(tries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=600)
            if r.status_code == 200 and r.content.count(b"\n") >= 2:
                tmp = path.with_suffix(".part")
                tmp.write_bytes(r.content)
                tmp.replace(path)
                with open(MANIFEST, "a", newline="") as fh:
                    w = csv.writer(fh)
                    if fh.tell() == 0:
                        w.writerow(["file", "url", "rows_incl_header", "bytes", "downloaded_utc"])
                    w.writerow([path.relative_to(C.RAW).as_posix(), url, r.content.count(b"\n"), len(r.content),
                                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")])
                time.sleep(pause)
                return True
            print(f"  HTTP {r.status_code}, {len(r.content)} bytes; retry {k + 1}/{tries}", flush=True)
        except requests.RequestException as e:
            print(f"  {type(e).__name__}: {e}; retry {k + 1}/{tries}", flush=True)
        time.sleep(min(300, pause * 5 * 2 ** k))
    raise RuntimeError(f"giving up on {url}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--winters", default="2015-2024", help="first-last November year, e.g. 2015-2024")
    ap.add_argument("--kinds", nargs="+", default=["metar", "taf", "pirep"])
    a = ap.parse_args(argv)
    lo, _, hi = a.winters.partition("-")
    years = range(int(lo), int(hi or lo) + 1)
    todo = [j for y in years for j in jobs(y, a.kinds)]
    for i, (url, path) in enumerate(todo, 1):
        new = fetch(url, path)
        print(f"[{i}/{len(todo)}] {'saved ' if new else 'exists'} {path.relative_to(C.RAW).as_posix()}", flush=True)


if __name__ == "__main__":
    main()
