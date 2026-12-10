# ml_dataset — data dictionary

Model-ready table for the flight decision agent: **will the flight category at a destination airport be LIFR / IFR / MVFR / VFR
in 1–5 hours?** It was built by `notebooks/final_01_ml_dataset.ipynb` from the cleaned tables in `data/processed/`:
`metar_hourly`, `taf_hourly`, `pirep_hourly_features`, `airports` and, for the checks, `metar_reports_with_target` and `pirep_clean`.
Every cleaning step is described in `reports/data_processing_log.md` (§8–§13).

- Files: `ml_dataset.parquet` (types preserved, **use this**) and `ml_dataset.csv` (same content as text; categories become strings,
  `<NA>`/`NaN` become empty cells, times are ISO-8601 UTC).
  Reading: `pd.read_parquet("ml_dataset.parquet")` (needs `pyarrow`) keeps every type. For the CSV use
  `pd.read_csv("ml_dataset.csv", low_memory=False, parse_dates=["t", "target_time", "label_obs_time", "metar_obs_time", "taf_issue_time"])`;
  boolean columns with missing values (`is_calm`, `is_vrb`, `wx_*`) come back as text `True`/`False`/empty, and the ordered category
  order (LIFR < IFR < MVFR < VFR) is lost, so prefer the `*_code` columns or the parquet file.
- Size: **217,440 rows × 90 columns** = 12 airports × 3,624 decision hours × 5 leads.
- Airports (`station`): ACK, ALB, BDL, BOS, EWR, HPN, ISP, JFK, LGA, MHT, ORH, PVD. Period: decision times 2025-11-01 01Z – 2026-04-01 00Z.
- **Train/test split is not done here.** Suggestion only (the teammate decides): split **by time** (for example the last weeks as the test
  set, or blocked by `t`), not randomly. The 5 leads of one `(station, t)` share all their features, and neighbouring hours are strongly
  correlated, so a random split would leak information between train and test.

## Row definition and timing rule

| Item | Definition |
|---|---|
| Row | one destination `station` × decision time `t` × lead `h` ∈ {1, 2, 3, 4, 5} hours |
| METAR hour bin | `[HH:00, HH+1:00)` UTC. The hour's representative report is the latest routine report in the bin (else the latest SPECI) |
| `t` | **the END of a METAR hour bin** (bin 14Z → `t` = 15:00Z). Every feature uses only data with a timestamp **< `t`** (TAF: issue time ≤ `t`) |
| `target_time` | `t + h`, also the end of an hour bin |
| label | flight category of the hour bin `[target_time − 1h, target_time)`. For `h = 1` that is the next hour's observation (14Z bin decides → label from the 15Z bin, observed ~15:5x) |
| missing label | rows are never dropped; `has_label = False` when the target hour has no usable report (`label_source` `none`) or no category, or lies after the end of the data. Filter with `has_label` |

Checked in the notebook: `target_time = t + h` for all rows; every METAR feature report lies in `[t − 1h, t)`; every TAF was issued ≤ `t`;
every label observation lies in the target bin and at or after `t`; 500 random rows were recomputed from the source tables (METAR reports,
TAF products, PIREP reports) with the same values.

## Flight category

FAA rule (worse of ceiling and visibility): **VFR** ceiling > 3,000 ft and visibility > 5 SM; **MVFR** 1,000–3,000 ft or 3–5 SM;
**IFR** 500–<1,000 ft or 1–<3 SM; **LIFR** < 500 ft or < 1 SM. Ceiling = lowest BKN/OVC/VV layer.
Category columns are **ordered categoricals** `LIFR < IFR < MVFR < VFR`; every one also has an integer copy `<name>_code`
(pandas `Int8`: LIFR = 0, IFR = 1, MVFR = 2, VFR = 3, `<NA>` = missing).

## Columns

Sources: **M** = `metar_hourly` (hour bin `t − 1h` for features, bin `target_time − 1h` for the label), **T** = `taf_hourly`,
**P** = `pirep_hourly_features`, **A** = `airports`, **D** = derived here.

### Keys and label

| Column | Type | Unit | Source | Meaning | NaN when |
|---|---|---|---|---|---|
| `station` | category | – | M | destination airport, 3-letter code | never |
| `t` | datetime UTC | – | D | decision time = end of the METAR hour bin | never |
| `h` | int | hours | D | lead time, 1–5 | never |
| `target_time` | datetime UTC | – | D | `t + h` = end of the label's hour bin | never |
| `has_label` | bool | – | D | `label` is known | never |
| `label` / `label_code` | ordered category / Int8 | – | M | **target**: flight category of the representative report of the target hour | no report in that hour, report without visibility/ceiling, or target after 2026-04-01 00Z (0.95%) |
| `label_worst_in_hour` / `label_worst_in_hour_code` | ordered category / Int8 | – | M | worst category of all reports (routine + SPECI) in the target hour; alternative, more cautious target | same as `label` |
| `label_source` | category | – | M | `routine`, `speci`, `none` (no report in the target hour), `after_end_of_data` | never |
| `label_obs_time` | datetime UTC | – | M | observation time of the label report (audit only, **not a feature**) | no report in the target hour |

