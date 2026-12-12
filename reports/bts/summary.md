# Real flights (BTS): diversions, delays and holding against the weather

2,445,531 operated flights scheduled to arrive at the 12 airports (Nov-Mar, 2015-16 to 2025-26), joined to the destination's latest weather report at the scheduled arrival time.

## diverted

| Period | test flights | rate | rate when an approach is banned | log-loss climatology | weather | weather+airport | weather minus climatology, x1000 [95% CI] |
|---|---|---|---|---|---|---|---|
| headline | 86,407 | 0.0028 | 0.019 (1,239) | 0.0195 | 0.0188 | 0.0189 | -0.65 [-1.64, +0.33] |
| 2020-21 | 97,234 | 0.0021 | 0.039 (1,102) | 0.0148 | 0.0130 | 0.0131 | -1.76 [-3.23, -0.59] |
| 2021-22 | 241,872 | 0.0026 | 0.053 (2,879) | 0.0184 | 0.0161 | 0.0156 | -2.28 [-5.31, -0.48] |
| 2022-23 | 264,528 | 0.0019 | 0.047 (2,300) | 0.0140 | 0.0125 | 0.0121 | -1.56 [-3.71, -0.29] |
| 2023-24 | 243,955 | 0.0024 | 0.073 (1,882) | 0.0170 | 0.0148 | 0.0147 | -2.22 [-3.97, -0.92] |
| 2024-25 | 238,706 | 0.0023 | 0.035 (2,148) | 0.0160 | 0.0149 | 0.0144 | -1.19 [-2.42, -0.31] |

Pooled rolling folds, observed vs predicted by weather:

| weather | n | observed | predicted |
|---|---|---|---|
| VFR | 897,028 | 0.0011 | 0.0012 |
| VFR +FZ | 577 | 0.0017 | 0.0016 |
| MVFR | 90,026 | 0.0028 | 0.0024 |
| MVFR +FZ | 821 | 0.0024 | 0.0086 |
| IFR | 64,345 | 0.006 | 0.005 |
| IFR +FZ | 2,077 | 0.0101 | 0.0204 |
| LIFR | 24,585 | 0.013 | 0.0142 |
| LIFR +FZ | 325 | 0.0246 | 0.0308 |
| BLM | 6,507 | 0.0742 | 0.0578 |

## delay15

| Period | test flights | rate | rate when an approach is banned | log-loss climatology | weather | weather+airport | weather minus climatology, x1000 [95% CI] |
|---|---|---|---|---|---|---|---|
| headline | 86,163 | 0.2676 | 0.370 (1,215) | 0.5899 | 0.5864 | 0.5878 | -3.57 [-9.96, +2.05] |
| 2020-21 | 97,034 | 0.1091 | 0.252 (1,059) | 0.3833 | 0.3797 | 0.3838 | -3.64 [-7.35, +0.35] |
| 2021-22 | 241,234 | 0.2181 | 0.363 (2,726) | 0.5249 | 0.5211 | 0.5219 | -3.80 [-6.59, -1.13] |
| 2022-23 | 264,016 | 0.2369 | 0.374 (2,193) | 0.5498 | 0.5441 | 0.5447 | -5.67 [-9.53, -1.95] |
| 2023-24 | 243,364 | 0.1774 | 0.468 (1,745) | 0.4713 | 0.4673 | 0.4720 | -3.98 [-8.11, -0.28] |
| 2024-25 | 238,166 | 0.2053 | 0.378 (2,073) | 0.5077 | 0.4996 | 0.4991 | -8.07 [-12.17, -4.32] |

Pooled rolling folds, observed vs predicted by weather:

| weather | n | observed | predicted |
|---|---|---|---|
| VFR | 896,015 | 0.1819 | 0.1873 |
| VFR +FZ | 576 | 0.2691 | 0.3101 |
| MVFR | 89,778 | 0.2635 | 0.2649 |
| MVFR +FZ | 819 | 0.3468 | 0.3784 |
| IFR | 63,960 | 0.3095 | 0.3419 |
| IFR +FZ | 2,056 | 0.4475 | 0.4823 |
| LIFR | 24,265 | 0.3167 | 0.3675 |
| LIFR +FZ | 317 | 0.4479 | 0.5573 |
| BLM | 6,024 | 0.3606 | 0.3971 |

## airborne15

