# Raw data (data/raw)

The files in this folder were saved exactly as the servers returned them, **without any cleaning or transformation**.

- Region: US Northeast (Boston–New York–Albany area)
- Period: 2025-11-01 00:00 UTC – 2026-04-01 00:00 UTC (winter 2025-26)
- Airports (12): KBOS, KJFK, KLGA, KEWR, KHPN, KISP, KBDL, KPVD, KORH, KACK, KMHT, KALB
- Downloaded: 2026-12-07, 09:52–09:56 UTC (with `curl`)
- Row counts are the output of `wc -l` (header line included). Sizes are in bytes.

## ourairports/ — Airport and runway information (OurAirports)

Downloaded: 2026-12-07 09:52 UTC. Complete files, no filter.

| File | Source URL | Rows | Size (bytes) |
|---|---|---|---|
| airports.csv | https://davidmegginson.github.io/ourairports-data/airports.csv | 86493 | 12776833 |
| runways.csv | https://davidmegginson.github.io/ourairports-data/runways.csv | 49944 | 4092764 |

## metar/ — METAR observations (IEM ASOS archive)

Downloaded: 2026-12-07 09:52–09:54 UTC. One request per station; `<CODE>` = 3-letter code (BOS, JFK, …).

Query:

```
https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=<CODE>&data=all&tz=Etc/UTC&format=onlycomma&latlon=yes&elev=yes&missing=M&trace=T&report_type=3&report_type=4&sts=2025-11-01T00:00Z&ets=2026-04-01T00:00Z
```

(`report_type=3` routine, `4` special (SPECI) reports; 1-minute HF data excluded.)

| File | Rows | Size (bytes) |
|---|---|---|
| KACK_metar_2025-11_2026-03.csv | 4819 | 1158078 |
| KALB_metar_2025-11_2026-03.csv | 4885 | 1224180 |
| KBDL_metar_2025-11_2026-03.csv | 4429 | 1113148 |
| KBOS_metar_2025-11_2026-03.csv | 4285 | 1056459 |
| KEWR_metar_2025-11_2026-03.csv | 4165 | 1058875 |
| KHPN_metar_2025-11_2026-03.csv | 3998 | 951933 |
| KISP_metar_2025-11_2026-03.csv | 4010 | 988289 |
| KJFK_metar_2025-11_2026-03.csv | 4002 | 1020298 |
| KLGA_metar_2025-11_2026-03.csv | 4189 | 1063891 |
| KMHT_metar_2025-11_2026-03.csv | 4328 | 1027316 |
| KORH_metar_2025-11_2026-03.csv | 4516 | 1099361 |
| KPVD_metar_2025-11_2026-03.csv | 4506 | 1099994 |

## taf/ — TAF forecasts (IEM TAF archive)

Downloaded: 2026-12-07 09:55–09:56 UTC. One request per station; `<ICAO>` = KBOS, KJFK, … All TAFs in the period (not only the last one).

Query:

```
https://mesonet.agron.iastate.edu/cgi-bin/request/taf.py?station=<ICAO>&fmt=csv&tz=Etc/UTC&sts=2025-11-01T00:00Z&ets=2026-04-01T00:00Z
```

| File | Rows | Size (bytes) |
|---|---|---|
| KACK_taf_2025-11_2026-03.csv | 3374 | 578261 |
| KALB_taf_2025-11_2026-03.csv | 5255 | 950560 |
| KBDL_taf_2025-11_2026-03.csv | 5081 | 863653 |
| KBOS_taf_2025-11_2026-03.csv | 5656 | 971021 |
| KEWR_taf_2025-11_2026-03.csv | 8395 | 1486835 |
| KHPN_taf_2025-11_2026-03.csv | 6781 | 1241648 |
| KISP_taf_2025-11_2026-03.csv | 7200 | 1278468 |
| KJFK_taf_2025-11_2026-03.csv | 8584 | 1525596 |
| KLGA_taf_2025-11_2026-03.csv | 8352 | 1484895 |
| KMHT_taf_2025-11_2026-03.csv | 3469 | 596023 |
| KORH_taf_2025-11_2026-03.csv | 3363 | 572430 |
| KPVD_taf_2025-11_2026-03.csv | 4629 | 789104 |

## pirep/ — Pilot reports (IEM PIREP archive)

Downloaded: 2026-12-07 09:56 UTC. Single request; spatial filter with a 3-degree radius centred on 41.5N, 72.5W.

Query:

```
https://mesonet.agron.iastate.edu/cgi-bin/request/gis/pireps.py?fmt=csv&artcc=_ALL&filter=1&lat=41.5&lon=-72.5&degrees=3&sts=2025-11-01T00:00Z&ets=2026-04-01T00:00Z
```

| File | Rows | Size (bytes) |
|---|---|---|
| pireps_NE_r3deg_2025-11_2026-03.csv | 32671 | 5340444 |

## Additional winters 2015-16 to 2024-25 (all three IEM archives)

Downloaded: 2026-12-09 12:45:30 – 2026-12-09 13:10:58 UTC on the ISU HPC login node with `python -m flight_agent.data.fetch_iem --winters 2015-2024`.
The queries are the three above with only `sts`/`ets` changed to `<YYYY>-11-01T00:00Z` / `<YYYY+1>-04-01T00:00Z`; files are saved
byte-for-byte as returned and named like the 2025-26 files (`<ICAO>_metar_<YYYY>-11_<YYYY+1>-03.csv`, ...). Requests were sequential
with a pause between them. Every file's URL, row count (newline count, header included), size and download time is in
`downloads_manifest.csv`. These files are gitignored (about 320 MB); run the command above to get them back.
Totals per winter:

| winter | METAR rows | METAR bytes | TAF rows | TAF bytes | PIREP rows | PIREP bytes |
|---|---|---|---|---|---|---|
| 2015-16 | 52,809 | 12,746,736 | 74,556 | 12,977,633 | 11,271 | 1,594,824 |
| 2016-17 | 52,428 | 12,774,105 | 81,125 | 14,251,107 | 18,234 | 2,578,797 |
| 2017-18 | 52,044 | 12,674,575 | 83,774 | 14,689,563 | 19,227 | 2,690,666 |
| 2018-19 | 52,313 | 12,748,723 | 85,401 | 14,947,385 | 20,555 | 2,873,442 |
| 2019-20 | 52,446 | 12,685,681 | 80,661 | 14,133,652 | 18,786 | 2,602,829 |
| 2020-21 | 51,697 | 12,411,384 | 70,037 | 12,216,500 | 12,109 | 1,680,670 |
| 2021-22 | 53,573 | 12,986,966 | 73,838 | 12,949,188 | 15,769 | 2,177,690 |
| 2022-23 | 53,426 | 12,906,147 | 70,728 | 12,375,480 | 21,528 | 2,972,923 |
| 2023-24 | 54,335 | 13,117,819 | 68,539 | 11,915,219 | 29,558 | 4,044,570 |
| 2024-25 | 52,008 | 12,661,353 | 67,766 | 11,817,787 | 29,398 | 4,823,569 |
