# Data Processing Log

**Purpose.** This is a living record of every change made to the project data, from the raw downloads to the modelling
table. A new section is added at every processing step, so that the final report can show each manipulation in detail and transparently.

**Principles**
- `data/raw/` is never modified. Its provenance (source URLs, exact queries, download times, row counts) is documented in
  [`data/raw/README.md`](../data/raw/README.md).
- Every change is made in a notebook under `notebooks/` and can be reproduced by re-running it on the raw files.
- Every changed value is listed here with its old value, its new value, the evidence from the raw METAR text, and the reasoning.
- No value is changed without a decision by the project owner after reviewing the evidence.

**Steps so far**

| Step | Notebook | Output | Changes data? |
|---|---|---|---|
| 0.1 Data story | `notebooks/0.1-gs-metar-data-story.ipynb` | — | No (read-only) |
| 0.2 Quality check | `notebooks/0.2-gs-metar-quality-check.ipynb` | — | No (read-only) |
| 1.0 Error corrections | `notebooks/1.0-gs-metar-fix-errors.ipynb` | `data/interim/metar_fixed.parquet`, `data/interim/metar_fix_log.csv` | Yes (see below) |

---

## 1. METAR – error corrections (notebook `1.0-gs-metar-fix-errors.ipynb`)

- **Input:** 12 raw files `data/raw/metar/*_metar_2025-11_2026-03.csv`, read with `na_values=["M"]`, sorted by station and time.
- **Output:** `data/interim/metar_fixed.parquet` (same 33 columns) + machine-readable log `data/interim/metar_fix_log.csv`.
- **Rows:** 52,120 before → **52,119 after** (1 row dropped). **24 values changed** in 12 rows.
- **Decision date:** 2026-12-07. **Decided by:** the project owner, after reviewing the raw text and the 3 reports before and after each case.
- Every fix is located by station + valid time, and the notebook checks the old value before changing it (it stops if the data differ).

Times are UTC. "Raw evidence" is the exact group in the METAR text.