### METAR features (observation at `t`, i.e. the last report before `t`)

| Column | Type | Unit | Source | Meaning | NaN when |
|---|---|---|---|---|---|
| `metar_obs_time` | datetime UTC | – | M | time of the report the features come from (audit; always in `[t − 1h, t)`) | hour without a report (0.59%) |
| `metar_source` | category | – | M | `routine`, `speci`, `none` | never |
| `n_reports_in_hour` | int | count | M | all reports in the hour (many SPECIs = changing weather) | never (0 if none) |
| `cur_flight_cat` / `cur_flight_cat_code` | ordered category / Int8 | – | M | current flight category | no report, or report without visibility/ceiling |
| `cur_flight_cat_worst_in_hour` / `cur_flight_cat_worst_in_hour_code` | ordered category / Int8 | – | M | worst category in the hour | same |
| `flight_cat_lag1` / `flight_cat_lag1_code`, `flight_cat_lag2` / `flight_cat_lag2_code`, `flight_cat_lag3` / `flight_cat_lag3_code` | ordered category / Int8 | – | M | category 1, 2, 3 hours before `cur_flight_cat` (bins `t − 2h`, `t − 3h`, `t − 4h`) | that hour has no category; first 1–3 hours of the period |
| `vsby` | float | statute miles | M | visibility (10 = 10 SM or more) | not reported |
| `ceiling_ft` | float | ft AGL | M | lowest BKN/OVC/VV layer; **99999 = no ceiling** | no sky group |
| `tmpf`, `dwpf` | float | °F | M | temperature, dew point | not reported |
| `spread_f` | float | °F | M | `tmpf − dwpf` (small spread → fog/low cloud risk) | either missing |
| `sknt` | float | knots | M | wind speed | not reported |
| `gust` | float | knots | M | gust speed | **no gust reported** (72%) — means "no gust", not unknown |
| `is_calm` | boolean | – | D | wind `00000KT` | no report |
| `is_vrb` | boolean | – | D | variable wind direction (`VRB`) | no report |
| `wind_dir_sin`, `wind_dir_cos` | float | – | D | sin/cos of the wind direction (from which it blows, true north); calm → (0, 0) | `VRB` or missing direction (1.9%) |
| `alti` | float | inHg | M | altimeter setting | not reported |
| `alti_change_3h` | float | inHg | D | `alti` minus `alti` three hours earlier (pressure tendency) | either value missing |
| `p01i` | float | inches | M | precipitation in the hour; **trace (`T`) = 0.001** | not reported |
| `wx_fg` | boolean | – | M | fog in the weather codes (incl. `FZFG`, `BCFG`, `MIFG`, `PRFG`) | hour without a report |
| `wx_br` | boolean | – | M | mist (`BR`) | same |
| `wx_sn` | boolean | – | M | snow (incl. `-SN`, `SHSN`, `BLSN`, `DRSN`) | same |
| `wx_ra` | boolean | – | M | rain (incl. `SHRA`, `FZRA`, `TSRA`) | same |
| `wx_dz` | boolean | – | M | drizzle (incl. `FZDZ`) | same |
| `wx_fz` | boolean | – | M | anything freezing (`FZRA`, `FZDZ`, `FZFG`) | same |
| `wx_ts` | boolean | – | M | thunderstorm | same |
| `wx_pl_up` | boolean | – | M | ice pellets (`PL`) or unknown precipitation (`UP`) | same |

### TAF features (latest TAF issued ≤ `t`, its forecast for the target hour)

