# Realistic landing rules for US Part 121 airliners below CAT I minimums and in freezing precipitation (12 US-Northeast airports)

Research date: 2026-12-12. Approach charts are from FAA d-TPP cycle 2612, downloaded through AirNav links (AirNav lists the chart effective date as 26 Nov 2026). Minima were pulled from the chart PDFs with pdftotext. The chart layout is multi-column, so a few values are marked "parse uncertain" and should be checked against the chart image before final use.

Chart shorthand: "RA 99/12" means radio altimeter 99 ft and RVR 1200. "DA 218/18 HAT 200" means decision altitude 218 ft MSL, RVR 1800, and height above touchdown 200 ft. "CAT III RVR 06" means RVR 600.

---

## Q1. CAT I / CAT II / CAT III / SA CAT I / SA CAT II / EFVS: minima and required authorizations

### Takeaway
On current FAA charts and OpSpec templates, Part 121 operators can legally fly well below 200 ft / ½ SM:
- **Standard CAT I:** 200 ft HAT with RVR 1800 (on runways with touchdown zone and centerline lights) or RVR 2400.
- **SA CAT I:** 150 ft with RVR 1400. Requires a HUD (synthetic vision now also qualifies).
- **CAT II:** 100 ft DH with RVR 1200, or RVR 1000 with autoland or HUD flown to touchdown.
- **SA CAT II:** 100 ft with RVR 1200. Requires autoland or HUD to touchdown.
- **CAT III:** no DH, or a DH below 100 ft. Charts publish RVR 700 or 600. The OpSpec allows as low as RVR 300 with a fail-operational landing and rollout system.

Every category below CAT I needs operator OpSpec C060 (plus C059 for SA CAT I), certified aircraft equipment, and trained, qualified crews ("Special Aircrew & Aircraft Certification Required" on the charts).

### Cited Findings

**CAT II airplane systems and minima (OpSpec C060 template, Notice N 8900.443, 11/17/2017).** Values are DH, then TDZ/mid/rollout RVR:

| Equipment | DH | TDZ/mid/rollout RVR |
|---|---|---|
| Autopilot | 150 ft | 1600/600/300 |
| CAT II HUD | 100 ft | 1200/600/300 |
| FP HUD (CAT III-certified HUD) or autoland | 100 ft | 1000/600/300 |

— [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)

**Further CAT II and SA CAT II rules from the same notice** — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- "Unless authorized otherwise, standard CAT II minimums are TDZ 1200 RVR."
- TDZ 1000 RVR CAT II "requires use of an autoland system or an FP HUD to be flown to touchdown."
- SA CAT II is for ILS facilities that lack the lighting or equipment of a US or ICAO standard CAT II installation. It "requires use of an autoland system or an FP HUD … flown to touchdown," and its minimums "may be no lower than 1200 RVR."
- If TDZ or centerline lights are out, or the ALSF approach lights are running as SSALR/SSALS, a standard CAT II approach may still be flown under the SA CAT II paragraph.

