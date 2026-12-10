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

Since 2026-12-09 every dataset has exactly four notebooks: `<data>_01_story` (read-only), `<data>_02_errors` (find and fix errors /
outliers), `<data>_03_missing` (missing values, formats, types) and `<data>_04_final` (ML-ready table in `data/processed/`).
The five older METAR notebooks were merged into this structure (§8) and are kept unchanged in `notebooks/archive/`; sections 1–5
below still name them, the mapping is: 0.1 → `metar_01_story`; 0.2 → `metar_02_errors` Part A; 1.0 → `metar_02_errors` Part B;
1.1 → `metar_03_missing` Part A; 1.2 → `metar_03_missing` Part B.

**Versioning rule (2026-12-09).** Outputs are never overwritten. Every notebook saves through `save_new_or_verify()`: a file that does not
exist is written; an existing file must be identical (then it is left untouched), otherwise the notebook stops and the new result must get a
new, versioned file name.

| Step | Notebook | Output | Changes data? |
|---|---|---|---|
| METAR story | `notebooks/metar_01_story.ipynb` | — | No (read-only) |
| METAR errors (quality check + fixes) | `notebooks/metar_02_errors.ipynb` | `data/interim/metar_fixed.parquet`, `data/interim/metar_fix_log.csv` | Yes (§1) |
| METAR missing values + types/format | `notebooks/metar_03_missing.ipynb` | `data/interim/metar_missing.parquet`, `metar_missing_log.csv`, `data/interim/metar_clean.parquet`, `metar_format_log.csv` | Yes (§4, §5) |
| METAR final (ceiling, flight category, hourly table) | `notebooks/metar_04_final.ipynb` | `data/processed/metar_reports_with_target.parquet`, `data/processed/metar_hourly.parquet`, `data/interim/metar_target_log.csv` | Yes, new columns/table (§9) |
| TAF story | `notebooks/taf_01_story.ipynb` | — | No (read-only) |
| TAF errors | `notebooks/taf_02_errors.ipynb` | `data/interim/taf_fixed.parquet`, `data/interim/taf_fix_log.csv` | Yes (§10.1) |
| TAF missing values + lists/types | `notebooks/taf_03_missing.ipynb` | `data/interim/taf_clean.parquet`, `data/interim/taf_format_log.csv` | Yes (§10.2) |
| TAF final (hourly forecast table) | `notebooks/taf_04_final.ipynb` | `data/processed/taf_hourly.parquet` | Yes, new table (§10.3) |
| Airports story | `notebooks/airports_01_story.ipynb` | — | No (read-only) |
| Airports errors | `notebooks/airports_02_errors.ipynb` | `data/interim/airports_fixed.parquet`, `runways_fixed.parquet`, `airports_fix_log.csv` | No value changed (§11.1) |
| Airports missing/formats | `notebooks/airports_03_missing.ipynb` | `data/interim/airports_clean.parquet`, `runways_clean.parquet`, `airports_format_log.csv` | Formats only (§11.2) |
| Airports final | `notebooks/airports_04_final.ipynb` | `data/processed/airports.parquet`, `data/processed/airport_distances.parquet` | New tables (§11.3) |
| PIREP story | `notebooks/pirep_01_story.ipynb` | — | No (read-only) |
| PIREP errors | `notebooks/pirep_02_errors.ipynb` | `data/interim/pirep_fixed.parquet`, `pirep_fix_log.csv` | Yes (§12.1) |
| PIREP missing/decoding | `notebooks/pirep_03_missing.ipynb` | `data/interim/pirep_clean.parquet`, `pirep_format_log.csv` | New decoded columns (§12.2) |
| PIREP final | `notebooks/pirep_04_final.ipynb` | `data/processed/pirep_clean.parquet`, `data/processed/pirep_hourly_features.parquet` | New tables (§12.3) |
| Final ML dataset | `notebooks/final_01_ml_dataset.ipynb` | `data/processed/ml_dataset.parquet`, `ml_dataset.csv`, `ml_dataset_README.md` | New table, joins only (§13) |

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
- Visibility, altimeter, wind speed, gust and direction agree 100% with the raw text (apart from the corrected cases above; but see §4.3: six `gust` values have no `G` group in the text).

---

## 4. METAR – missing values (notebook `1.1-gs-metar-missing-values.ipynb`)

Each `NaN` was classified as **not measured** (sensor outage or group missing), **did not happen** (no gust, no weather)
or **not applicable** (no cloud height under `CLR`, no direction for `VRB` wind). Decisions by the project owner:

| Topic | Evidence | Decision |
|---|---|---|
| Not-measured values | `PNO` remark: `p01i` stored as `0.00` in 1,184 rows (HPN 882); `PWINO`: `wxcodes` blank in 312 rows (ACK) | Become `NaN` (a "0.00" under `PNO` is not a real zero) |
| `wxcodes` blank | 37,788 reports have no weather group | Stay `NaN`; no `"NONE"` value is filled in |
| `gust` blank | 37,816 reports have no `G` group; reported gusts exceed the mean wind by 3–35 kt (median 9), so "no G" does not mean peak = mean wind | **Untouched.** No `gust = sknt` fill and no extra flag columns (owner's decision, 2026-12-08) |
| New indicator columns (`has_gust`, `wind_max`, `wx_sensor_off`) | Proposed | **Not added** (owner's decision, 2026-12-08) |
| Wind typo `KTKT` (2 rows) | `ALB 2025-12-19 15:41 15018G33KTKT`, `JFK 2026-01-24 02:51 33025G35KTKT`; IEM could not decode them | Fill from the text: ALB drct 150, sknt 18, gust 33; JFK drct 330, sknt 25, gust 35 |
| Columns dropped from the modelling table | `relh`, `feel` (derived from other columns), `mslp` (missing in every SPECI and under `SLPNO`; duplicates `alti`), `peak_wind_gust/drct/time` (remark, only some reports), `snowdepth` (only 00/06/12/18 Z at 8 stations), `ice_accretion_1hr/3hr/6hr` (BOS, EWR, HPN, JFK, LGA never report ice groups, even during `FZRA`/`FZDZ`) | Dropped. Freezing precipitation is still visible in `wxcodes` (`FZRA`, `FZDZ`) |
| 1-hour past-only fill | Proposal: fill a gap from the last *measured* value of the same station if it is at most 60 min old (337 values in 6 columns; 19 cross midnight). A chained gap whose last measurement is older stays `NaN` | **Postponed.** The owner asked why a chained gap (row 1 measured, rows 2 and 3 empty, 1 h apart each) fills row 2 but not row 3; to be discussed with the project group. No gap filling until then |

### 4.1 Applied on 2026-12-08

- **Input:** `data/interim/metar_fixed.parquet` (52,119 rows × 33 columns). **Output:** `data/interim/metar_missing.parquet`
  (**52,119 rows × 23 columns**) + `data/interim/metar_missing_log.csv` (1,200 entries: 1,190 changed values + 10 dropped columns).
- Every change is checked against the expected old value; the notebook compares every cell with the input and stops if anything
  else changed.

| Step | Column(s) | Rows | Old | New | Evidence | Reason |
|---|---|---|---|---|---|---|
| PNO | `p01i` | 1,184 (HPN 882, ACK 125, JFK 119, ORH 24, LGA 14, EWR 9, BDL 3, MHT 3, BOS 2, ISP 2, PVD 1) | `0.00` | `NaN` | `PNO` in the remarks; none of these reports has a `P` group | Rain gauge not available; IEM's `0.00` is not a measurement |
| KTKT | `drct` / `sknt` / `gust` | ALB 2025-12-19 15:41 | NaN / NaN / NaN | 150 / 18 / 33 | `15018G33KTKT` (and `PK WND 15036/1528`) | Duplicated `KT`; the group is otherwise clear |
| KTKT | `drct` / `sknt` / `gust` | JFK 2026-01-24 02:51 | NaN / NaN / NaN | 330 / 25 / 35 | `33025G35KTKT` (and `PK WND 33035/0251`) | Same |
| Drop | 10 columns (table above) | all | — | removed | — | 33 → 23 columns |

Missing values after the step: `p01i` 1,184, `drct` 669, `sknt` 38, `gust` 37,853; all other columns unchanged.

### 4.2 Intentionally NOT done

- **No gap filling** of any kind (the 1-hour rule is postponed for the group discussion).
- **`gust`** stays `NaN` when there is no `G` group; no `gust = sknt`, no `has_gust` flag.
- **`wxcodes`** stays `NaN` when there is no weather group; no `"NONE"` value.
- **No new columns**, no type conversions, `T` (trace) values and `"VV "` are left as they are.

### 4.3 New finding, left unchanged (awaiting a decision)

Six reports have a `gust` value although their text has **no standard `G` group**:

| Station | Valid (UTC) | drct / sknt / gust stored | Wind group in the text |
|---|---|---|---|
| BOS | 2026-01-25 21:44 (COR) | 40 / 10 / 30 | `04010KT` |
| EWR | 2025-11-09 19:39 (COR) | 140 / 4 / 14 | `14004KT` |
| EWR | 2025-12-19 14:07 (COR) | 170 / 4 / 15 | `17004KT` |
| EWR | 2026-03-25 17:51 (COR) | 120 / 9 / 16 | `12009KT` |
| HPN | 2026-02-22 20:56 | 0 / NaN / 22 | `0712G22KT` (4 digits) |
| HPN | 2026-03-16 15:33 (COR) | 180 / 10 / 21 | `1801021KT` (7 digits) |

The four `COR` reports probably still carry the gust of the original report they replace; the two HPN groups are malformed.
This corrects the statement in §3 that the gust column agrees 100% with the raw text.

## 5. METAR – types and formatting (notebook `1.2-gs-metar-types-and-format.ipynb`)

- **Input:** `data/interim/metar_missing.parquet`. **Output:** `data/interim/metar_clean.parquet` (**52,119 rows × 23 columns**,
  sorted by station and time) + `data/interim/metar_format_log.csv`.
- **Decision date:** 2026-12-08, by the project owner. No measurement is changed; only how values are stored.

| Column | Rows | Old | New | Reason |
|---|---|---|---|---|
| `skyc1` | 2,161 | `"VV "` | `"VV"` | Trailing space. A comparison with `"VV"` would miss exactly the obscured-sky (fog, heavy snow) reports, i.e. the worst flight category. All 9 text columns were checked; no other value has leading or trailing spaces |
| `p01i` | 7,559 | `"T"` | `0.001` | Trace = precipitation fell but less than 0.01 in. `0` would record these reports as dry; any value in (0, 0.01) keeps the order dry < trace < 0.01 in. Tree-based models are insensitive to the exact value |
| `p01i` | all | text | `float64` | The other values were numbers stored as text; values unchanged. The 1,184 missing values (`PNO`) stay missing |
| `valid` | all | text `YYYY-MM-DD HH:MM` | `datetime64[ns, UTC]` | Date-time type for time-based work, explicitly UTC so it is not mistaken for local time; checked that formatting it back gives the original text |

Checks: rows unchanged, missing-value counts per column unchanged, the other 20 columns identical to the input.

**Final column types:** `station`, `skyc1–4`, `wxcodes`, `metar` text; `valid` date-time (UTC); all other columns `float64`.

## 6. METAR – state after cleaning

**Known, not corrected** (documented, negligible effect; none affects visibility or cloud columns, which the target uses):
- 6 `gust` values without a `G` group in the text (§4.3).
- MHT 2026-02-18 05:53 / 06:53 suspicious reports (§2).
- HPN 2026-03-06 00:56 (`COR`): broken T group, temperature off by 1.4 °F (§1, checks).

**Missing values kept on purpose.** Remaining `NaN`s: `tmpf` 64, `dwpf` 70, `drct` 669 (632 of them `VRB`), `sknt` 38, `p01i` 1,184,
`alti` 1,230 (ACK, no `A` group Nov–Jan), `vsby` 15, `gust` 37,853 (no gust reported), `skyc1` 198 / `skyl1` 7,574 (incl. `CLR`),
`wxcodes` 38,100 (no weather). They are not filled during cleaning. If the chosen model needs complete data, imputation will be
done inside the modelling pipeline, fitted on the training data only, to avoid leaking test information into training.

## 7. Pending decisions / next steps

1. **1-hour past-only gap filling** (§4, postponed for the group).
2. ~~Ceiling and flight category (target)~~ — done in `metar_04_final` (§9).
3. ~~Hourly table~~ — done in `metar_04_final` (§9).
4. **Other sources:** TAF (§10), PIREP, OurAirports.

---

## 8. METAR – notebook consolidation (2026-12-09)

No data changed. The five METAR notebooks were merged into the four-notebook structure, cell by cell with the same code:

| New notebook | Made from | Change to the code |
|---|---|---|
| `metar_01_story` | `0.1-gs-metar-data-story` | Title only |
| `metar_02_errors` | Part A = `0.2-gs-metar-quality-check`, Part B = `1.0-gs-metar-fix-errors` | Headings demoted one level; save cell uses `save_new_or_verify()` |
| `metar_03_missing` | Part A = `1.1-gs-metar-missing-values`, Part B = `1.2-gs-metar-types-and-format` | Same |

All three notebooks were executed from `notebooks/` without errors. Every interim output they produce was compared with the existing file
(`DataFrame.equals` for Parquet, byte-identical text for CSV): `metar_fixed.parquet`, `metar_fix_log.csv`, `metar_missing.parquet`,
`metar_missing_log.csv`, `metar_clean.parquet`, `metar_format_log.csv` are **identical** and were therefore **not rewritten**
(file checksums unchanged). The old notebooks are in `notebooks/archive/` (their relative paths `../data` would now point to
`notebooks/data`, so run them only from `notebooks/` if ever needed). The owner's own `metar_dataset.ipynb` was not touched.

---

## 9. METAR – final tables (notebook `metar_04_final.ipynb`)

- **Input:** `data/interim/metar_clean.parquet` (52,119 × 23).
- **Outputs (version 1):** `data/processed/metar_reports_with_target.parquet` (**52,119 × 28**: the 23 columns unchanged + `is_routine`, `hour`,
  `ceiling_ft`, `flight_cat`, `spread_f`), `data/processed/metar_hourly.parquet` (**43,488 × 27**), `data/interim/metar_target_log.csv` (5 entries).
  **Current version: 2** (§9.5): 52,118 reports, hourly table 43,488 × 28. Sections 9.1–9.4 describe version 1; the numbers that changed are listed in §9.5.

### 9.1 New columns

| Column | Definition |
|---|---|
| `is_routine` | Report minute = the station's routine minute (most frequent minute: ACK/MHT :53, BOS/ORH :54, HPN/ISP :56, others :51). At most one routine report per station-hour (checked) |
| `hour` | `valid` floored to the UTC hour; the hour bin is `[HH:00, HH+1:00)`, so the routine report at HH:5x belongs to hour HH |
| `ceiling_ft` | Lowest `BKN`/`OVC`/`VV` layer height. **99999** if layers or `CLR` are reported but none is `BKN`/`OVC`/`VV` (18,244 reports). `NaN` if the report has no sky group (198) |
| `flight_cat` | FAA category, worse of ceiling and visibility: VFR ceiling > 3000 ft and vis > 5 SM; MVFR 1000–3000 / 3–5; IFR 500–<1000 / 1–<3; LIFR < 500 / < 1. Ordered categorical `LIFR < IFR < MVFR < VFR`. `NaN` if `vsby` or `ceiling_ft` is unknown (204 reports) |
| `spread_f` | `tmpf − dwpf` (°F); `NaN` if either is missing (70) |

**Validation.** Ceiling, visibility and the flight category were recomputed for all 52,119 reports from the raw text alone.
Visibility and category agree everywhere except the LGA 2026-03-12 07:20 report (its `62 1/2SM` typo was corrected on purpose, fix F3).
Threshold boundaries were tested with hand-made inputs. A random sample of 2 reports per category is shown with its raw text in the notebook.

### 9.2 Changed values (ceiling taken from the raw text)

| Station | Valid (UTC) | Old `ceiling_ft` | New | Raw evidence | Reason |
|---|---|---|---|---|---|
| ISP | 2026-01-11 21:56 | 99999 | 25000 | `FEW049 FEW075 SCT090 SCT140 BKN250` | 5 layers; IEM stores only 4, the 5th is the ceiling |
| LGA | 2025-11-16 13:51 | 99999 | 25000 | `FEW040 SCT070 SCT090 SCT190 BKN250` | Same |
| LGA | 2025-12-25 20:26 | 99999 | 25000 | `FEW002 FEW050 SCT090 SCT190 BKN250` | Same |
| PVD | 2025-11-17 13:51 | 99999 | 25000 | `FEW020 FEW040 FEW110 SCT130 BKN250` | Same |
| PVD | 2026-02-26 16:51 | 25000 | 99999 | `COR … FEW250` | The layer columns still hold the original report's layers (`FEW FEW BKN`); the corrected text has only `FEW250` |

None of the five changes the flight category (VFR either way). The layer columns `skyc*`/`skyl*` are left as IEM decoded them.

### 9.3 Hourly table

- Grid: 12 stations × 3,624 UTC hours (2025-11-01 00Z – 2026-03-31 23Z) = 43,488 rows, key (`station`, `hour`).
- Representative report: the latest routine report of the hour; if none, the latest SPECI of the same hour. `source` =
  `routine` (43,180 hours) / `speci` (53) / `none` (255; ISP 84, BOS 37, PVD 25, ALB 23, MHT 23, …, JFK 0).
- `none` rows have all weather columns `NaN` and `n_reports_in_hour = 0`. **No value is carried across hours** (checked: every
  representative report lies inside its own hour). Station coordinates are not in the hourly table (static attributes will come from OurAirports).
- Extra columns: `n_reports_in_hour` (all reports in the hour), `flight_cat_worst_in_hour` (worst known category among them), `spread_f`.
  In 985 hours the worst-in-hour category is worse than the representative one (e.g. a short IFR spell between two VFR routine reports).
- 130 hours have a report but no representative category (incomplete report); in 7 of them another report of the same hour has a
  category. The rule is applied as agreed (the routine report wins), so these stay `NaN`; `flight_cat_worst_in_hour` still shows the SPECI category.

Flight category of the representative report, hours with a known category (43,103):

| VFR | MVFR | IFR | LIFR |
|---|---|---|---|
| 80.4 % | 8.7 % | 5.7 % | 5.2 % |

By month the share of VFR falls from 86.3 % (Nov) to 74.4 % (Mar); LIFR is highest at ORH (9.2 %), ACK (8.3 %) and HPN (7.0 %).

### 9.4 Decisions for user review (version 1) — resolved on 2026-12-09, see §9.5

- **BOS 2026-03-16 22:46 (SPECI), `0SM … FG`** with runway visual range `P6000FT`; the reports 2 minutes before and after say `9SM`, and
  the 22:48 report repeats it with `9SM` and without `FG`. Very probably a wrong report. **Kept as reported** (conservative: no value changed
  without the owner). Effect: `flight_cat = LIFR` for that report and `flight_cat_worst_in_hour = LIFR` for BOS 2026-03-16 22Z
  (the representative 22:54 report is VFR). Option: drop the report like the ALB stray report (F8).
- **EWR 2026-03-16 10:46 / 10:51, `0SM`** with `SFC VIS 3/4`: LIFR either way (ceiling `OVC002`), kept.

### 9.5 User decisions 2026-12-09 → version 2

The project owner decided both review points of §9.4 on 2026-12-09 ("apply both and log them").

**Versioning.** Before re-running, every METAR output of the chain was **moved** (not deleted) to `data/archive/2026-12-09_v1/`
(same sub-folders: `interim/` 7 files, `processed/` 2 files; plus a copy of this log). The executed notebooks of version 1 are copied to
`notebooks/archive/2026-12-09_v1/`. Then `metar_02_errors` → `metar_03_missing` → `metar_04_final` were re-run (0 errors).

**Decision 1 — drop the BOS stray report (fix F10, in `metar_02_errors`, "Fix 8b").**

| Station | Valid (UTC) | Old | New | Raw evidence | Reason |
|---|---|---|---|---|---|
| BOS | 2026-03-16 22:46 (SPECI) | row present (`vsby` 0, `FG`, LIFR) | **row dropped** | `KBOS 162246Z 19018G29KT 0SM R04R/P6000FT -RA FG FEW009 SCT016 BKN090 OVC150 …` | Runway visual range `P6000FT` contradicts 0 SM; 22:10 and 22:54 report `9SM`; the 22:48 report repeats this one with `9SM` and without `FG` |

**Decision 2 — representative report of an hour (in `metar_04_final`).** Candidates are only the reports of the same hour (no cross-hour fill):
1. the latest routine report with a known `flight_cat`; 2. else the latest report (routine or SPECI) with a known `flight_cat`;
3. else (no report of the hour has a category) the latest routine report, or without one the latest SPECI. `source` = type of the chosen
report. New column `cat_source_note` (text) marks the hours where rule 2 chose a different report than version 1's rule
("latest routine, else latest SPECI"). For rule 3 the version-1 choice was kept, so hours without any known category are unchanged.

**Verification against version 1** (scripted comparison, key = station + valid / station + hour):

| File | v1 | v2 | Difference |
|---|---|---|---|
| `interim/metar_fixed.parquet` | 52,119 × 33 | 52,118 × 33 | only the BOS 22:46 row dropped; all other rows identical |
| `interim/metar_missing.parquet`, `interim/metar_clean.parquet` | 52,119 × 23 | 52,118 × 23 | same |
| `processed/metar_reports_with_target.parquet` | 52,119 × 28 | 52,118 × 28 | same |
| `interim/metar_fix_log.csv` | 25 entries | 26 | + the BOS row entry |
| `interim/metar_missing_log.csv` | — | — | only the "non-empty values" counts of 5 dropped columns (−1 each: relh, feel, peak_wind_*) |
| `interim/metar_format_log.csv` | trace 7,559; rows 52,119 | 7,558; 52,118 | the dropped report had `P0000` (trace) |
| `interim/metar_target_log.csv` | 5 | 5 | identical |
| `processed/metar_hourly.parquet` | 43,488 × 27 | 43,488 × 28 | + `cat_source_note`; **8 rows differ**, listed below; all other 43,480 rows identical |

| Station | Hour (UTC) | v1: report → category | v2: report → category | Note |
|---|---|---|---|---|
| BOS | 2026-03-16 22Z | routine 22:54 → VFR; 4 reports, worst LIFR | routine 22:54 → VFR; 3 reports, worst MVFR | decision 1 |
| ACK | 2026-03-11 00Z | routine 00:53 → NaN | SPECI 00:01 → LIFR | rule 2 |
| ACK | 2026-03-11 03Z | routine 03:53 → NaN | SPECI 03:24 → LIFR | rule 2 |
| ALB | 2026-03-08 11Z | routine 11:51 → NaN | SPECI 11:34 → IFR | rule 2 |
| ISP | 2026-01-27 05Z | routine 05:56 → NaN | SPECI 05:06 → LIFR | rule 2 |
| ISP | 2026-02-23 08Z | routine 08:56 → NaN | SPECI 08:38 → LIFR | rule 2 |
| PVD | 2026-02-07 05Z | routine 05:51 → NaN | SPECI 05:58 → IFR | rule 2 |
| PVD | 2026-02-07 06Z | routine 06:51 → NaN | SPECI 06:07 → IFR | rule 2 |

New totals: `source` routine 43,173 / speci 60 / none 255; known `flight_cat` in 43,110 hours (v1: 43,103); distribution unchanged at one
decimal (VFR 80.4 %, MVFR 8.7 %, IFR 5.7 %, LIFR 5.2 %).

---

## 10. TAF (notebooks `taf_01_story` … `taf_04_final`, 2026-12-09)

Raw data: 12 files `data/raw/taf/K*_taf_2025-11_2026-03.csv`, **70,127 rows = one row per TAF group**, 13,826 products
(`product_id`): 7,253 routine, 6,342 amendments (`AAx`), 187 corrections (`CCx`), 44 delayed/re-sent (`RRx`).
Group types: base 13,829 (IEM calls it `ftype = "Observation"`, but it is the first **forecast** group), `FM` 48,643, `TEMPO` 4,724,
`PROB30` 2,931, **no `BECMG`**. Routine TAFs are issued ~40 min before 00/06/12/18 UTC. The TAF header with the validity period is not in
the files. Decisions marked *conservative* were taken without the owner and are listed for review in §10.4.

### 10.1 Errors (`taf_02_errors`)

Checks with no finding: product ↔ station/issue time consistency (the only 3 rows whose issue time differs from the product id are one JFK
product re-sent 4 minutes later, `RRD`, not an error), `is_amendment` ↔ `AAx` suffix, `is_tempo` ↔ `Temporary`, physical ranges (wind,
gust ≤ wind, direction, visibility 0–6.01, cloud heights 0–35,000 ft and ascending, wind shear), FM/TEMPO/PROB start times vs the text.
Every decoded field was compared with an independent decoder of the group text; all differences fall into the causes fixed below.

| Step | Rows | Old | New | Evidence | Reason |
|---|---|---|---|---|---|
| B1 duplicates | 19 rows dropped | exact copy | — | 3 products (ALB 2026-03-17 11:20, ALB 2026-03-23 11:20, JFK 2025-12-06 05:39) list every group twice | double ingestion by IEM |
| B2 second base group | 3 rows dropped | 2nd base group | — | same 3 products: `25010G17KT` vs `VRB05KT` (ALB 03-17), `OVC020` vs `OVC015` (ALB 03-23), `04006KT` vs `36006KT` (JFK) | two versions under one id; **first kept** (*conservative*, same flight category either way) |
| B3 end time | 15 | e.g. `2025-11-17 00:00` | `2025-12-01 00:00` | `TEMPO/PROB30 ddhh/dd24` on the last day of a month (e.g. `3022/3024`) | IEM decoded "hour 24" at month end to a wrong date; re-decoded from the text (the other 515 groups ending at hour 24 were right) |
| B4 VRB wind | 4,237 groups | `sknt`/`gust` NaN (27 groups: `drct`/`sknt` = wind-shear values, e.g. 270/25) | `sknt` from text, `gust` 0.0 (no G), `drct` NaN | `VRB03KT`, `VRB05KT … WS020/21045KT` | IEM did not decode variable winds and in 27 cases copied the `WS` group into the surface wind |
| B5 `AMD NOT SKED` | 1,344 | `presentwx` contains `AMD`, `NOT`, `SKED` | tokens removed | remark `AMD NOT SKED` at the end of the TAF | a remark, not weather |

Result: `data/interim/taf_fixed.parquet` **70,105 × 19**; `taf_fix_log.csv` 9,855 entries (9,833 changed cells + 22 dropped rows); the notebook checks
that exactly the logged cells changed.

**Kept on purpose**
- **21 rows whose `raw` text is a copy of the product's base group** (5 products: ACK 2026-01-08 02:16 (1 row), BOS 2026-01-06 09:02 (3),
  HPN 2026-01-02 08:33 (3), JFK 2026-01-06 20:37 (9), PVD 2026-01-03 17:20 (5)). Their decoded columns differ from the text and look like real FM/TEMPO/PROB groups, so the
  decoded values are kept; they cannot be checked (*conservative*).
- **Validity inferred:** 30 h at BDL, BOS, EWR, JFK, LGA; 24 h at the 7 others (from the latest time mentioned in routine TAFs). Routine
  TAFs start at the nearest synoptic hour; amendments/corrections keep the end of the routine TAF before them.
- **2 FM groups after the inferred end of their TAF**, kept: ACK 2026-01-09 11:42 `FM102000` (32 h after the cycle; probably a typo) and
  PVD 2025-12-20 14:38 `FM211300` (off-schedule TAF; 25 h after 12 UTC, valid if the forecaster meant the 18 UTC cycle). No effect:
  `taf_04_final` builds only hours inside the validity.

### 10.2 Missing values, lists, types (`taf_03_missing`)

An empty field in a `TEMPO`/`PROB30` group means **unchanged** (only changing elements are coded); in base/`FM` groups wind, visibility and
clouds are always present (after B4), and empty weather / wind shear mean **did not happen**; `fx_valid_end` is not applicable to base/`FM`.
No value is filled from another group (applying the prevailing values to a TEMPO group is done in `taf_04_final`, as the code defines).

| Change | Rows | Old | New | Reason |
|---|---|---|---|---|
| `gust` | 41,217 | `0.0` | `NaN` | wind group without `G` = no gust; same convention as the METAR `gust` column (checked: never 0.0 with a `G` group) |
| `skyc`, `skyl` | all | list as text | `skyc1–3`, `skyl1–3` (max 3 layers; SKC height `NaN`) | ordinary columns, as METAR; round trip checked |
| `presentwx` | all | list as text | `wx` (space-separated string, `NaN` if empty) | as METAR `wxcodes` |
| `station` | all | `KBOS` | `BOS` | same codes as METAR (join key) |
| `valid`, `fx_valid`, `fx_valid_end` | all | text | `issue_time`, `group_start`, `group_end` (datetime UTC) | types; formatting back gives the original text |
| `ftype` | all | `Observation`/`Forecast`/`Temporary`/`Probability 30` | `group_type` `BASE`/`FM`/`TEMPO`/`PROB30` | the base group is a forecast |
| `is_tempo`, `is_amendment` | all | booleans | dropped; `product_type` = routine/delayed/amendment/correction from the id suffix | redundant (equivalence checked) |
| `visibility` | all | name | `vsby` | as METAR; `P6SM` stays `6.01` (= more than 6 SM) |

Output: `data/interim/taf_clean.parquet` **70,105 × 22** + `taf_format_log.csv`.

### 10.3 Hourly forecast table (`taf_04_final`)

- One row per product and forecast hour `[HH, HH+1)` from the issue time (rounded up to the hour) to the end of the validity.
  Key (`station`, `issue_time`, `product_id`, `valid_hour`); `lead_h` = valid hour − issue hour (integer).
- **Prevailing forecast** = base or last `FM` group started by `HH:30` (159 `FM` groups start at a minute other than :00):
  `fc_drct`, `fc_sknt`, `fc_gust` (the forecast wind), `fc_vis`, `fc_wx`, `fc_ceiling_ft` (99999 = no ceiling), `fc_flight_cat`
  (same FAA rule/categories as METAR), `fc_group_start` for tracing.
- `fc_tempo_worst_cat`, `fc_prob30_worst_cat`: worst category of the TEMPO/PROB30 groups overlapping the hour (cut at the validity end);
  visibility/clouds they do not give are taken from the prevailing group of the same product and hour.
- `is_latest`: the newest product issued at or before the start of the hour (amendments supersede earlier TAFs from their issue time);
  `superseded_at`: issue time of the station's next product. Exactly one latest product per station-hour (checked).
- **Output:** `data/processed/taf_hourly.parquet` **351,161 × 18**; 43,760 station-hours have a latest TAF (incl. hours into April 2026 from
  TAFs issued on 31 March).

`fc_flight_cat` distribution: all rows VFR 77.8 % / MVFR 10.1 % / IFR 8.2 % / LIFR 3.9 %; latest TAF only 79.7 / 9.6 / 6.2 / 4.5 %.

**Agreement check** (latest TAF issued before the hour, lead 1–6 h, vs `metar_hourly.flight_cat` v2; 42,951 pairs): **86.2 %** agree.

| observed \ forecast | VFR | MVFR | IFR | LIFR |
|---|---|---|---|---|
| VFR | 32,772 | 1,428 | 248 | 93 |
| MVFR | 1,280 | 1,738 | 587 | 110 |
| IFR | 242 | 664 | 1,173 | 370 |
| LIFR | 84 | 210 | 624 | 1,328 |

Per lead 84.9–87.4 %; per station 82.6 % (ORH) – 89.5 % (EWR). Of the 1,200 observed IFR/LIFR hours forecast as MVFR/VFR, a TEMPO/PROB30 group
of the same TAF mentioned IFR or worse in 368 (30.7 %).

### 10.4 Decisions for user review (TAF)

1. **Validity period inferred** (24 h / 30 h, cycle by nearest synoptic hour). The TAF header is not in the IEM files. Alternative: download
   the full TAF text from IEM to read the exact validity.
2. **B2:** three products with two different base groups → first one kept (flight category identical either way).
3. **21 rows with a wrong `raw` text** → decoded values kept unchecked (alternative: drop these 21 FM/TEMPO/PROB groups,
   which changes the forecast of the products they belong to).
4. **Mid-hour rule** for `FM` groups starting at a minute other than :00 (alternative: start of the hour).
5. **TAF gust `0.0` → `NaN`** to match the METAR convention for "no gust".



---

## 11. OurAirports (notebooks `airports_01_story` … `airports_04_final`, 2026-12-09)

Raw: `airports.csv` (86,492 airports, world) and `runways.csv` (49,943 runways), kept untouched. Scope: our 12 airports (found by ICAO
`ident`; `ident` = `icao_code` = `gps_code`, `iata_code` = `local_code` = METAR station code) and their 36 runways.
The files describe the airports **as of the download (2026-12-07)**, not necessarily winter 2025–26.

### 11.1 Errors (`airports_02_errors`) — nothing to fix

| Check | Result |
|---|---|
| Duplicated `id`, `ident`, `icao_code`, `iata_code`, `gps_code` (whole file) | 0 |
| Other rows using one of our codes | 6 small foreign airfields/heliports (AR, MX, CO) with `local_code` BOS/HPN/ACK/LGA — not a conflict (we select by ICAO) |
| Position vs METAR sensor position | ≤ 0.78 NM (JFK); all the same airports |
| Elevation (ft) vs METAR elevation (m × 3.28084) | within ±12 ft, except **MHT 266 ft vs 233 ft (71 m)**: METAR gives the sensor elevation in whole metres; 266 ft is the published field elevation → `elevation_ft` from OurAirports used |
| Runway length vs end coordinates | within 0.7 % |
| True heading vs bearing between the ends | within 0.8°; the two ends always 180° apart |
| True heading − designator × 10 | −8° … −20° (designators are magnetic; ~13–15° W variation) — consistent |
| Width / length ranges | all plausible |
| Closed runways | ACK 12/30, BDL 1/19, ISP 10/28, LGA helipad H1 — real, kept with `closed`, excluded from the final features |

### 11.2 Missing values and formats (`airports_03_missing`)

Missing: `home_link` (3), `keywords` (4) = not provided; displaced thresholds (25 of 36 runway ends) = **no displaced threshold**
(kept `NaN`, as "did not happen" elsewhere); helipad end coordinates/headings = not applicable. Nothing needed downstream is missing.

| Change | Rows | Old | New |
|---|---|---|---|
| runway designators | 3 | `1`, `4L`, `4R` (BDL, EWR) | `01`, `04L`, `04R` |
| `lighted`, `closed` | 36 | 0/1 | bool |
| `scheduled_service` | 12 | yes/no | bool |
| new `station` column | all | — | 3-letter code (join key) |

### 11.3 Final tables (`airports_04_final`)

- `data/processed/airports.parquet` **12 × 16**: `station`, `icao`, `name`, `type`, `municipality`, `iso_region`, `lat`, `lon`,
  `elevation_ft`, `n_runways_open`, `longest_runway_ft`, `longest_runway`, `has_hard_surface_runway`, `main_runway_heading_degT`
  (true heading of the longest runway's low end), `runways_open` (longest first), `runway_axes_degT` (distinct axes 0–179°).
  Only open runways are counted; hard surface = `ASP*`, `CON*`, `PEM` (all 12 airports have one).
- `data/processed/airport_distances.parquet` **12 × 13**: great-circle (haversine, R = 3440.065 NM) distance matrix, `station` + one column
  per station. Nearest pairs: JFK–LGA 9.3 NM, EWR–LGA 14.5; farthest ALB–ACK 189.5 NM.

## 12. PIREP (notebooks `pirep_01_story` … `pirep_04_final`, 2026-12-09)

Raw file `data/raw/pirep/pireps_NE_r3deg_2025-11_2026-03.csv` (32,670 × 11, IEM archive, 3° around 41.5N 72.5W) — read only, all
changes on a copy. A draft run of 02/03 (before two extra FL rules) was moved to `data/archive/2026-12-09_pirep_draft/`.

### 12.1 Errors (`pirep_02_errors`)

| Check / fix | Rows | Result |
|---|---|---|
| time outside 2025-11-01 … 2026-03-31, `VALID` ≠ `/TM` | 0 | OK |
| lat/lon (0,0), missing, outside the 3° circle | 0 | OK (the circle is in degrees: 180 NM N/S, ~135 NM E/W) |
| flight level: archive multiplies the first 3 digits by 100 (`/FL7000` → 70,000 ft, `/FL600` → 60,000) | 269 | value taken as written in feet (4 digits, or FL×100 > 51,000 ft, or `/FL900F`); confirmed by `/TA` (−3…−9 °C) |
| flight level not decoded by the archive (`/FL20`, `/FL 035`, `/FLF110`, `/FL070-`) | 401 | decoded (×100) |
| `ICING`/`TURBULENCE` cut at every `/` (`LGT/MOD RIME` → `LGT`, `+/-10KT` → `+`, `/IC /IC LGT RIME` → empty) | 29 / 181 | fields re-cut from `REPORT` (`ic_text`, `tb_text`, `rm_text`); field presence identical to the archive |
| duplicates: same minute + aircraft + position + FL (same report in 2 bulletins, re-typed) | 1,066 | 1,038 groups merged → **31,604 reports**; longest text kept, all texts joined with ` | `, `n_copies`, `product_ids` kept |
| copies disagree UA/UUA (110 groups) | 52 | `urgent` = True if **any** copy was UUA — *decision for user review* |

### 12.2 Missing values and decoding (`pirep_03_missing`)

- `/IC` or `/TB` absent (archive `None`) = **not reported**, not "none" → `ic_reported`/`tb_reported` = False, intensity NaN.
  `NEG`/`NONE`/`SMOOTH` = reported none (code 0). Field present without an intensity word (`RIME`, `+/-10KT`, `CHOP`) = reported, intensity NaN
  (86 icing / 181 turbulence).
- `fl_ft` NaN (3,620) kept; the reason is in `fl_note`: descent 2,427, unknown 546, climb 296, surface 254, not decodable 76, approach 21.
- Intensity → ordered category `NEG<TRC<LGT<LGT-MOD<MOD<MOD-SEV<SEV<EXTRM` + code 0…7 (`ic_level`, `tb_level`): spelling variants mapped
  (LT, LIGHT, LGHT, MDT, SVR, ...); a range joined by `-`, `/`, `TO`, `OCNL`, `INTMT` → `LGT-MOD` / `MOD-SEV` (other ranges → upper end);
  several layers or copies → highest. 22 test texts asserted.
- Type: icing RIME/CLR/MX/MULTI, turbulence CHOP/CAT/LLWS/MWAVE/MULTI (NaN = no type word). Altitudes written in the field →
  `*_alt_min_ft`, `*_alt_max_ft` (NaN = at the aircraft level). `llws` flag (LLWS, ±n KT, GAIN/LOSS in `/TB` or `/RM`): 3,940 reports.
- Text columns → category; `time` = datetime UTC.

| Intensity | NEG | TRC | LGT | LGT-MOD | MOD | MOD-SEV | SEV | EXTRM | no intensity | not reported |
|---|---|---|---|---|---|---|---|---|---|---|
| icing | 1,295 | 486 | 4,228 | 271 | 781 | 10 | 14 | 0 | 86 | 24,433 |
| turbulence | 2,409 | 3 | 5,346 | 2,234 | 4,523 | 107 | 94 | 8 | 181 | 16,699 |

### 12.3 Final tables (`pirep_04_final`)

- `data/processed/pirep_clean.parquet` **31,604 × 28**: one row per report — time, location, urgent, aircraft, lat/lon, `fl_ft`/`fl_note`,
  `artcc`, icing and turbulence (reported, intensity, level, type, altitudes), `llws`, original texts, `n_copies`, `product_ids`.
- `data/processed/pirep_hourly_features.parquet` **43,488 × 22**: key (`station`, `hour`) = exactly the `metar_hourly` grid. 20 counts
  `<feature>_<50|100>nm_<1|3>h` with feature ∈ `pirep_all`, `ice_lgt` (≥ LGT), `ice_mod` (≥ MOD), `turb_mod` (≥ MOD), `urgent` (UUA).
  **No look-ahead:** hour h counts reports in [h, h+1h) (1 h) or [h−2h, h+1h) (3 h), i.e. only up to the end of hour h. Distance = haversine
  from the `airports.parquet` reference point. Checked: 300 random rows recomputed by brute force, windows/radii nested.

| Month | reports | urgent | icing ≥ LGT | icing ≥ MOD | turb ≥ MOD |
|---|---|---|---|---|---|
| 2025-11 | 7,720 | 786 | 1,589 | 226 | 1,184 |
| 2025-12 | 6,401 | 744 | 999 | 155 | 1,108 |
| 2026-01 | 5,284 | 317 | 960 | 170 | 703 |
| 2026-02 | 4,776 | 271 | 677 | 106 | 649 |
| 2026-03 | 7,423 | 483 | 1,079 | 148 | 1,088 |

### 12.4 Decisions for user review (PIREP) — all five kept as implemented (user approved design 2026-12-09)

1. **UA/UUA disagreement between copies** → urgent if any copy is UUA (52 reports changed). Alternative: keep the first copy's value.
2. **`LGT-MOD` is below `MOD`** → counts for `ice_lgt` but not for `ice_mod` / `turb_mod`. Alternative: count LGT-MOD as ≥ MOD
   (turbulence ≥ MOD would rise from 4,732 to 6,966 reports).
3. **Edge of the data:** the raw file stops at 3° from the centre, so part of some 100 NM circles has no data: ACK 61%, EWR 79%, ALB 81%,
   BOS/MHT 82% covered (50 NM: all 100% except ACK 78.5%). Their `*_100nm_*` counts are lower bounds.
4. **Publication delay ignored:** reports are counted by observation time (`/TM`), not by when the bulletin was sent (usually minutes later).
5. Lowest cloud base (`/SK`, in 24% of reports) was **not** extracted (free text, optional in the brief).

**Status 2026-12-09:** items 1–5 **kept as implemented (user approved design 2026-12-09)**.

## 13. Final ML dataset (notebook `final_01_ml_dataset`, 2026-12-09)

Design approved by the project owner on 2026-12-09. Train/test split is **not** part of this step (a teammate does it). The notebook only
reads `data/processed/` tables (no raw file, no interim file is changed) and writes three new files:

- `data/processed/ml_dataset.parquet` **217,440 × 90** (3.2 MB), `data/processed/ml_dataset.csv` same content (115 MB, < 200 MB limit),
- `data/processed/ml_dataset_README.md`: data dictionary (every column: type, unit, source, meaning, how NaN arises), row definition,
  timing rule, limitations, a note that splitting should be by time. The notebook asserts that all 90 columns are documented.

**Row and timing rule.** Row = station × decision time `t` × lead `h` ∈ {1…5}. `t` = **end** of a METAR hour bin `[HH, HH+1)`; features use only
data with timestamp < `t` (TAF issue ≤ `t`). `target_time = t + h`; label = `flight_cat` of the hour bin ending at `target_time`
(+ `label_worst_in_hour`, `label_source`, `has_label`). No row dropped (2,066 rows without label, `has_label = False`).

| Block | Columns | Rule |
|---|---|---|
| Keys + label | 9 | `station`, `t`, `h`, `target_time`, `has_label`, `label`, `label_worst_in_hour`, `label_source`, `label_obs_time` (audit) |
| METAR (bin `t − 1h`) | 30 | current category, vis, ceiling, temp/dew point/spread, wind speed/gust, direction as sin/cos (calm → 0,0 + `is_calm`; VRB/missing → NaN + `is_vrb`), altimeter + 3 h change, precipitation (trace 0.001), 8 weather flags (substring of the codes; `<NA>` if no report), category lags 1–3 h, `n_reports_in_hour` |
| TAF | 13 | latest product with `issue_time ≤ t` (ties → later `product_id`), its forecast for the target hour; `taf_age_h`, `taf_lead_h`, `taf_covers_target` (False only before the first TAF, 170 rows) |
| PIREP | 20 | `pirep_hourly_features` of bin `t − 1h` (counts before `t`), renamed with the `pirep_` prefix |
| Static / calendar | 8 | elevation, longest runway, lat/lon; `hour_utc`, `hour_local` (America/New_York, DST), `month`, `day_of_week` (local) |
| Codes | 10 | every flight-category column also as `Int8` code LIFR=0 … VFR=3 (`<NA>` missing) |

**Leakage tests (in the notebook).** `target_time = t + h` for all rows; all `metar_obs_time` in `[t − 1h, t)`; all `taf_issue_time ≤ t`;
all `label_obs_time` inside the target bin and ≥ `t`; key unique; 500 random rows recomputed from `metar_reports_with_target`,
`taf_hourly` (latest product search) and `pirep_clean` (brute-force counts) — all equal.

**Results.** Label at every lead: VFR 80.4 %, MVFR 8.7 %, IFR 5.7 %, LIFR 5.2 % (h = 1: 34,657 / 3,736 / 2,457 / 2,248; no label 390–436).
Rows with label and TAF forecast: 215,208. Missing values in 53 of 90 columns; large shares only where NaN means "none":
`fc_prob30_worst_cat` 98.2 %, `fc_tempo_worst_cat` 94.7 %, `gust` 72.3 %, `fc_gust` 67.5 %; all other columns ≤ 3.8 %
(`alti_change_3h` 3.8, `p01i` 3.0, `alti` 2.7, wind direction 1.9, label 0.95, METAR features ≈ 0.6–0.9, TAF features 0.08).

**Not done (open):** gap filling of hours without a METAR (group decision), train/test split (teammate).


---

## 14. Derived features for the agent (package `flight_agent/data/store.py`, maintained by the agent code)

_This section was written by the agent-code maintainers; on main it was section 3 and is referenced as such in README.md and flight_agent/data/store.py._

- **Inputs (read-only, only `data/raw`):** `data/raw/metar/<ICAO>_metar_*.csv`, `data/raw/taf/<ICAO>_taf_*.csv`, `data/raw/pirep/pireps_*.csv`, `data/raw/ourairports/*.csv`.
- **METAR corrections in code (since 2026-12-08):** the agent no longer reads `data/interim/metar_fixed.parquet`. The corrections of section 1 (26 since the BOS 2026-03-16 22:46 stray report was added on 2026-12-09) are applied to the raw files by `flight_agent/data/metar_fixes.py` (`KNOWN_FIXES`). Duplicate (station, time) pairs are dropped, keeping the last. Range checks follow (visibility 0–15 SM, wind 0–120 kt, gust 0–150 kt, direction 0–360°, temperature −40–115 °F, dew point −60–90 °F, altimeter 27.5–31.5 inHg): a value outside its range is set to missing, never guessed. A VRB wind loses its direction. Every change is written to `data/processed/metar_corrections_applied.csv`. On the 2025-26 files the result is identical to `metar_fixed.parquet` in every column (checked column by column), and the range checks change nothing further. The range checks exist for raw files added later.
- **Output:** cache `data/processed/store_v7.pkl` (plus fitted models `weather_hmm.pkl`, `approach_bn.pkl`). Delete the cache to rebuild.
- **Added columns (derived, METAR):** `ceiling` (lowest BKN/OVC/VV layer; 99,999 ft if none), `vis` (`vsby`, missing → 10 SM), `faa_category` (VFR/MVFR/IFR/LIFR per FAA AIM 7-1-7), `category` (same, plus 4 = BLM when below CAT I minimums 200 ft / ½ SM), `below_mins`, `alt_mins_ok` (600 ft / 2 SM), `precip` (none/rain/snow/freezing; BLSN and FZFG are not counted as precipitation), `gust_kt` (gust, else mean wind), `source_id` (provenance key).
- **TAF:** rows grouped by `product_id`; base groups (`Observation`, `Forecast`/FM) end at the next base group or 30 h after issue; `TEMPO`/`PROB30/40` groups are kept as time-scoped exceptions, missing elements inherited from the prevailing base group; `visibility` 6.01 = P6SM.
- **PIREP:** duplicate re-broadcasts dropped (same time, aircraft, position, level); icing/turbulence text mapped to 0–3 severity; LLWS / wind-shear / "loss on final" remarks flagged.
- **Airports:** the 12 stations' coordinates, longest open runway and runway headings (for crosswind).
- **Train/test split:** models are fitted on reports before 2026-02-01 only.

---

## 15. More winters: 2015-16 to 2024-25 (added 2026-12-09)

- **Source:** the same three IEM queries as for 2025-26 (see `data/raw/README.md`), one file per station and winter
  (Nov 1 – Apr 1), downloaded with `python -m flight_agent.data.fetch_iem --winters 2015-2024`. Files are stored exactly as
  returned; `data/raw/downloads_manifest.csv` records URL, rows, bytes and time of every download.
- **Cleaning:** the 26 hand corrections of section 1 concern 2025-26 only. All other winters go through the automatic steps
  of section 14: duplicate (station, time) pairs dropped, range checks (out-of-range value → missing, never guessed), VRB wind
  → no direction. 12 range corrections in the ten new winters, all logged in `data/processed/metar_corrections_applied.csv`.
- **PIREP files:** some report texts begin with a double quote (`"STILL IN THE SOUP" ...`). IEM never quotes fields, so the
  files are read with quoting switched off (`csv.QUOTE_NONE`); the 2025-26 file parses identically either way.
- **Totals after loading:** 579,077 METARs (579,078 before the BOS correction), 161,989 TAF products and 217,504 PIREPs (after removing re-broadcasts), 2015-11-01 to
  2026-03-31. Store cache `data/processed/store_v6.pkl` (`store_v7.pkl` after the BOS correction: one METAR fewer).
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