| Period | test flights | rate | rate when an approach is banned | log-loss climatology | weather | weather+airport | weather minus climatology, x1000 [95% CI] |
|---|---|---|---|---|---|---|---|
| headline | 86,139 | 0.1010 | 0.184 (1,213) | 0.3449 | 0.3448 | 0.3434 | -0.13 [-5.49, +4.25] |
| 2020-21 | 96,727 | 0.0423 | 0.070 (1,053) | 0.1775 | 0.1772 | 0.1778 | -0.29 [-2.15, +1.35] |
| 2021-22 | 238,884 | 0.0466 | 0.110 (2,703) | 0.1895 | 0.1887 | 0.1865 | -0.80 [-2.20, +0.51] |
| 2022-23 | 261,079 | 0.0464 | 0.098 (2,171) | 0.1886 | 0.1868 | 0.1858 | -1.85 [-3.28, -0.48] |
| 2023-24 | 243,124 | 0.0662 | 0.165 (1,739) | 0.2450 | 0.2424 | 0.2390 | -2.66 [-4.85, -0.65] |
| 2024-25 | 237,709 | 0.0570 | 0.115 (2,070) | 0.2188 | 0.2174 | 0.2144 | -1.40 [-3.11, +0.19] |

Pooled rolling folds, observed vs predicted by weather:

| weather | n | observed | predicted |
|---|---|---|---|
| VFR | 890,845 | 0.0472 | 0.0485 |
| VFR +FZ | 568 | 0.0229 | 0.0487 |
| MVFR | 89,238 | 0.0706 | 0.0708 |
| MVFR +FZ | 817 | 0.0453 | 0.065 |
| IFR | 63,588 | 0.0867 | 0.0916 |
| IFR +FZ | 2,041 | 0.0441 | 0.0847 |
| LIFR | 24,116 | 0.0828 | 0.1108 |
| LIFR +FZ | 313 | 0.0895 | 0.0853 |
| BLM | 5,993 | 0.157 | 0.1926 |

## The simulator's rules against real landings

```
{
 "landings_with_a_report": 2439448,
 "landed_under_below_minimums_report": 12598,
 "below_minimums_landings_by_airport": {
  "JFK": 5879,
  "BOS": 1522,
  "LGA": 1466,
  "EWR": 1426,
  "BDL": 694,
  "HPN": 602,
  "ISP": 316,
  "PVD": 247,
  "ALB": 181,
  "MHT": 157,
  "ORH": 108
 },
 "visibility_sm_at_those_landings": {
  "count": 12598.0,
  "mean": 0.22,
  "std": 0.11,
  "min": 0.0,
  "25%": 0.12,
  "50%": 0.25,
  "75%": 0.25,
  "max": 3.0
 },
 "landed_under_freezing_report": 8017,
 "freezing_landings_by_kind": {
  "ice pellets": 3897,
  "freezing rain": 3030,
  "freezing drizzle": 1090
 },
 "freezing_landings_by_airport": {
  "EWR": 1875,
  "LGA": 1662,
  "BOS": 1623,
  "JFK": 1074,
  "BDL": 783,
  "ALB": 381,
  "PVD": 200,
  "HPN": 169,
  "MHT": 165,
  "ISP": 56,
  "ORH": 29
 },
 "scheduled_into_freezing": {
  "flights": 11723,
  "cancelled_%": 27.25,
  "diverted_%_of_operated": 1.15,
  "landed_%_of_operated": 98.85,
  "by_kind": {
   "freezing rain": {
    "flights": 4200,
    "diverted_%_of_operated": 1.55
   },
   "freezing drizzle": {
    "flights": 1329,
    "diverted_%_of_operated": 0.36
   },
   "ice pellets": {
    "flights": 6194,
    "diverted_%_of_operated": 1.05
   }
  }
 },
 "scheduled_below_minimums": {
  "flights": 18383,
  "cancelled_%": 24.45,
  "diverted_%_of_operated": 6.01,
  "landed_%_of_operated": 93.99
 },
 "scheduled_otherwise": {
  "flights": 2491642,
  "cancelled_%": 2.75,
  "diverted_%_of_operated": 0.19,
  "landed_%_of_operated": 99.81
 }
}
```

## The agent against real flights (headline months, approach banned at the scheduled arrival)

```
{
 "situations": 479,
 "real_flights": 1239,
 "real_flights_diverted": 24,
 "agent_actions": {
  "HOLD": 322,
  "DIVERT": 117,
  "APPROACH": 40
 },
 "real_share_diverted_by_agent_action": {
  "APPROACH": {
   "situations": 40,
   "flights": 91,
   "share_of_flights_diverted": 0.011
  },
  "DIVERT": {
   "situations": 117,
   "flights": 340,
   "share_of_flights_diverted": 0.015
  },
  "HOLD": {
   "situations": 322,
   "flights": 808,
   "share_of_flights_diverted": 0.022
  }
 },
 "divert_minus_hold_share": 0.003,
 "agent_alternate_among_real_diversion_airports_%": 50.0,
 "n_situations_for_alternate_match": 4,
 "real_diversion_airports_top": {
  "PHL": 5,
  "JFK": 3,
  "EWR": 3,
  "SYR": 3,
  "ALB": 2,
  "PIT": 2,
  "PWM": 1,
  "LGA": 1
 },
 "agent_p_land_if_hold_vs_real_landed_share": {
  "mean_p": 0.354,
  "real_landed_share": 0.981
 }
}
```