| Column | Type | Unit | Source | Meaning | NaN when |
|---|---|---|---|---|---|
| `taf_product_id` | string | – | T | the TAF product used (audit) | no TAF issued yet (first hours, 0.08%) |
| `taf_product_type` | category | – | T | `routine`, `amendment`, `correction`, `delayed` | same |
| `taf_issue_time` | datetime UTC | – | T | issue time, always ≤ `t` | same |
| `taf_age_h` | float | hours | D | `t − taf_issue_time` | same |
| `taf_lead_h` | float | hours | D | `target_time − taf_issue_time` | same |
| `taf_covers_target` | bool | – | D | the target hour is inside that TAF's (inferred) validity | never |
| `fc_flight_cat` / `fc_flight_cat_code` | ordered category / Int8 | – | T | forecast prevailing flight category (base/FM group) | `taf_covers_target` False |
| `fc_vis` | float | statute miles | T | forecast visibility; **6.01 = "P6SM" (more than 6 SM)** | same |
| `fc_ceiling_ft` | float | ft AGL | T | forecast ceiling; 99999 = no ceiling | same |
| `fc_sknt` | float | knots | T | forecast wind speed | same |
| `fc_gust` | float | knots | T | forecast gust | same, or **no gust forecast** (68%) |
| `fc_tempo_worst_cat` / `fc_tempo_worst_cat_code` | ordered category / Int8 | – | T | worst category of TEMPO groups overlapping the target hour | **no TEMPO group** for that hour (95%) — means "none" |
| `fc_prob30_worst_cat` / `fc_prob30_worst_cat_code` | ordered category / Int8 | – | T | worst category of PROB30 groups overlapping the target hour | **no PROB30 group** (98%) — means "none" |

### PIREP features (pilot reports before `t`)

Counts of de-duplicated pilot reports with observation time in `[t − 1h, t)` (`_1h`) or `[t − 3h, t)` (`_3h`), within 50 or 100 NM
(great-circle) of the airport. Type int16, unit count, never NaN (0 = no such report).

| Columns | Counts reports with |
|---|---|
| `pirep_all_50nm_1h`, `pirep_all_50nm_3h`, `pirep_all_100nm_1h`, `pirep_all_100nm_3h` | any PIREP (traffic/activity; zero hazard reports mean little if nobody flew) |
| `pirep_ice_lgt_50nm_1h`, `pirep_ice_lgt_50nm_3h`, `pirep_ice_lgt_100nm_1h`, `pirep_ice_lgt_100nm_3h` | icing ≥ LGT |
| `pirep_ice_mod_50nm_1h`, `pirep_ice_mod_50nm_3h`, `pirep_ice_mod_100nm_1h`, `pirep_ice_mod_100nm_3h` | icing ≥ MOD (LGT-MOD does not count) |
| `pirep_turb_mod_50nm_1h`, `pirep_turb_mod_50nm_3h`, `pirep_turb_mod_100nm_1h`, `pirep_turb_mod_100nm_3h` | turbulence ≥ MOD (LGT-MOD does not count) |
| `pirep_urgent_50nm_1h`, `pirep_urgent_50nm_3h`, `pirep_urgent_100nm_1h`, `pirep_urgent_100nm_3h` | urgent PIREP (UUA; mostly low-level wind shear) |

### Static and calendar features

| Column | Type | Unit | Source | Meaning | NaN when |
|---|---|---|---|---|---|
| `elevation_ft` | float | ft MSL | A | field elevation | never |
| `longest_runway_ft` | int | ft | A | longest open runway | never |
| `lat`, `lon` | float | degrees | A | airport reference point | never |
| `hour_utc` | int8 | hour | D | hour of `t` in UTC (0–23) | never |
| `hour_local` | int8 | hour | D | hour of `t` in America/New_York, DST-aware (EST UTC−5; EDT UTC−4 from 2026-03-08) | never |
| `month` | int8 | – | D | month of `t`, local time (11, 12, 1, 2, 3; the first 4 decision hours are 31 Oct evening local → 10) | never |
| `day_of_week` | int8 | – | D | weekday of `t`, local time, Monday = 0 | never |

## Known limitations

- **No gap filling.** Hours without a METAR (255 of 43,488) stay NaN; nothing is carried forward. Whether to fill short gaps is an
  **open group decision**.
- **TAF validity is inferred** (30 h at BDL/BOS/EWR/JFK/LGA, 24 h elsewhere); the TAF header is not in the archive files.
- **PIREP 100 NM counts are lower bounds at edge stations**: the raw PIREP download covers 3° around 41.5N 72.5W, so only part of the
  100 NM circle has data at ACK (61%), EWR (79%), ALB (81%), BOS and MHT (82%). 50 NM circles are complete except ACK (78.5%).
- PIREPs are counted by observation time; the few minutes until a report is broadcast are ignored.
- Trace precipitation is coded **0.001 in**, not 0.
- `ceiling_ft` / `fc_ceiling_ft` use **99999** for "no ceiling" (a large number, not missing).
- Class imbalance: about 80% VFR, 9% MVFR, 6% IFR, 5% LIFR at every lead.
- Audit columns (`label_obs_time`, `metar_obs_time`, `taf_product_id`, `taf_issue_time`) are for checking, not for training; `label*`
  columns must never be used as features.