| ID | Station | Valid (UTC) | Column | Old | New | Raw evidence | Reasoning |
|---|---|---|---|---|---|---|---|
| F1a | ORH | 2026-03-21 16:54 | `sknt` | 101.0 | 10.0 | `COR 310101G25KT` | Wind group has 6 digits instead of 5; gust (25) lower than mean wind is impossible. Neighbours 10–16 kt, gusts 18–25 kt → intended `31010G25KT` |
| F1b | ORH | 2026-03-21 16:54 | `feel` | 40.16 | 40.55 | (derived) | Wind chill recalculated with the corrected wind speed (NWS formula) |
| F2a | ALB | 2025-11-19 21:51 | `alti` | 20.21 | 30.21 | `A2021 … SLP235` | Typo `A2021` → `A3021`; neighbours `A3021` / `A3022`; the same report's `SLP235` (1023.5 hPa) is normal |
| F2b | ALB | 2025-11-19 21:51 | `mslp` | 923.5 | 1023.5 | `SLP235` | IEM's `mslp` equals the `SLP` group in all other 41,926 rows that have one; here it was derived from the broken altimeter. Taken from `SLP235` |
| F3 | LGA | 2026-03-12 07:20 | `vsby` | 62.5 | 2.5 | `COR … 62 1/2SM BR` | Visibility is capped at 10 SM and `BR` implies ≤ 6 SM. Chosen value: 2 1/2 SM, as in the 05:53 corrected report the same morning (the alternative, 6 SM, was considered) |
| F4a | BOS | 2026-02-23 17:37 | `peak_wind_gust` / `peak_wind_drct` / `peak_wind_time` | 121.0 / 20.0 / 2026-02-23 17:15 | NaN / NaN / NaN | `PK WND 020121/1715` | The peak-wind remark has 6 digits instead of 5 (`dddff`), so direction and speed cannot be separated. All three columns come from the same broken group |
| F4b | BOS | 2026-02-23 17:46 | same 3 columns | 121.0 / 20.0 / 2026-02-23 17:15 | NaN / NaN / NaN | `PK WND 020121/1715` | Same broken remark repeated |
| F4c | BOS | 2026-02-23 17:54 | same 3 columns | 121.0 / 20.0 / 2026-02-23 17:15 | NaN / NaN / NaN | `PK WND 020121/1715` | Same broken remark repeated |
| F5a | ORH | 2026-03-20 16:54 | `dwpf` | -1.0 | 32.0 | `COR … 09/00 … T00891183` | The main group says dew point 0 °C; the precise T group says −18.3 °C and IEM used it. Neighbours 30 °F and 32 °F → the T group is the typo |
| F5b | ORH | 2026-03-20 16:54 | `relh` | 12.71 | 53.67 | (derived) | Humidity recalculated from 48 °F / 32 °F (Magnus formula) |
| F6a | ISP | 2026-01-01 13:56 | `tmpf` | 32.0 | 27.0 | `COR … M03/M10 … T10281100` | Both text groups say −2.8 °C = 27 °F; IEM stored 32 °F |
| F6b | ISP | 2026-01-01 13:56 | `dwpf` | 27.0 | 14.0 | `COR … M03/M10 … T10281100` | Both text groups say −10.0 °C = 14 °F; IEM stored 27 °F |
| F6c | ISP | 2026-01-01 13:56 | `relh` | 81.54 | 57.53 | (derived) | Recalculated from 27 °F / 14 °F |
| F6d | ISP | 2026-01-01 13:56 | `feel` | 22.47 | 12.86 | (derived) | Wind chill recalculated from 27 °F and 19 kt |
| F7 | HPN | 2025-12-14 03:56 | `dwpf` | 27.0 | 24.8 | `COR … 00/M04` | Text says −4 °C = 24.8 °F (no T group). The stored `relh` (74.42) already matched the text, so it is unchanged |
| F8 | ALB | 2026-03-01 12:54 | (whole row) | row present | **row dropped** | `KALB 011254Z 02005KT 4SM -SN BR BKN015 OVC065 M08/M12 A3030 RMK P0000 T10831117` | Stray report: the 12:51 and 13:07 reports both have M03/M07, NW wind 14 kt / 9 kt, A3020/A3022, 10 SM. This one jumps to M08/M12, 02005KT, A3030, 4 SM -SN BR and has no `AO2` tag. We cannot tell which values are valid |
| F9a | ORH | 2026-01-05 22:54 | `drct` | 160.0 | NaN | `COR VRB05KT` | Variable wind has no direction (as in all other `VRB` reports) |
| F9b | ORH | 2026-02-25 13:10 | `drct` | 170.0 | NaN | `COR VRB05` | Same |
| F9c | ORH | 2026-03-03 19:01 | `drct` | 180.0 | NaN | `COR VRB04KT` | Same |

**Derived columns.** `relh` (relative humidity) and `feel` (apparent temperature) are calculated from other columns.
They were recalculated only where an input changed, with formulas checked against IEM's own values on the whole dataset
(relh: Magnus formula, median error 0.018 %; feel: NWS wind chill for T < 50 °F and wind > 3 mph, median error 0.03 °F).
Differences under 0.1 from IEM's stored value are treated as rounding and left unchanged.

**Checks after the corrections** (notebook section 5): 0 rows with sknt > 60 kt, gust ≤ sknt, alti < 28.5 inHg, mslp < 960 hPa,
vsby > 10 SM, peak wind > 80 kt, or VRB wind with a direction. Temperature / dew point disagree with the raw text by more than 1 °F
only in F5a (on purpose) and in one corrected HPN report (2026-03-06 00:56) with a broken T group (1.4 °F, too small to matter).
The MHT reports of 2026-02-18 were verified to be unchanged.

---

## 2. Reviewed and intentionally kept

**Suspicious, kept by decision**

