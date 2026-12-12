# Empirical evidence on flight diversions, go-arounds, weather, and airline hold/divert decisions

Context for the report writer: our own data is 2.4M BTS flights to 12 US-Northeast airports, winters 2015-16 to 2025-26. In it, 0.11% of operated flights divert in VFR, 7.4% divert when the destination report is below CAT I minimums, and 1.2% divert in freezing precipitation. 24-27% of flights scheduled into those conditions were cancelled before departure. The findings below are meant to (1) set realistic priors for a wait-vs-divert agent and (2) sanity-check those numbers.

## Q1. Published diversion rates (US/Europe), their weather share, and typical causes

### Takeaway
About 0.2-0.3% of US domestic flights divert (BTS), and about 0.32% of flights into the EUROCONTROL area (2024). Rates peak in summer: the monthly record is July, at about 0.5%, driven by convective weather. No official source breaks diversions down by cause. BTS records no cause for a diversion. Weather is everywhere described as the leading cause, but no authoritative share was found. Medical diversions are well quantified at about 1 per 8,000 US flights.

### Cited Findings
- **US diversion rates (BTS, as compiled by a secondary site):** 0.273% in 2025 (21,106 diversions), 0.250% in 2024, 0.167% in 2020 and 0.261% in 2015. Jan-Jul 2026 was 0.314%. July is the record month, at 0.483% in July 2025 and 0.518% in July 2026. The site cites BTS Airline On-Time Statistics / Delay Causes. It notes that the set of reporting carriers expanded in 2018, so pre- and post-2018 rates are only broadly comparable. — [AirAdvisor, Flight Diversion Statistics (citing BTS)](https://airadvisor.com/en/statistics/flight-diversions)
  - Caveat: this is a commercial aggregator, not BTS itself, and it has internal inconsistencies (for example, whether the series starts in 2003 or 2015). Verify against BTS TranStats before quoting in the paper.
- **US 2022:** about 6.7M operations by major US carriers, with 15,826 diversions (about 0.2%). A secondary source puts Jan-Nov 2024 at about 0.25% (about 210 per million flights). — [Flightradar24, "A pilot explains: diversions"](https://www.flightradar24.com/blog/aviation-explainer-series/a-pilot-explains-diversions/)
- **US, older:** diversions are about 0.2% of flights. — [NEXTOR Total Delay Impact Study, 2010 (UMD)](https://bpb-us-e1.wpmucdn.com/blog.umd.edu/dist/9/604/files/2019/09/TDI_Report_Final_11_03_10.pdf)
- **Europe:** 0.32% of flights to the EUROCONTROL network area diverted in 2024, over 30,000 of 9.4M flights. The secondary source cites EUROCONTROL Standard Inputs for Economic Analyses. — [AirAdvisor (citing EUROCONTROL)](https://airadvisor.com/en/statistics/flight-diversions)
- **No cause field:** BTS does not record a cause for individual diversions. — [AirAdvisor](https://airadvisor.com/en/statistics/flight-diversions)
- **BTS weather categories:** BTS classifies a delay or cancellation as "weather" without saying what kind of weather. Researchers studying the Midwest winter had to build their own weather categories from surface observations, and found visibility the main factor at Midwestern airports, with low ceilings close behind (US, winter, BTS-based). — [Weather, Climate, and Society 10(2), 2018 (AMS)](https://journals.ametsoc.org/view/journals/wcas/10/2/wcas-d-17-0054_1.xml) (abstract-level only: the full text was blocked, 403)
- **Weather share (unreliable):** one popular article says weather causes "approximately 40%" of US diversions, with no underlying source. Do not use it as a fact. — [SkyLink API blog](https://skylinkapi.com/blog/diverted-flights-why-they-happen-track-where-flight-lands/)
- **Medical diversions (US):** 1 diversion per 8,138 flights at 9 US carriers (6,998,868 flights, 2022-2023). Worldwide, 1.7% of 77,790 in-flight medical events (84 airlines) led to a diversion. Neurologic conditions caused 41% of these diversions and cardiovascular conditions 27%. US carriers had 1 medical event per 212 flights. — [Alves et al., JAMA Netw Open 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12481225/)
- **Medical diversions (older):** of 11,920 medical events in 2008-2010, 7.3% led to a diversion. — [Peterson et al., NEJM 2013, as summarized by AirAdvisor](https://airadvisor.com/en/statistics/flight-diversions)
- **Causes named in the ML literature:** adverse weather, technical malfunctions and medical emergencies are named as the main diversion causes, without a quantified split. Diversions raise fuel costs and cause crew rescheduling, passenger compensation and missed connections. — [arXiv 2604.20288 (2026)](https://arxiv.org/html/2604.20288v1)
- **Weather and delay more broadly (US):** weather caused 74.26% of system-impacting delays over 15 minutes, June 2017 to May 2023 (FAA OPSNET). — [FAA NextGen Weather FAQ](https://www.faa.gov/nextgen/programs/weather/faq)
- **Weather and delay more broadly (Europe):** weather reached 43% of en-route ATFM delay in summer 2024, an all-time high. Summer seasonal weather (mainly thunderstorms) drove 29% of en-route ATFM delay minutes in 2023. — [EUROCONTROL CODA Digest 2023](https://www.eurocontrol.int/sites/default/files/2024-12/eurocontrol-coda-digest-annual-report-2023.pdf)

### Inferences
- **Our VFR baseline (0.11%) is plausible.** It is about half the US all-weather, all-season average of 0.2-0.27%. That fits a baseline without weather. The non-weather causes (medical at about 0.012% of flights, technical, unruly passengers) would make up much of a VFR diversion rate. Medical alone (1/8,138 ≈ 0.012%) is about 11% of our VFR rate.
- **Our 7.4% below CAT I is about 30-70 times the national average.** That is consistent with weather being the dominant driver of diversions concentrated in rare low-IFR hours. No published conditional rate was found to compare it against directly (see Gaps).
- **Medical diversions are a weather-independent floor.** They could be modelled as a constant hazard (about 1e-4 per flight).

### Gaps
- No official (BTS/FAA/EUROCONTROL) figure was found for the share of diversions due to destination weather versus ATC, medical or fuel. BTS lacks a cause field. EUROCONTROL's Standard Inputs document was not retrieved directly.
- No published diversion rate conditional on destination weather category (VFR/MVFR/IFR/LIFR/below CAT I) was found for the US or Europe. Our conditional table appears to be novel or at least uncommon.
- The full text of the AMS 2018 Midwest winter paper was not accessible (403), so its per-condition numbers are not reported here.

## Q2. Go-around / missed approach rates and how they rise with weather

### Takeaway
The standard rate is 1-3 go-arounds per 1,000 approaches. Recent measurements are higher:
- FAA, core 30 US airports, FY2023: 3.9 per 1,000, with a range of 2-8 per 1,000 depending on airport.
- Europe, ADS-B at 20 large airports, 2019-2023: 1.5-6 per 1,000, averaging about 3.1.

Gusts, thunderstorms, low visibility and low ceilings are associated with more go-arounds. However, published per-weather-category go-around rates are scarce, and the effect sizes found were qualitative or significance-test only.

### Cited Findings
- **Industry rate:** "On average, go arounds occur with a rate of one to three per 1,000 approaches." The source cites the FSF go-around study by Blajev & Curtis. — [Lombaerts, Mumaw & Zaal, NASA Ames (NTRS 20240008006)](https://ntrs.nasa.gov/api/citations/20240008006/downloads/Statistical_Analysis_Go_Around_Data.pdf)
- **US core 30 airports, FY2023:** 3.9 per 1,000 arrivals went around, roughly 23,000 go-arounds. The rate varies by airport (2-8 per 1,000) and by airframe, with narrow-bodies higher. The source cites FAA "Air Traffic by the Numbers" 2023. — [Lombaerts et al., NASA](https://ntrs.nasa.gov/api/citations/20240008006/downloads/Statistical_Analysis_Go_Around_Data.pdf); [FAA Air Traffic by the Numbers 2023](https://www.faa.gov/air_traffic/by_the_numbers/media/Air_Traffic_by_the_Numbers_2023.pdf)
- **US airline flight data, Feb 2019 to Feb 2020 (a few major airlines):**
  - Initiation altitude: 19% of go-arounds started at 0-200 ft AGL, 33% at or below 400 ft, 60% at or below 1,000 ft, and 14% above 2,000 ft.
  - Lighting: 73% were in daytime, 20% at night and 7% in twilight.
  - Approach state: high-energy (fast and/or high) states preceded 30-50% of go-arounds, and "on path" states 40-60%.
  - Stabilization gates: 1,000 ft in IMC and 500 ft in VMC.
  - The ATC-initiated go-arounds this study analyzed often happen in good weather.
  - [Lombaerts et al., NASA](https://ntrs.nasa.gov/api/citations/20240008006/downloads/Statistical_Analysis_Go_Around_Data.pdf)
- **Europe (ADS-B/OpenSky), Jan 2019 to mid-2023:** 6.7M landings and 20,196 go-arounds at 20 large airports (EGLL, EHAM, LFPG, EDDF, LTFJ, etc.). The rate was 1.5-6 per 1,000, from about 1.5 at LIRF to about 6.1 at LTFJ. Median go-around duration was 11.5-16.5 min and median extra distance 36.5-58.2 NM. An A320 burns about 350-600 kg of fuel per go-around. Following arrivals' ASMA times rise 30-100 s for landings 10-25 min after a go-around, with effects lasting up to about an hour. — [Figuet, Koelle, Calvo Fernández & Waltert, JOAS (2023)](https://journals.open.tudelft.nl/joas/article/download/7219/5768?inline=1)
  - A search summary attributes an average of 3.1 per 1,000 to this study. — [ResearchGate entry](https://www.researchgate.net/publication/376572930_Analysing_the_Impact_of_Go-Around_Occurrences_at_Large_European_Airports) (not verified in full text)
- **KSFO, 2019 (ADS-B):** 179,538 arrivals and 890 go-arounds. That is about 5.0 per 1,000 (our calculation). The study clusters go-arounds (HDBSCAN) and does not analyze weather. — [Kumar, Corrado, Puranik & Mavris, Aerospace 8(10):291, 2021](https://www.mdpi.com/2226-4310/8/10/291)
- **Prior work cited by Kumar et al.:**
  - Dai et al. (KJFK) fit a principal-component logistic regression and found visibility, ceiling height, aircraft state and type, and separation/speed difference prominent, with no single dominant factor.
  - Karboviak et al. found only 20.62% of unstable approaches went around.
  - Wang et al. (KEWR) predicted stable approaches with logistic regression at 61.7%, 73.6% and 83.1% accuracy at the 10, 6 and 3 nm gates.
  - [Kumar et al. 2021](https://www.mdpi.com/2226-4310/8/10/291)
- **US weather effects (UT Arlington thesis):** using two-proportion z-tests, wind gusts above about 29 mph and thunderstorms significantly raised go-around probability. Visibility showed no significant effect in that sample. — [UTA thesis, "Impact of weather factors on go-around occurrence"](https://uta-ir.tdl.org/uta-ir/handle/10106/26934) (search-snippet level only: the repository redirected and was not fetched)
- **METAR-based model (Europe, OpenSky):** a 2020 paper modelled the probability of at least one go-around in the next hour from ADS-B and METAR with a generalized additive model. — [Figuet et al., 8th OpenSky Symposium 2020](https://digitalcollection.zhaw.ch/bitstream/11475/21209/2/2020_Figuet-etal_Predicting-airplane-go-arounds_Proceedings.pdf) (search-snippet level: the server refused the connection)
- **Open data:** a large landing-trajectory dataset (OpenSky, 2019, 176 airports in 44 countries) pairs each landing with METAR surface wind and visibility and a go-around flag. The examples use a quasi-binomial GLM for go-around rates. — [Zenodo 7148117](https://zenodo.org/records/7148117); [Engineering Proceedings 2022 (DOAJ)](https://doaj.org/article/b405618929bd4b7d9f2bb1492cb78716)
- **Unstable approaches:**
  - They occur on 3.5-4.0% of all approaches, but only about 3% of unstable approaches end in a go-around. — [Flight Safety Foundation, 2013](https://flightsafety.org/?p=2074)
  - 83% of runway excursions in 16 years of accidents could have been avoided by a go-around. — [FSF Go-Around Decision Making presentation (ICAO)](https://www.icao.int/sites/default/files/sp-files/SAM/Documents/2014-UNSTAPPCH/FSF%20Go%20Around%20Decision%20Making.pdf)
  - FSF Go-Around Study final report, March 2017. — [Blajev & Curtis](https://www.flightsafety.org/wp-content/uploads/2017/03/Go-around-study_final.pdf)

### Inferences
- **Recommended prior:** a per-approach missed-approach probability of about 0.003-0.004 in normal conditions (US, 2023) is well supported.
- **Go-arounds and diversions are different quantities.** Go-arounds (about 0.4%) are more common than diversions (about 0.25%), and most go-arounds end in a landing on the second approach. In our agent, a "missed approach then retry" step should therefore have a low base hazard. Only repeated misses or below-minimums conditions should drive diversion.
- **Cost per go-around:** each European go-around costs about 12-16 min and 350-600 kg of fuel (A320). This is a reasonable cost-per-failed-attempt for the simulator.
- **Weather multipliers:** below-minimums conditions at a CAT I-only runway should make the landing probability near zero, not merely raise the go-around rate. Gusts (above about 25-30 kt) and convection are the documented go-around amplifiers. No source gives a clean multiplier for IMC go-arounds (see Gaps).

### Gaps
- No published table of go-around rate by visibility/ceiling category, wind band or runway contamination was found. The Zenodo dataset would let us compute one.
- I could not verify the European 3.1 per 1,000 average or the European studies' weather effects in full text: the ZHAW server refused connections, and the ResearchGate full text returned 403.
- No quantitative study of go-around rates on wet or contaminated runways was found.

## Q3. Studies that model or predict diversions, holding, go-arounds or delays from METAR/TAF

### Takeaway
The leading weather-diversion prediction work is EUROCONTROL's (Dalmau & Gawinowski, IEEE T-ITS 2023, and Expert Systems with Applications 2024). It uses gradient-boosted trees on historical traffic plus destination weather, with confident learning to drop non-weather diversions. It reports "high precision, moderate recall", and finds that low-visibility and windy diversions are highly predictable. No peer-reviewed study was found that joins BTS diversions with METAR the way our project does. A 2026 arXiv study on BTS diversions uses no weather at all.

### Cited Findings
- **Dalmau & Gawinowski (2023), "Learning with confidence the likelihood of flight diversion due to adverse weather at destination", IEEE T-ITS 24(5):5615-5624 (Europe):**
  - Model: gradient-boosted decision trees trained on historical traffic and weather data.
  - Confident learning prunes diversions caused by non-weather reasons (medical, technical).
  - Results: high precision and moderate recall on the test set, with SHAP used for feature importance.
  - [ResearchGate](https://www.researchgate.net/publication/367253272_Learning_With_Confidence_the_Likelihood_of_Flight_Diversion_Due_to_Adverse_Weather_at_Destination); [citation in EJTIR reference list](https://journals.open.tudelft.nl/ejtir/article/view/7487)
- **Dalmau & Gawinowski (2024), "The effectiveness of supervised clustering for characterising flight diversions due to weather", Expert Systems with Applications (Europe):** analyzes diversions from July 2022 to February 2023 and reports that diversions in low visibility and windy conditions are highly predictable. — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0957417423021541) (abstract/highlights via search only, 403 on fetch)
- **Dalmau & Attia (2025), EJTIR 25(1) (EUROCONTROL):** ML models of airport peak service rate (99th-percentile throughput) by weather and runway configuration, and of the likelihood and entry rate of ATFM regulations from weather and calendar data. They use confident learning and monotonic constraints. Diversions are not a target. — [EJTIR](https://journals.open.tudelft.nl/ejtir/article/view/7487)
- **arXiv 2604.20288 (2026), US BTS TranStats on-time data:**
  - Data: 127 diversions among about 61,000 flights (about 0.21%).
  - Model: a Random Forest trained on data augmented with GAN/VAE synthetic data (CTGAN, CopulaGAN, TVAE, Gaussian copula), evaluated by PR-AUC and MCC.
  - Weather: the authors state that weather is not in their features.
  - Prior work it cites: Buddhadev (2025) found that SMOTE led to overfitting for diversion prediction.
  - [arXiv HTML](https://arxiv.org/html/2604.20288v1)
- **Freight diversions:** Di Ciccio et al. (2016), Decision Support Systems, predict diversions from trajectory anomalies (no weather). — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S016792361630077X)
- **Go-arounds from METAR:** a GAM of the probability of at least one go-around in the next hour (Figuet et al. 2020). On KJFK, logistic regression found visibility and ceiling among the prominent go-around factors (Dai et al.). — [Figuet et al. 2020](https://digitalcollection.zhaw.ch/bitstream/11475/21209/2/2020_Figuet-etal_Predicting-airplane-go-arounds_Proceedings.pdf); [Kumar et al. 2021 literature review](https://www.mdpi.com/2226-4310/8/10/291)
- **Delays from METAR:** probabilistic delay distributions at Schiphol from flight data plus METAR (4 ML models, TU Delft). — [TU Delft repository](https://repository.tudelft.nl/islandora/object/uuid:e06d4f4c-8f9e-49a3-a841-463efc6d35af)

### Inferences
- **What reviewers will expect.** Diversion prediction is extremely class-imbalanced (about 0.1-0.3%). The literature uses PR-AUC, precision/recall and calibration, not accuracy. Our paper should report the same, plus calibration of P(divert | weather).
- **Label noise.** Dalmau & Gawinowski's confident-learning step is directly relevant to our data. BTS diversions include medical, technical and other non-weather causes. In VFR those dominate, and they could be treated as a weather-independent baseline hazard.
- **Novelty claim.** A conditional table of P(divert/cancel | destination METAR category), estimated from 2.4M BTS flights joined to METAR, does not appear in the published literature found. We can position it as complementing the European ML work.

### Gaps
- The exact precision, recall and AUC numbers from Dalmau & Gawinowski 2023/2024 were not retrievable (paywalled).
- No US BTS+METAR diversion model was found. There may be student theses or conference papers not indexed by these searches.
- No study modelling airborne holding duration from METAR/TAF was found within budget.

## Q4. How dispatchers and pilots decide to hold vs divert (fuel policy, holding duration, alternate choice, decision support)

### Takeaway
Under US Part 121, domestic flights must carry fuel to the destination, then to the most distant alternate, then 45 minutes at normal cruise (14 CFR 121.639). An alternate is required unless, for 1 hour before to 1 hour after the ETA, the forecast is ceiling ≥ 2,000 ft and visibility ≥ 3 SM (121.619). The hold-or-divert decision is driven by a "bingo"/divert fuel computed jointly by the crew and the dispatcher. When that fuel is reached, the aircraft leaves the hold for the alternate. The literature describes fuel as the primary and often the only criterion. No published distribution of how long US airliners hold before diverting was found.

### Cited Findings
- **14 CFR 121.639 (domestic fuel):** no person may dispatch or take off an airplane unless it has enough fuel (a) to fly to the airport to which it is dispatched, (b) then to the most distant alternate, and (c) then to fly 45 minutes at normal cruising fuel consumption. Certain day-VFR transport-category cases need 30 minutes. — [eCFR 121.639](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-U/section-121.639); [FAA guidance PDF](https://www.faa.gov/media/15331)
- **14 CFR 121.619 (alternate requirement, domestic):** an alternate is required unless the forecast for at least 1 hour before to 1 hour after the ETA is a ceiling of at least 2,000 ft above airport elevation and visibility of at least 3 miles. Each required alternate must be listed in the dispatch release. When an alternate is required, the aircraft must always carry enough fuel to reach it. — [eCFR 121.619](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-U/section-121.619); [FAA guidance PDF](https://www.faa.gov/media/15331)
- **International (flag) fuel:** 14 CFR 121.645 for flag operations adds en-route reserve requirements. — [eCFR 121.645](https://www.ecfr.gov/current/title-14/chapter-I/subchapter-G/part-121/subpart-U/section-121.645) (exact text not retrieved)
- **Bingo fuel in practice:** the dispatcher converts the crew's reported position, altitude and fuel into fuel-burn estimates to the destination and the alternate. The crew uses the resulting bingo figure to decide how long it can hold. If the bingo figure is reached while still holding, the aircraft leaves the hold for the diversion airport. The dispatcher can change the alternate during the hold if weather elsewhere improves. — [Simple Flying, "How do pilots decide when to divert"](https://simpleflying.com/pilots-diversion-decisions-guide/) (practitioner/journalistic source)
- **Patents framing hold-vs-divert support:**
  - The crew has limited information on whether to keep holding or divert, and works with the dispatcher to find the time or fuel remaining until it must divert. — [USPTO 11156461 "System and method for optimizing hold and divert operations"](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11156461)
  - A long hold can eliminate more distant alternates from the option set. — [USPTO 12249242 "Holding detection and diversion information"](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12249242)
- **"Committing to destination" (Embry-Riddle):** under this policy, the captain may convert planned alternate fuel into extra holding fuel at the destination when there are, for example, two usable runways. The thesis identifies this conversion of alternate fuel into holding time as the policy's main benefit. Most diversion decisions under either strategy leave the aircraft landing with no further alternate available on remaining fuel. — [ERAU IJAAA, "In-flight management – committing to destination"](https://commons.erau.edu/cgi/viewcontent.cgi?article=1588&context=ijaaa); [ERAU graduate work](https://commons.erau.edu/cgi/viewcontent.cgi?article=1020&context=brazil-graduate-works)
- **Decision support research:**
  - **DOGMA (Honeywell/Iowa State):** an airline dispatcher diversion decision aid. Its authors note that fuel is currently the most important, and in many cases the only, criterion for diversion decisions, and that the aid helps inexperienced dispatchers make superior and consistent decisions. — [Dorneich et al., SMC 2002](https://www.imse.iastate.edu/dorneich/files/2013/02/2002-06-20_SMC02_IFO.pdf); [HFES 2001](https://www.imse.iastate.edu/dorneich/files/2013/02/2001-07-20_HFES01_IFO.pdf)
  - **NASA Langley "Diverter" (1989-1991):** an AI aid for in-flight diversion. Its reports say there is often not enough time to gather all data before deciding, and list weather, destination traffic and runway closures as causes, with holding as one response option. — [NTRS 19890014945](https://ntrs.nasa.gov/api/citations/19890014945/downloads/19890014945.pdf); [NTRS 19910001642](https://ntrs.nasa.gov/api/citations/19910001642/downloads/19910001642.pdf)
- **Diversion airport selection:**
  - Choose by minimizing a risk index of runway characteristics, facilities, weather and aircraft capability. — [ResearchGate, "Enhancement of the diversion airport selection methodology"](https://www.researchgate.net/publication/347359604_Enhancement_of_the_diversion_airport_selection_methodology)
  - When a destination closes, assigning diversions to minimize total rerouting plus holding time can accommodate all flights without reaching a fuel-critical state. — [Transport (Vilnius Tech) journal](https://journals.vilniustech.lt/index.php/Transport/article/download/20537/13341/119109)
- **Mass diversions:** if the weather is widespread, it can also remove the nearest alternates, leading to multiple aircraft diverting on minimum fuel to unfamiliar airports. — [Flightradar24 pilot explainer](https://www.flightradar24.com/blog/aviation-explainer-series/a-pilot-explains-diversions/)

### Inferences
- **Realistic holding budget.** For a domestic narrow-body, the usable hold time is roughly the planned contingency/extra fuel plus any discretionary fuel, not the 45-minute final reserve. The 45-minute reserve must remain after reaching the alternate. A hold budget of about 20-45 minutes in the agent is consistent with these rules, but no source gave an empirical distribution (see Gaps).
- **Alternate weather and fuel are linked.** The 1-2-3 rule means flights to airports forecast below 2,000 ft / 3 SM always carry alternate fuel. A diversion option therefore always exists in our below-CAT-I scenarios, and the decision really is "wait until bingo vs divert now".
- **Diversion-airport preferences.** The patent and journalistic literature consistently name hubs, maintenance bases, customs capability and crew bases as preferred diversion airports. Only practitioner sources were found for this, not quantitative studies.

### Gaps
- No empirical distribution of airborne holding time before diversion (US or Europe) was found. FAA ASPM or ADS-B holding-detection studies would be the route to one.
- No quantitative study of diversion-airport choice (share to hubs vs nearest suitable airport) was found.
- The verbatim current text of 121.639/121.645 was not fully retrieved. The 45-minute figure is confirmed via FAA guidance, but the exact wording should be checked on eCFR before quoting.
- No MITRE CAASD study on airline hold/divert decisions was found.

## Q5. Cancellations and ground delay programs as the main pre-departure response to forecast bad weather

### Takeaway
In the US, the main response to forecast destination weather happens on the ground: FAA traffic management initiatives (GDPs, ground stops) plus airline proactive cancellations, especially in winter storms. BTS finds that in severe-storm months weather cancellations exceed weather delays. This is consistent with our finding that 24-27% of flights scheduled into below-minimums or freezing conditions were cancelled. Airborne diversion is the residual response for flights that depart anyway.

### Cited Findings
- **GDPs:** ground delay programs temporarily hold aircraft at their departure airports to reduce the number of flights going into an impacted area. Weather caused 74.26% of system-impacting delays over 15 minutes (OPSNET, June 2017 to May 2023). — [FAA NextGen Weather FAQ](https://www.faa.gov/nextgen/programs/weather/faq)
- **Winter cancellations (BTS):** the greatest proportion of weather cancellations occurs in December-February. In months with the most numerous or severe storms, the weather-related cancellation rate exceeds the weather-related delay rate. — [BTS Special Report, July 2010 (as summarized in search results)](https://www.bts.gov/archive/publications/special_reports_and_issue_briefs/special_report/2010_07/entire) (direct fetch returned 403; wording from the search snippet)
- **Proactive cancellations:** airlines now proactively cancel flights into storm areas well in advance, partly in response to US tarmac-delay rules. This gives them control over aircraft and crew positioning and avoids stranding passengers mid-trip. — [SmarterTravel, "Mass cancellations: the new norm in bad weather"](https://www.smartertravel.com/mass-cancellations-the-new-norm-in-bad-weather/); [AJC](https://www.ajc.com/business/airlines-cancel-flights-avoid-bigger-problems/VbVQwpkp66GeAE871PDrTO)
- **Example:** in a December 2025 Northeast storm, JetBlue cancelled about 350 flights over two days. — [Yahoo News / winter storm coverage](https://www.yahoo.com/news/articles/winter-storm-snarls-us-travel-102351655.html)
- **GDP rates may be conservative:** GDP program rates are set more conservatively than needed for some poor-weather events that end earlier than forecast. — [Ren, MSc thesis, University of Alberta](https://era.library.ualberta.ca/files/cmk61rh47t/MScThesis_KexinRen_revised.pdf)
- **Europe:** the analogous mechanism is ATFM regulations. EUROCONTROL now predicts their likelihood and entry rate from weather and calendar data. — [Dalmau & Attia, EJTIR 2025](https://journals.open.tudelft.nl/ejtir/article/view/7487)

### Inferences
- **Selection bias in airborne outcomes.** With 24-27% of flights cancelled before departure, the flights that do fly into bad weather are selected: crews and airlines expect a reasonable chance of landing (CAT II/III capability, forecast improvement). P(divert | operated, below CAT I) = 7.4% is therefore a conditional quantity and should be presented as such. It is not the landing probability of a randomly chosen flight.
- **Decision hierarchy for the paper.** The airline decision is hierarchical: (1) cancel or delay before departure (dominant in volume), (2) hold or divert when airborne (rare but safety-critical). Our agent models step 2, and the BTS cancellation statistics justify treating step 1 as an upstream filter.

### Gaps
- No peer-reviewed study was found that quantifies cancellation probability as a function of the destination TAF/METAR category, against which to check our 24-27%.
- The BTS 2010 special report could not be fetched directly (403), so its exact percentages are not reported.