**CAT III rollout systems.**
- The C060 template pairs a fail-operational (FO) landing system with an FO rollout system to reach 300/300/300 RVR. A fail-passive (FP) rollout system gets higher minima. — [FAA N 8900.182](https://www.faa.gov/documentLibrary/media/Notice/N%208900.182.pdf); [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- A far-end RVR report used in place of a missing rollout report must be 300 RVR or more. — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)

**CAT III approach abandonment criteria in the C060 template** — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- Crosswind component at touchdown greater than 15 kt, or above the AFM crosswind limit, whichever is more restrictive.
- A required runway lighting element fails before DH or alert height.
- A glideslope or localizer failure before touchdown.
- An FP landing system failure before touchdown, or an FO system failure before alert height.
- For CAT III without a rollout system, any controlling RVR reported below the lowest authorized minimums, no later than DH.

**SA CAT I.**
- Minima as low as 150 ft DH and RVR 1400 on approved runways without TDZ and/or centerline lights.
- Eligible equipment was widened from HUD only to include SVGS (synthetic vision guidance systems).
- SA CAT I authorizations were removed from OpSpec C052 and moved to C059.
- Source: [FAA N 8900.575](https://www.faa.gov/documentLibrary/media/Notice/N_8900.575.pdf)

**RVR tiers for designing SA CAT I procedures.**
- HAT 150–170 ft gets RVR 1400; HAT 171–185 ft gets RVR 1600.
- No SA CAT I procedure is established above 185 ft HAT.
- Source: search-snippet summary of [FAA N 8260.74](https://www.faa.gov/documentLibrary/media/Notice/N_8260_74.pdf). The PDF was not opened.

**Ground facility approval.**
- FAA Order 8400.13F (with Change 1) covers how ground facilities are evaluated and approved for SA CAT I and all CAT II/III operations. — [FAA Order 8400.13F](https://www.faa.gov/documentLibrary/media/Order/FAA_Order_8400.13F.pdf); [8400.13F CHG 1](https://www.faa.gov/documentLibrary/media/Order/8400_13F_CHG_1.pdf)
- It "implements FAA policy regarding CAT II approach operations with an RVR minimum of 1000 feet." This is a search-snippet description.

**Chart wording at these airports.**
- Every CAT II/III chart is titled "CATEGORY II & III ILS – SPECIAL AIRCREW & AIRCRAFT CERTIFICATION REQUIRED." — [KBOS ILS 4R CAT II-III chart](https://aeronav.faa.gov/d-tpp/2612/00058I4RC2_3.PDF)
- Several charts note: "CAT II: RVR 1000 authorized with specific OPSPEC, MSPEC or LOA approval and use of Autoland or HUD to touchdown." — [KBOS ILS 33L CAT II-III](https://aeronav.faa.gov/d-tpp/2612/00058I33LC2_3.PDF); [KEWR ILS 22L CAT II-III](https://aeronav.faa.gov/d-tpp/2612/00285I22LC2_3.PDF); [KORH ILS 11 CAT II-III](https://aeronav.faa.gov/d-tpp/2612/00652I11C2_3.PDF)
- SA charts state: "SA CAT I: Requires specific OPSPEC, MSPEC or LOA approval and use of HUD to DH. SA CAT II: … use of autoland or HUD to touchdown." — [KLGA ILS 22 SA CAT I & II](https://aeronav.faa.gov/d-tpp/2612/00289I22SAC1_2.PDF)

**Rule and guidance changes, 2015–2026**
- **2017:** Notice N 8900.443 revised OpSpec C060 to cover both CAT II and CAT III, and stated that "OpSpec/MSpec/LOA C059, Category II … will be decommissioned." — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- **Later:** N 8900.575 reuses C059 for SA CAT I, as noted above. — [FAA N 8900.575](https://www.faa.gov/documentLibrary/media/Notice/N_8900.575.pdf)
- **2018:** AC 120-118 (all-weather operations) took over the authorization material formerly in AC 120-28D (CAT III) and AC 120-29A (CAT I/II). — [FAA AC 120-118](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_120-118.pdf); [AC 120-118 listing](https://www.faa.gov/regulations_policies/advisory_circulars/index.cfm/go/document.current/documentNumber/120-118)
- **Dec 2016 EFVS final rule:** revised the EFVS operating requirements and created 14 CFR 91.176. This allows EFVS operations below DA/DH, including to touchdown, in place of natural vision. — [Federal Register 2016-28714](https://www.federalregister.gov/documents/2016/12/13/2016-28714/revisions-to-operational-requirements-for-the-use-of-enhanced-flight-vision-systems-efvs-and-to)
  - The current 121.651(c)–(d) cross-references "the requirements of § 91.176" as an alternative to natural-vision references below DA/DH. — [14 CFR 121.651 (eCFR)](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-U/section-121.651)
- **Current notices:** The C052 (CAT I) template was reissued again by N 8900.792. — [FAA N 8900.792](https://www.faa.gov/documentLibrary/media/Notice/N_8900.792.pdf)

**How common CAT II/III capability is in US fleets.** I found no authoritative fleet-wide statistic. Partial evidence:
- Southwest ordered 236 Flight Dynamics head-up guidance systems for its 737-300s, to allow CAT IIIa landings to RVR 700. The article is older and undated. — [Aviation Week](https://aviationweek.com/southwest-takes-delivery-737-head-guidance); [Aviation Week "Return on Investment"](https://aviationweek.com/return-investment-0)
- Forum posts disagree on whether Southwest uses autoland or hand-flies the HUD. These are not reliable. — [AirlinePilotForums](https://airlinepilotforums.com/major/35017-swa-cat-iii-question-2.html)

### Inferences
- Unverified background knowledge, not checked against a source this session: nearly all mainline US jets (A320 family, 737NG/MAX, 757/767/777/787, E-Jets) are delivered with autoland and/or HUD and CAT II/IIIa capability, and major carriers hold C060. The weaker link is regional fleets (CRJ, some ERJ) and individual crews.
- For simulation, a reasonable default is:
  - mainline jets: CAT III-capable to RVR 600 (or 300 where the facility allows);
  - regional jets: CAT II-capable to RVR 1200 (or 1000 with HUD/autoland);
  - no one below RVR 300.
  - The project should flag this as an assumption.
- SA CAT I/II mainly helps HUD/autoland-equipped operators at runways without full CAT II lighting (LGA 22, HPN 16, ISP 6, BDL 24, PVD 23, EWR 4L, ALB 1). On those runways the floor is RVR 1200, not RVR 600.

### Gaps
- No primary source for the share of US Part 121 fleets or crews holding CAT II/IIIa/IIIb authorization.
- AC 120-118 itself was not fetched. The Order 8400.13F full text and current C060/C059 templates (newer than N 8900.443) were not read, so the CAT III table values were checked only against the 2017 template.
- The 25 ft / 50 ft alert-height details for CAT IIIb were not verified.

---

## Q2. Which runways at the 12 airports have CAT II/III or SA approaches, and their minima

### Takeaway
- **Full CAT II/III:** KBOS (4R, 33L), KJFK (4R, 22L; CAT II only on 13L), KEWR (4R, 22L), KBDL (6), KPVD (5), KORH (11), KMHT (35).
- **SA CAT I/II only (no CAT III):** KLGA (22), KHPN (16), KISP (6), KALB (1, SA CAT II).
- **SA CAT I only:** KACK (24). KACK has no CAT II or CAT III approach at all.
- **Lowest charted RVR:** RVR 600 at the CAT III runways (700 at KMHT 35, and 700/600 for IIIa/IIIb at KPVD 5). RVR 1200 at SA CAT II runways. RVR 1400 at KACK.

### Cited Findings
Approach lists come from each airport's AirNav page (linked in the table). Minima come from the FAA chart PDFs linked in each row.

**Abbreviations used in the tables:**
- **CAT II DH 100 / RVR 1200 (1000)** means standard CAT II at RVR 1200, and RVR 1000 with operator approval plus autoland or HUD to touchdown, as the chart notes.
- **DH** is shown as RA (radio altitude); DA is the barometric decision altitude.

**KBOS Boston Logan** ([AirNav](https://www.airnav.com/airport/KBOS))

| Runway | Approach | Minima |
|---|---|---|
| 4R | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00058I4RC2_3.PDF) | CAT II RA 99, RVR 1200 (1000 note), DA 118; CAT III RVR 600 |
| 33L | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00058I33LC2_3.PDF) | CAT II RA 116, RVR 1200 (1000 note), DA 116; CAT III RVR 600 |
| 4R | [SA CAT I](https://aeronav.faa.gov/d-tpp/2612/00058I4RSAC1.PDF) | RA 168, RVR 1400, DH 150 |
| 33L | [SA CAT I](https://aeronav.faa.gov/d-tpp/2612/00058I33LSAC1.PDF) | RA 166, RVR 1400, DH 150 |
| 4R | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00058IL4R.PDF) | DA 218, RVR 1800, HAT 200 |
| 33L | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00058IL33L.PDF) | DA 216, RVR 1800, HAT 200 |
| 22L | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00058IL22L.PDF) | DA 216, RVR 4000, HAT 200 (parse uncertain) |
| 15R | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00058IL15R.PDF) | DA 267, RVR 2400, HAT 250 (parse uncertain) |
| 27 | ILS | Minima not extracted |

**KJFK New York JFK** ([AirNav](https://www.airnav.com/airport/KJFK))

| Runway | Approach | Minima |
|---|---|---|
| 4R | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00610I4RC2_3.PDF) | CAT II RA 112, RVR 1200, DA 112; CAT III RVR 600 |
| 22L | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00610I22LC2_3.PDF) | CAT II RA 113, RVR 1200, DA 112; CAT III RVR 600 |
| 13L | [ILS CAT II only](https://aeronav.faa.gov/d-tpp/2612/00610I13LC2.PDF) | Extracted as RA 150, RVR 1600, DA 163. This is non-standard (it matches the autopilot-only row of the CAT II table), so verify against the chart image. |
| 4R, 13L, 22L, 31R | CAT I ([4R](https://aeronav.faa.gov/d-tpp/2612/00610IL4R.PDF), [13L](https://aeronav.faa.gov/d-tpp/2612/00610IL13L.PDF), [22L](https://aeronav.faa.gov/d-tpp/2612/00610IL22L.PDF), [31R](https://aeronav.faa.gov/d-tpp/2612/00610IL31R.PDF)) | RVR 1800, HAT 200 |
| 4L | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00610IL4L.PDF) | DA 231, RVR 4000, HAT 218 (parse uncertain) |
| 22R | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00610IL22R.PDF) | DA 263, RVR 4000, HAT 250 (parse uncertain) |
| 31L | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00610IL31L.PDF) | ILS minima not cleanly extracted |

**KLGA LaGuardia** ([AirNav](https://www.airnav.com/airport/KLGA)). No CAT II or CAT III.

| Runway | Approach | Minima |
|---|---|---|
| 22 | [SA CAT I & II](https://aeronav.faa.gov/d-tpp/2612/00289I22SAC1_2.PDF) | SA CAT I RA 162, RVR 1400, DH 150; SA CAT II RA 112, RVR 1200, DH 100 |
| 22 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00289IL22.PDF) | DA 212, RVR 1800, HAT 200 |
| 13 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00289IL13.PDF) | DA 212, RVR 1800, HAT 200 |
| 4 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00289IL4.PDF) | DA 283, RVR 4000, HAT 262 |
| 31 | LOC only | Non-precision |

**KEWR Newark** ([AirNav](https://www.airnav.com/airport/KEWR))

| Runway | Approach | Minima |
|---|---|---|
| 4R | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00285I4RC2_3.PDF) | CAT II RA 100, RVR 1200, DA 111; CAT III RVR 600 |
| 22L | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00285I22LC2_3.PDF) | CAT II RA 100, RVR 1400 as extracted (verify), DA 110; RVR 1000 note; CAT III RVR 600 |
| 4L | [ILS Z SA CAT I & II](https://aeronav.faa.gov/d-tpp/2612/00285IZ4LSAC1_2.PDF) | SA CAT I RA 150, RVR 1400, DH 150; SA CAT II RA 100, RVR 1200, DH 100 |
| 22L | [SA CAT I](https://aeronav.faa.gov/d-tpp/2612/00285I22LSAC1.PDF) | RA 150, RVR 1200 as extracted, DA 160. RVR 1200 is unusually low for SA CAT I (normally 1400); verify. |
| 4R, 4L, 22L, 22R | CAT I ([4R](https://aeronav.faa.gov/d-tpp/2612/00285IL4R.PDF), [4L](https://aeronav.faa.gov/d-tpp/2612/00285IZLZ4L.PDF), [22L](https://aeronav.faa.gov/d-tpp/2612/00285IL22L.PDF), [22R](https://aeronav.faa.gov/d-tpp/2612/00285IL22R.PDF)) | RVR 1800, HAT 200 |
| 11 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00285IL11.PDF) | ILS minima not extracted |

**KHPN Westchester** ([AirNav](https://www.airnav.com/airport/KHPN))
- Runway 16: "ILS RWY 16 (SA CAT I - II)".
- Runways 16 and 34: ILS or LOC.
- No CAT III.
- Minima were **not extracted**: the HTML parser failed on this page.
- By analogy with the other SA CAT I/II charts, expect about 150 ft / RVR 1400 (SA CAT I) and 100 ft / RVR 1200 (SA CAT II). This is unverified.

**KISP Long Island MacArthur** ([AirNav](https://www.airnav.com/airport/KISP)). No CAT III.

| Runway | Approach | Minima |
|---|---|---|
| 6 | [SA CAT I & II](https://aeronav.faa.gov/d-tpp/2612/00948I6SAC1_2.PDF) | SA CAT I RA 162, RVR 1400, DH 150; SA CAT II RA 111, RVR 1200, DH 100. Chart: "Procedure NA when tower closed." |
| 6 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00948IL6.PDF) | DA 294, RVR 2400, HAT 200 |
| 24 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00948IL24.PDF) | About RVR 2400, HAT 200 (parse uncertain) |

**KBDL Hartford Bradley** ([AirNav](https://www.airnav.com/airport/KBDL))

| Runway | Approach | Minima |
|---|---|---|
| 6 | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00460I6C2_3.PDF) | CAT II RA 101, RVR 1200 (1000 note), DA 273; CAT III RVR 600 |
| 6 | [SA CAT I](https://aeronav.faa.gov/d-tpp/2612/00460I6SAC1.PDF) | RA 151, RVR 1400, DH 150 |
| 24 | [SA CAT I & II](https://aeronav.faa.gov/d-tpp/2612/00460I24SAC1_2.PDF) | SA CAT I RA 163, RVR 1400; SA CAT II RA 113, RVR 1200, DH 100 |
| 6 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00460IL6.PDF) | DA 373, RVR 1800, HAT 200 |
| 24 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00460IL24.PDF) | DA 370, RVR 1800, HAT 200 |
| 33 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00460IL33.PDF) | DA 371, RVR 4000, HAT 200 |

**KPVD Providence** ([AirNav](https://www.airnav.com/airport/KPVD))

| Runway | Approach | Minima |
|---|---|---|
| 5 | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00333I5C2_3.PDF) | CAT II RA 106, RVR 1200, DA 153; CAT IIIa RVR 700; CAT IIIb RVR 600; CAT IIIc NA. "Procedure NA when control tower closed." |
| 23 | [SA CAT I & II](https://aeronav.faa.gov/d-tpp/2612/00333I23SAC1_2.PDF) | SA CAT I RA 163, RVR 1400; SA CAT II RA 103, RVR 1200, DH 100 |
| 5 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00333IL5.PDF) | DA 253, RVR 1800, HAT 200 |
| 23 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00333IL23.PDF) | DA 250, RVR 2400, HAT 200. RVR 2400 because only runway 5 has TDZL/RCLS. |
| 34 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00333IL34.PDF) | DA 331, RVR 4000, HAT 281 |

**KORH Worcester** ([AirNav](https://www.airnav.com/airport/KORH))

| Runway | Approach | Minima |
|---|---|---|
| 11 | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00652I11C2_3.PDF) | CAT II RA 119, RVR 1200 (1000 note), DA 1080; CAT III RVR 600. "Procedure NA when tower closed." |
| 11 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00652IL11.PDF) | DA 1180, RVR 1800, HAT 200 |
| 29 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00652IL29.PDF) | DA 1190, RVR 4000, HAT 200 |

**KACK Nantucket** ([AirNav](https://www.airnav.com/airport/KACK)). No CAT II or CAT III.

| Runway | Approach | Minima |
|---|---|---|
| 24 | [SA CAT I](https://aeronav.faa.gov/d-tpp/2612/00659I24SAC1.PDF) | RA 141, RVR 1400, DH 150. "Procedure NA when control tower closed." |
| 24 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00659IL24.PDF) | DA 247, RVR 1800, HAT 200 |
| 6 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00659IL6.PDF) | DA 238, RVR 4000, HAT 200 |

**KMHT Manchester** ([AirNav](https://www.airnav.com/airport/KMHT))

| Runway | Approach | Minima |
|---|---|---|
| 35 | [ILS CAT II & III](https://aeronav.faa.gov/d-tpp/2612/00246I35C2_3.PDF) | CAT II RA 101, RVR 1200, DA 365; CAT III RVR 700 |
| 35 | [SA CAT I](https://aeronav.faa.gov/d-tpp/2612/00246I35SAC1.PDF) | RA 138, RVR 1400, DH 150 |
| 35 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00246IL35.PDF) | DA 465, RVR 1800, HAT 200 |
| 17 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00246IL17.PDF) | DA 429, RVR 1800, HAT 200 |
| 6 | ILS | Minima not cleanly extracted |

**KALB Albany** ([AirNav](https://www.airnav.com/airport/KALB)). SA CAT II only; no standard CAT II and no CAT III.

| Runway | Approach | Minima |
|---|---|---|
| 1 | [SA CAT II](https://aeronav.faa.gov/d-tpp/2612/00010I1SAC2.PDF) | RA 100, RVR 1200, DH 100, DA 384. Chart: "autoland or HUD to touchdown." |
| 1 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00010IL1.PDF) | DA 484, RVR 1800, HAT 200 |
| 19 | [CAT I](https://aeronav.faa.gov/d-tpp/2612/00010IL19.PDF) | DA 480, RVR 1800, HAT 200 |

### Inferences
Per-airport floor on controlling RVR for an equipped and authorized Part 121 jet. The airport is fully closed to landing only below this value, and only if the wind or runway allows the best runway to be used:

| Airport | Floor RVR | Runways |
|---|---|---|
| KBOS | 600 | 4R, 33L |
| KJFK | 600 | 4R, 22L |
| KEWR | 600 | 4R, 22L |
| KBDL | 600 | 6 |
| KORH | 600 | 11 |
| KPVD | 600 | 5 (IIIb) |
| KMHT | 700 | 35 |
| KLGA | 1200 | 22 |
| KHPN | about 1200 | 16 (unverified) |
| KISP | 1200 | 6 |
| KALB | 1200 | 1 |
| KACK | 1400 | 24 (SA CAT I) |

Further points for the simulator:
- **CAT I fallback:** RVR 1800 on most main runways; RVR 2400 at KISP and KPVD 23.
- **Runway direction matters:** the low-minima runway faces one direction only, e.g. KBOS 4R/33L, or KMHT 35 but not 17. A tailwind above limits on that runway (commonly 10 kt for many types; not sourced here) forces the use of a higher-minima runway.
- **KACK** is the most fog-sensitive airport in the set: no CAT II/III, and Nantucket fog is frequent.
- **Tower hours:** "Procedure NA when tower closed" at KISP, KPVD, KORH and KACK matters only for late-night arrivals.

### Gaps
- KHPN minima were not extracted.
- Missing or uncertain parses: KBOS 27, KJFK 31L, KEWR 11 and KMHT 6 CAT I lines; JFK 13L CAT II (RVR 1600?) and EWR 22L SA CAT I (RVR 1200?) are flagged as uncertain.
- RVR equipment status (TDZ/mid/rollout transmissometers) per runway was not checked in the Chart Supplement.
- Minima change with NOTAMs, e.g. lights out-of-service raises minima. This is not modeled.

---

## Q3. Does METAR prevailing visibility or RVR govern landing? Why landings at ¼ SM are legal

### Takeaway
Part 121's landing rule tests the latest reported **visibility** against the approach's visibility minimum, which is expressed as RVR when RVR is published and reported.

**Ceiling is not a landing minimum.** The DA/DH is a height at which the pilot must see the runway environment, not a reported-ceiling test. A "ceiling < 200 ft" rule therefore has no regulatory basis.

For CAT II/III, only RVR for the landing runway counts. Prevailing visibility in SM is converted with the 91.175(h) table only when RVR is not reported, and never for CAT II/III. So a METAR of ¼ SM FG with TDZ RVR 1800+, or an autoland/HUD CAT II/III approach, is a legal landing.

### Cited Findings

**14 CFR 121.651 (eCFR text)** — [14 CFR 121.651](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-U/section-121.651)
- No pilot may continue an approach past the final approach fix (or begin the final segment) unless "the latest weather report for that airport … reports the visibility to be equal to or more than the visibility minimums prescribed for that procedure."
- The section sets **no ceiling** criterion.
- Under 121.651(c), once on the final segment, a later below-minimum report does not force a go-around. The pilot "may continue the approach to DA/DH," then land only if the 91.175-style visual references (or § 91.176 EFVS) are met.

**14 CFR 91.175** — [14 CFR 91.175](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-F/part-91/subpart-B/subject-group-ECFR4b6f4f5bf0bba5c/section-91.175)
- **(c):** below DA/DH, the pilot needs flight visibility not less than the procedure's value and one of the listed visual references. This applies "except for Category II or Category III approaches where any necessary visual reference requirements are specified by authorization of the Administrator."
- **(d):** no landing if flight visibility is below the procedure's value.
- **(h)(1):** "Except for Category II or Category III minimums, if RVR minimums … are prescribed … but RVR is not reported for the runway of intended operation, the RVR minimum shall be converted to ground visibility" using this table:

| RVR (ft) | Visibility (SM) |
|---|---|
| 1600 | ¼ |
| 2400 | ½ |
| 3200 | ⅝ |
| 4000 | ¾ |
| 4500 | ⅞ |
| 5000 | 1 |
| 6000 | 1¼ |

**OpSpec C060 RVR rules (CAT II)** — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- "Only RVR reports for the runway of intended landing may be used."
- "All available RVR reports are controlling."
- The TDZ report is required. The rollout report is required at RVR 1200 and below.
- If the mid and rollout reports are missing, TDZ must be at least 1400.
- For CAT III: "All available RVR reports are required and controlling."
- A CAT III final approach may not be started unless the latest controlling RVR reports are at or above minima. — [FAA N 8900.182](https://www.faa.gov/documentLibrary/media/Notice/N%208900.182.pdf)

**Why RVR differs from prevailing visibility.**
- RVR, unlike prevailing or runway visibility, is based on what a pilot in a moving aircraft should see along the runway. — [FAA Order 6560.10C CHG 1](https://www.faa.gov/documentLibrary/media/Order/Order_6560_10C_CHG_1.pdf) (via search snippet)
- RVR is reported whenever it is in reportable range, regardless of prevailing visibility. — [FAA JO 7110.65 ch. 2 §8](https://www.faa.gov/air_traffic/publications/atpubs/atc_html/chap2_section_8.html)

**CAT I RVR rule (C052).**
- That RVR, when reported for the landing runway, controls over prevailing visibility for Part 121 CAT I approaches is stated only in a forum post paraphrasing OpSpec C052. I did not verify the C052 text. — [PilotsOfAmerica thread](https://pilotsofamerica.com/community/threads/op-spec-052.57038/unread?new=1); C052 template notice: [N 8900.792](https://www.faa.gov/documentLibrary/media/Notice/N_8900.792.pdf)

### Inferences
- Replace "ceiling < 200 ft or vis < ½ SM ⇒ fail" with a **visibility-only legality test** on the best available runway:
  - **RVR proxy:** if the dataset has no RVR, estimate it from METAR visibility. A ¼ SM report corresponds to 1600 RVR by the 91.175(h) table, or "RVR < 1600" as a conservative proxy.
  - **"M1/4SM" or "0SM":** treat as possibly below CAT II, and use CAT III only where available.
  - **Ceiling:** keep only as a soft factor that raises go-around probability. It is not a legal gate.
- **Go-arounds near minima:** add a probability of go-around near minima, because 121.651(c) lets approaches continue after a later below-minimum report, and visual references may still not be acquired.
- **Proxy bias:** METAR SM visibility and RVR differ. RVR with high-intensity lights is often higher than prevailing visibility, so a SM-based proxy is conservative. This is an inference and not quantified here.

### Gaps
- The exact C052 wording on controlling RVR was not read.
- The AIM 5-4 text was not fetched.
- No dataset-level calibration of METAR visibility versus RVR was found.

---

## Q4. Landing in freezing rain (FZRA), freezing drizzle (FZDZ) and ice pellets (PL)

### Takeaway
**No FAA rule prohibits landing in FZRA, FZDZ or PL.**
- **What applies to landing:**
  - 14 CFR 121.629(a), a judgment-based rule: don't land if icing "might adversely affect the safety of the flight."
  - AFM icing limitations.
  - Runway condition: TALPA/RCAM. A NIL braking condition forces closure of the runway surface.
- **What is takeoff/dispatch-only:**
  - The holdover and allowance-time system.
  - No holdover or allowance times exist for moderate/heavy freezing rain, heavy ice pellets or hail. In those conditions departures effectively cannot be dispatched, but arrivals can still legally land.
  - The current FAA deicing guidance applies to the 2026-27 season.

### Cited Findings

**14 CFR 121.629** — [14 CFR 121.629 (eCFR)](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-T/section-121.629)
- (a): "No person may dispatch or release an aircraft, continue to operate an aircraft en route, or land an aircraft when in the opinion of the pilot in command or aircraft dispatcher … icing conditions are expected or met that might adversely affect the safety of the flight."
- (b): "No person may take off an aircraft when frost, ice, or snow is adhering to the wings, control surfaces …"

**FAA 2026-27 deicing guidance** — [FAA 26-27 General Information Document](https://www.faa.gov/other_visit/aviation_industry/airline_operators/airline_safety/deicing/26-27_FAA_General_Information_Document.pdf)
- "HOTs and/or allowance times do not exist for heavy ice pellets, moderate and heavy freezing rain, and hail. Therefore, HOTs or other forms of relief for dispatch in these conditions are not provided."
- The guidance is framed entirely around dispatch and takeoff (§121.629(b)–(c)).

**FAA 2026-27 tables: what exists** — [FAA 2026-27 Holdover Tables](https://www.faa.gov/other_visit/aviation_industry/airline_operators/airline_safety/deicing/FAA-2026-27_Holdover_Tables.pdf); [N 8900.431](https://www.faa.gov/documentLibrary/media/Notice/N_8900.431.pdf)
- Allowance times exist for light and moderate ice pellets, and for ice pellets mixed with light/moderate freezing drizzle, light freezing rain, light snow, rain and similar.
- The Type IV allowance times assume aircraft rotation speed of 100 knots or greater.
- Allowance times are used instead of a pre-takeoff contamination check. That check is "not authorized when using allowance times."
- The ice-pellet guidance was moved out of the HOT guideline document into this one, and its scope was expanded to moderate PL and to PL mixes.

**SKYbrary (search-snippet level; page not fetched)** — [SKYbrary: Freezing Rain](https://skybrary.aero/articles/freezing-rain)
- "HOT tables are not provided for operations in conditions of moderate or heavy freezing rain."
- "Generally airline and passenger/freight carrying operations are suspended during periods of freezing rain."

**Aircraft certification for supercooled large drops (SLD = freezing drizzle/rain)** — [Federal Register 2014-25789](https://www.federalregister.gov/documents/2014/11/04/2014-25789/airplane-and-engine-certification-requirements-in-supercooled-large-drop-mixed-phase-and-ice-crystal); [14 CFR Part 25 App. O](https://www.law.cornell.edu/cfr/text/14/appendix-O_to_part_25); [14 CFR 25.1420](https://www.law.cornell.edu/cfr/text/14/25.1420)
- Amendment 25-140 (published 4 Nov 2014, effective 5 Jan 2015) added 14 CFR 25.1420 and Part 25 Appendix O.
- Appendix O defines SLD conditions as freezing drizzle and freezing rain in or below stratiform clouds.
- 25.1420 requires certain airplanes either to be certified to operate in App. O conditions or to detect them and exit.
- I did not verify which airplanes 25.1420 covers (I believe it is MTOW < 60,000 lb or reversible flight controls). Large jets certified before 2015 are generally not SLD-certified, and many AFMs carry "severe icing" or freezing-rain exit procedures rather than a landing ban. That last point is background knowledge, not sourced here.

**TALPA / RCAM**
- RCAM runway condition codes for icy contaminants:
  - **RwyCC 1:** Ice → braking "Poor."
  - **RwyCC 0:** "Wet Ice, Slush over Ice, Water over Compacted Snow, Dry Snow or Wet Snow over Ice" → braking "Nil," meaning "braking deceleration is minimal to non-existent … or directional control is uncertain."
  - Source: [FAA TALPA Pilot RCAM (AC 91-79A CHG 1, App. 1)](https://www.faa.gov/sites/faa.gov/files/about/initiatives/talpa/TALPA-Pilot-RCAM.pdf)
  - Inference: freezing rain falling on a cold runway produces exactly these contaminants.
- **NIL must close the surface:** "reporting of a 'NIL' braking condition is not permissible by Federally Obligated Airports or those airports certificated under 14 CFR part 139. A 'NIL' braking condition at these airports must be mitigated by closure of the affected surface." — [FAA N JO 7110.739 (TALPA)](https://www.faa.gov/documentLibrary/media/Notice/N_JO_7110.739_Takeoff_and_Landing_Performance_Assessment_(TALPA).pdf); [FAA TALPA Airport Operators FAQ](https://www.faa.gov/sites/faa.gov/files/about/initiatives/talpa/Airport-Operators-FAQS.pdf)
- **Pilot NIL reports:** on a pilot braking action report of "NIL," the airport must "stop operations and perform mitigating actions." — [Part 139 CertAlert 18-02](https://www.faa.gov/sites/faa.gov/files/airports/airport_safety/certalerts/part-139-CertAlert-18-02-Using-RCAM.pdf)
- **Code 0 in NOTAMs:** RwyCC 0 is prohibited from being reported in a FICON NOTAM. — [FAA N JO 7110.739](https://www.faa.gov/documentLibrary/media/Notice/N_JO_7110.739_Takeoff_and_Landing_Performance_Assessment_(TALPA).pdf)
- **Dates:** TALPA/RCAM reporting by runway thirds and the "FAIR"→"MEDIUM" rename took effect 1 Oct 2016. AC 150/5200-30D replaced -30C, effective 1 Oct 2016. — [FAA TALPA Pilot RCAM](https://www.faa.gov/sites/faa.gov/files/about/initiatives/talpa/TALPA-Pilot-RCAM.pdf); [AC 150/5200-30D](https://www.faa.gov/documentLibrary/media/Advisory_Circular/150-5200-30D.pdf); [AC listing](https://www.faa.gov/airports/resources/advisory_circulars/index.cfm/go/document.current/documentNumber/150_5200-30)

**How often runways actually close for ice in the Northeast (anecdotal only)**
- Logan "was closed briefly Wednesday morning because ice had built up on the runways." The page is undated. — [CBS Boston](https://www.cbsnews.com/boston/news/logan-airport-closed-ice-on-runways)
- JFK temporarily suspended flights because of icy runways after an arriving aircraft slid off onto a taxiway. The page is undated. — [CBS New York](https://www.cbsnews.com/newyork/news/snow-ice-close-jfk-airport)
- In large multi-day winter storms (snow, sleet, freezing rain), BOS has been reported "fully closed," and Delta cut schedules at BOS/JFK hubs. — [Gulf News](https://gulfnews.com/amp/story/business%2Faviation%2Fus-winter-storm-over-11400-flights-cancelled-emirates-etihad-adjust-services-1.500420826); [Delta News Hub, Winter Storm Fern](https://news.delta.com/winter-storm-fern-update-northeast-hubs-work-through-clearing-snow-accumulation)

### Inferences
Replace "any FZRA/FZDZ/PL ⇒ approach fails" with a graded model:

| Condition | Arrivals | Departures |
|---|---|---|
| Light FZDZ, -FZRA, -PL/PL | Landing normally legal. Runway usually treated (RwyCC 3–5); a small added go-around/diversion probability. | Can depart within holdover or allowance times. |
| Moderate/heavy FZRA (FZRA, +FZRA), +PL, hail | Landing still not legally prohibited. Raise the chance of runway RwyCC ≤1 or NIL closure, airline policy holds and diversions. Ground stops are likely because departures stop, so arrivals queue. | Effectively cannot be dispatched: no HOT exists. |
| Any condition producing a NIL report (RwyCC 0) | That runway is closed until treated: a hard fail for that runway. If no other runway is usable, the airport is closed. | Same closure applies. |

- With RwyCC 1–2, also tighten crosswind limits.

### Gaps
- No quantitative frequency of freezing-rain runway closures at the 12 airports. That would require NOTAM archives (FAA NOTAM search history) or airport ops logs.
- No airline FOM text on arrival policy in FZRA was found.
- No NTSB landing-in-freezing-rain accident report was retrieved this session.
- Applicability of 25.1420 and typical airliner AFM freezing-rain limitations are not verified.
- Manufacturer contaminated-runway crosswind limits (e.g. Boeing/Airbus by RwyCC) were not retrieved.

---

## Q5. What realistically makes an approach fail or be prohibited (for the simulator)

### Takeaway
Realistic hard prohibitions are:
1. Controlling RVR for the landing runway below the lowest minima that the aircraft, crew and operator are authorized for on that runway. This is checked before the final approach fix, under 121.651(b) and C060.
2. Required visual references not acquired at DA/DH. This makes a go-around probabilistic, not deterministic.
3. A runway closed for NIL braking (RwyCC 0) or for snow/ice removal.
4. Wind beyond limits: CAT III crosswind above 15 kt (or the AFM limit), or contaminated-runway crosswind or tailwind limits.
5. Equipment or ATC limits, e.g. "Procedure NA when tower closed," ILS or lighting outages that raise minima, CAT II/III unavailable.

Freezing precipitation mainly blocks departures. For arrivals it acts through runway condition and airline policy, not a blanket rule.

### Cited Findings
- **RVR gate:** CAT III final approach may not be started unless the controlling RVR is at or above minima. — [FAA N 8900.182](https://www.faa.gov/documentLibrary/media/Notice/N%208900.182.pdf); [N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- **CAT III crosswind:** above 15 kt, or above the AFM limit if lower, the CAT III approach must be discontinued. — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- **Lighting and ILS failures:** a lighting failure before DH/alert height, or an ILS failure, ends a CAT III approach. Inoperative TDZ/CL lights push CAT II to SA CAT II (RVR 1200 or more). — [FAA N 8900.443](https://www.faa.gov/documentlibrary/media/notice/n_8900.443.pdf)
- **Visual references:** they must be acquired at DA/DH. The later-report rule in 121.651(c) allows continuing to DA/DH. — [14 CFR 121.651](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-U/section-121.651); [14 CFR 91.175](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-F/part-91/subpart-B/subject-group-ECFR4b6f4f5bf0bba5c/section-91.175)
- **NIL braking:** the affected surface must be closed. — [FAA N JO 7110.739](https://www.faa.gov/documentLibrary/media/Notice/N_JO_7110.739_Takeoff_and_Landing_Performance_Assessment_(TALPA).pdf)
- **Tower-hours limits:** CAT II/III or SA approaches are "NA when tower closed" at KPVD, KORH, KISP and KACK. — [KPVD 5 CAT II-III](https://aeronav.faa.gov/d-tpp/2612/00333I5C2_3.PDF); [KORH 11](https://aeronav.faa.gov/d-tpp/2612/00652I11C2_3.PDF); [KISP 6](https://aeronav.faa.gov/d-tpp/2612/00948I6SAC1_2.PDF); [KACK 24](https://aeronav.faa.gov/d-tpp/2612/00659I24SAC1.PDF)
- **PIC icing judgment:** 121.629(a) allows the PIC or dispatcher to decline a landing because of icing. — [14 CFR 121.629](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-T/section-121.629)

### Inferences
Suggested rule set for the simulator:

1. **Legality gate (deterministic), per airport:**
   - Compute `min_RVR` over runways usable given the wind: tailwind ≤ 10 kt (assumed, not sourced) and crosswind within limits.
   - Use the aircraft class: mainline gets CAT III; regional gets CAT II/SA CAT II; unequipped gets CAT I (assumption).
   - Values come from the Q2 tables: CAT III 600 (700 at KMHT), CAT II/SA CAT II 1200, SA CAT I 1400, CAT I 1800 or 2400.
   - The approach is "prohibited" only if the RVR proxy is below `min_RVR`.
   - Use ceiling only as a probability modifier.
2. **Go-around probability (stochastic):** increases as the RVR proxy nears `min_RVR` and as the ceiling drops toward the DH of the chosen category.
3. **Icing and runway condition:**
   - FZRA/FZDZ/PL arrivals are allowed.
   - Add a probability of runway RwyCC 0 (closure) that rises with precipitation intensity and duration and with surface temperature ≤ 0 °C.
   - Moderate or heavy FZRA, heavy PL and hail stop departures, since no HOT exists. This should feed into arrival delays, diversions or ground stops rather than an automatic landing failure.
4. **Wind:**
   - CAT III requires crosswind ≤ 15 kt.
   - On contaminated runways (RwyCC ≤ 2), apply a reduced crosswind limit. Values must come from manufacturer data, which was not found here.
5. **Calibration:** check these rules against the BTS data the project already uses. Under the old strict rule, a share of real flights that landed in ≤ ¼ SM or FZRA would have been marked as failures; those flights should now pass where CAT II/III or SA exists.

### Gaps
- Contaminated-runway crosswind and tailwind limits by RwyCC were not sourced.
- The typical airline tailwind limit for autoland (often 10 kt) was not sourced.
- Probabilities of a go-around at minima are not available from these sources.