| Station | Valid (UTC) | Observation | Evidence | Decision |
|---|---|---|---|---|
| MHT | 2026-02-18 05:53, 06:53 | Mist (`BR`) reported with a 12.6 °F / 16.2 °F temperature–dew point spread; then the temperature falls 18 °F in one hour (39.2 → 21.2 °F at 07:53, `M06/M06`) | In reports with mist only (`wxcodes == "BR"`), the mean spread is 1.54 °F (2,275 rows); no `AO2` tag in these reports | Kept as is (owner's decision, 2026-12-07). Possible sensor problem, but not certain |

**Extreme but real (kept)**

| Case | Evidence |
|---|---|
| ACK gusts up to 64 kt, 2026-02-23 | Blizzard: `04045G63KT 1/4SM SN FG VV006`, consistent across many reports |
| EWR gust 62 kt, 2026-03-17 | `17027G62KT … RA BR`, peak wind remark agrees |
| PVD snow depth 37–40 in, 2026-02-23/24 | `SNINCR 4/37`, `4/037` in the same blizzard |
| Temperatures 75–81 °F, 10–11 and 30–31 March | Several stations (EWR, ALB, BDL, HPN, LGA, MHT) at the same hours |
| Sudden dew point drops (BOS 2025-12-05, HPN/ISP/JFK 2025-12-29, JFK 2026-01-23, PVD 2026-03-02) | Cold-front passages: wind shifts to NW and gusts; several stations at the same time |
| BOS dew point rise 2026-03-27 | Wind shifts to easterly (onshore marine air) |
| ORH pressure fall 2025-12-19 | `PRESFR` (pressure falling rapidly) remark, heavy rain, 48 kt gust |
| Hourly precipitation up to 0.57 in (LGA 2025-12-19) | `RA BR`, `P0057` |
| Cloud layers at 0 ft (`FEW000`, `SCT000`), 65 rows | Surface-based partial obscuration (fog/snow); not a ceiling |
| Wind direction 345° (ISP 2025-12-25) | `345022G31KT`; not a multiple of 10 but harmless |

**Harmless, no action needed**

| Case | Explanation |
|---|---|
| 21 rows with `peak_wind_gust` slightly below `gust` (1–6 kt) | Reports at the top of the hour: the peak wind covers the previous hour |
| 5 rows where the main temperature group and the precise T group differ by 1–1.6 °C | IEM uses the more precise T group |
| Malformed groups that IEM decoded correctly: `FEW0050` (JFK), `FEW36` (MHT), wind groups without `KT` (e.g. `35014`) | Decoded values match the intended meaning |
| `relh` a few % off the formula in 3 corrected reports | Small differences in IEM's decoding of `COR` reports |

---

## 3. Quality-check summary (notebook `0.2-gs-metar-quality-check.ipynb`)

- 52,120 reports, 12 stations, 2025-11-01 00:51 – 2026-03-31 23:58 UTC; station coordinates constant.
- **No** exact duplicates and **no** duplicate (station, time) pairs. 849 corrected (`COR`) reports (1.6%); they have already replaced the originals.
- Routine-hour coverage 97.5–100% per station (JFK 100%). 202 routine gaps > 90 min; the longest are 14 h (MHT 2026-02-12, ACK 2026-02-18).
- ISP closes at night on many days (about 05–11 UTC; its last report before the gap ends with `LAST`): planned gaps, not errors.
- Special reports (SPECI): 17% overall (9% at JFK, 25–26% at ACK and ALB). Share by flight category: VFR 4.2%, MVFR 39.8%, IFR 51.6%, LIFR 50.9%.
- 198 incomplete reports with no visibility/sky groups (mostly ACK, 2.8%).
- Visibility, altimeter, wind speed, gust and direction agree 100% with the raw text (apart from the corrected cases above).

---

## 4. Pending decisions / next steps

1. **Missing values:** for each column decide what `NaN` means — not measured (sensor outage), did not happen (no gust / no weather),
   or not applicable (no cloud height under `CLR`) — and how to treat it.
2. **Trace values (`T`)** in `p01i` and `ice_accretion_*`: small value and/or a "trace present" flag.
3. **Type conversions and formatting:** `valid` → datetime, `"VV "` → `"VV"`, variable-wind flag.
4. **Hourly table:** one row per station and hour from the routine reports; SPECI reports as features.
5. **Feature engineering:** ceiling, flight category (VFR/MVFR/IFR/LIFR), weather flags, temperature–dew point spread.

---

## 3. Derived features for the agent (package `flight_agent/data/store.py`) — no source value changed

- **Inputs (read-only, only `data/raw`):** `data/raw/metar/<ICAO>_metar_*.csv`, `data/raw/taf/<ICAO>_taf_*.csv`, `data/raw/pirep/pireps_*.csv`, `data/raw/ourairports/*.csv`.
- **METAR corrections in code (since 2026-12-08):** the agent no longer reads `data/interim/metar_fixed.parquet`. The 25 corrections of section 1 are applied to the raw files by `flight_agent/data/metar_fixes.py` (`KNOWN_FIXES`). Duplicate (station, time) pairs are dropped, keeping the last. Range checks follow (visibility 0–15 SM, wind 0–120 kt, gust 0–150 kt, direction 0–360°, temperature −40–115 °F, dew point −60–90 °F, altimeter 27.5–31.5 inHg): a value outside its range is set to missing, never guessed. A VRB wind loses its direction. Every change is written to `data/processed/metar_corrections_applied.csv`. On the 2025-26 files the result is identical to `metar_fixed.parquet` in every column (checked column by column), and the range checks change nothing further. The range checks exist for raw files added later.
- **Output:** cache `data/processed/store_v5.pkl` (plus fitted models `weather_hmm.pkl`, `approach_bn.pkl`). Delete the folder to rebuild.
- **Added columns (derived, METAR):** `ceiling` (lowest BKN/OVC/VV layer; 99,999 ft if none), `vis` (`vsby`, missing → 10 SM), `faa_category` (VFR/MVFR/IFR/LIFR per FAA AIM 7-1-7), `category` (same, plus 4 = BLM when below CAT I minimums 200 ft / ½ SM), `below_mins`, `alt_mins_ok` (600 ft / 2 SM), `precip` (none/rain/snow/freezing; BLSN and FZFG are not counted as precipitation), `gust_kt` (gust, else mean wind), `source_id` (provenance key).
- **TAF:** rows grouped by `product_id`; base groups (`Observation`, `Forecast`/FM) end at the next base group or 30 h after issue; `TEMPO`/`PROB30/40` groups are kept as time-scoped exceptions, missing elements inherited from the prevailing base group; `visibility` 6.01 = P6SM.
- **PIREP:** duplicate re-broadcasts dropped (same time, aircraft, position, level); icing/turbulence text mapped to 0–3 severity; LLWS / wind-shear / "loss on final" remarks flagged.
- **Airports:** the 12 stations' coordinates, longest open runway and runway headings (for crosswind).
- **Train/test split:** models are fitted on reports before 2026-02-01 only.

---

## 5. More winters: 2015-16 to 2024-25 (added 2026-12-09)

- **Source:** the same three IEM queries as for 2025-26 (see `data/raw/README.md`), one file per station and winter
  (Nov 1 – Apr 1), downloaded with `python -m flight_agent.data.fetch_iem --winters 2015-2024`. Files are stored exactly as
  returned; `data/raw/downloads_manifest.csv` records URL, rows, bytes and time of every download.
- **Cleaning:** the 25 hand corrections of section 1 concern 2025-26 only. All other winters go through the automatic steps
  of section 3: duplicate (station, time) pairs dropped, range checks (out-of-range value → missing, never guessed), VRB wind
  → no direction. 12 range corrections in the ten new winters, all logged in `data/processed/metar_corrections_applied.csv`.
- **PIREP files:** some report texts begin with a double quote (`"STILL IN THE SOUP" ...`). IEM never quotes fields, so the
  files are read with quoting switched off (`csv.QUOTE_NONE`); the 2025-26 file parses identically either way.
- **Totals after loading:** 579,078 METARs, 161,989 TAF products and 217,504 PIREPs (after removing re-broadcasts), 2015-11-01 to
  2026-03-31. Store cache `data/processed/store_v6.pkl`.
- **Quality by winter** (`python -m flight_agent.data.qc`, full tables in `reports/data_qc_by_winter.md/.csv`):
  - Coverage (hours with a METAR at most 90 min old) is 99.5–100% for every station and winter.
  - The LIFR-or-below share per winter is 4.2–6.0% (12-station mean); no winter stands out as a break.
  - **PIREP counts grow over time:** 10.7k in 2015-16, 15–20k in 2016-23, about 29–32k from 2023-24. This reflects reporting and
    archive completeness, not weather. Icing and wind-shear rates learned by the Bayesian network should be read with that in mind.
  - Flagged station-winters (a prompt to look, not an exclusion): KACK 2019-20 and 2020-21 have 6–7% of reports without
    visibility (and in 2020-21 without sky cover); these are kept, visibility is then treated as unknown → 10 SM as for all
    missing values. Seven category shifts (e.g. KALB 2020-21, KLGA 2022-23 unusually few LIFR hours; KBOS 2021-22 unusually many)
    are consistent with year-to-year weather and are kept.
- **Train/test:** models are still fitted only on data before the test period. Rolling-origin folds (`flight_agent/evaluation/rolling.py`)
  train on every winter before the test winter.
