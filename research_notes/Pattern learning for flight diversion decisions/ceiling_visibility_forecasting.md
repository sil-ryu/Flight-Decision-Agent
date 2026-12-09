# Statistical / ML methods for 0–6 h probabilistic ceiling, visibility and flight-category forecasting (and TAF post-processing)

Scope note: these notes cover station-observation-based methods first (regression/MOS-LAMP, ordered logistic regression, analogs/kNN, tree ensembles) and mark where NWP or satellite inputs were what made a method work. Dates are given for every source; anything before 2010 is marked **[foundational]**. Several primary PDFs (AMS journal full texts, NOAA VLab LAMP papers) refused automated fetches or timed out (HTTP 403 or no response). Where a number comes from a search-result abstract or a secondary citation rather than the full paper, it says so.

Context for the reader: the target system is an HMM/semi-Markov forecaster over 5 flight categories at 12 US Northeast airports, trained on Nov 2025–Jan 2026 METARs and tested on Feb–Mar 2026. At 1 h it scores 59% category accuracy against 61% for persistence; for landable-or-not it scores 84.8% against 84.2%.

---

## 1. NWS LAMP and MOS: methodology, skill vs persistence and vs TAF at 1–6 h, key predictors

### Takeaway
LAMP is a regression "update" of GFS MOS driven mainly by the latest observation. MDL's own verification says it only **ties persistence for the first ~2–3 h** for ceiling and visibility; in the first two hours persistence is even slightly better for the rarest visibility class (<½ mi). It pulls ahead after that and beats MOS out to ~12 h. Against human TAFs, LAMP's IFR ceiling-category POD and FAR are significantly better in a 2018 sample. So the "can't beat persistence at 1 h" problem is shared by the operational US system. It is not unique to an HMM.

### Cited Findings
- **Method.** LAMP is "a system of objective analyses, simple models, regression equations, and related thresholds", acting "as an update to GFS MOS guidance". It "bridges the gap between the observations and the MOS forecast". The original 1980s concept was a "simple statistical blend of MOS + OBS + simple model output". It runs every hour, gives hourly projections 1–25 h, and covers ~1600–1692 stations. Ceiling height, conditional ceiling, visibility, conditional visibility and obstruction to vision are produced as probabilities of categories. A best category is then chosen by comparing each probability against a tuned threshold, rarer categories first. — [Ghirardelli, LAMP Aviation Workshop, Gray ME, 2009 [foundational]](https://www.weather.gov/media/mdl/pres/LAMP_Gray_Aviation_Workshop.pdf); [Ghirardelli, AMS Glahn Symposium, 2015](https://www.weather.gov/media/mdl/pres/AMSGlahnSymp2015_Ghirardelli_ppt.pdf)
- **Persistence crossover.** MDL's stated performance model is that "LAMP outperforms persistence for all projections and outperforms MOS in the 1–12 hour projections". LAMP skill "converge[s] to the MOS skill level after the 12 hour projection and become[s] almost indistinguishable by the 20 hour projection", because of "the decreased predictive value of the observations at the later projections". This slide is labelled a **"Theoretical"** performance diagram, not measured scores. — [Ghirardelli 2015](https://www.weather.gov/media/mdl/pres/AMSGlahnSymp2015_Ghirardelli_ppt.pdf)
- **Measured ceiling/visibility vs persistence (2005 redevelopment).** "LAMP is as accurate as persistence in the first 2 or 3 hours, and improves on persistence thereafter." (Search-result excerpt of the MDL paper; the full PDF timed out.) — [Ghirardelli et al., AMS 2005, LAMP overview [foundational]](https://vlab.noaa.gov/documents/6609493/7858387/LAMP_overview_paper_AMS2005_final.pdf)
- **Measured visibility vs persistence (2008 TAF guidance paper).** "Persistence narrowly improves over LAMP in the first two projections for visibility forecasts of < ½ mile." (Search-result excerpt; the full PDF returned 403.) — [MDL, AMS 2008, Statistical guidance for TAFs from LAMP [foundational]](https://vlab.noaa.gov/documents/6609493/36173392/AMSPaper_2008_final.pdf)
- **Verification figure, visibility < 3 mi.** The 2009 workshop shows the threat score for visibility < 3 mi: 0900 UTC LAMP vs 0000 UTC GFS MOS vs persistence, cool season Oct 2007–Mar 2008, 1523 stations. A second chart compares LAMP, TAF and GFS MOS on POD/FAR/CSI for "IFR and lower" at national TAF sites, Jul–Dec 2008, 0–6 h, scheduled TAFs only. The numeric values are in chart images and could not be extracted. — [Ghirardelli 2009](https://www.weather.gov/media/mdl/pres/LAMP_Gray_Aviation_Workshop.pdf)
- **LAMP vs NWP.** LAMP station categorical forecasts of ceiling height, visibility and IFR-or-lower "are more accurate than the RUC20 and WRF-NMM ceiling height and visibility forecasts interpolated to stations". — [Ghirardelli & Rudack 2010, comparative verification of LAMP vs NWP](https://vlab.noaa.gov/documents/6609493/7858387/Ghirardelli_Rudack_LAMPvNWP_2010.pdf)
- **LAMP vs TAF (2018 sample).** Boyd & Guinn (2019, *Atmosphere* 10:127) used 823 LAMP forecasts across 39 states, Jul–Dec 2018. For ceiling flight category, LAMP POD was VFR 0.67 / IFR 0.78 vs TAF 0.57 / 0.56 (p < 0.031). IFR FAR was 0.48 for LAMP vs 0.81 for TAF (p < 0.001). VFR FAR was 0.25 vs 0.19 (not significant). CSS was higher for LAMP for both categories. The FAA recommends LAMP only as a supplement to the TAF. — [Boyd & Guinn 2019, ERAU portfolio record](https://portfolio.erau.edu/en/publications/efficacy-of-the-localized-aviation-mos-program-in-ceiling-flight-/)
- **Foundational precursor (observations-only regression).** Vislocky & Fritsch (1997, *Wea. Forecasting* 12:31–43) ran multiple linear regression on a network of surface observations and was "far superior to persistence climatology at all lead times (5%–20% improvement)". It beat a MOS-based technique at 1 h and 3 h by ~4% on average and was similar at 6 h, "near the crossover point when the MOS guidance becomes more important than the observations". A follow-on reported 10–~30% improvement over persistence climatology for standard categories (ceiling < 1000 ft, visibility < 1 mi). (Secondary summaries; full text not retrieved.) — [MetEd summary page](https://www.meted.ucar.edu/dlac/website/resources/short.htm); [AMS confex follow-on paper](https://ams.confex.com/ams/pdfpapers/46705.pdf) **[foundational]**
- **Predictor importance at short leads.** In the Vienna ordered-logistic nowcasts (section 3), the current low-visibility state is selected first at every lead. Kneringer et al. explicitly confirm "the findings from (Vislocky and Fritsch 1997) that persistence is already a good benchmark". — [Kneringer et al. 2018/2019, Pure Appl. Geophys.](https://link.springer.com/article/10.1007/s00024-018-1863-4)

### Inferences
- Even NWS's dedicated system needs MOS/NWP information to beat persistence beyond ~2–3 h, and it only ties persistence at 1–2 h. An observation-only HMM that is 2 points below persistence at 1 h is therefore mainly losing information it already has: its transition prior pulls the forecast away from the current state. It is not missing a key data source.
- LAMP's design ideas transfer to a METAR/TAF-only system: per-category probabilities, threshold-tuned best category, and separate equations per projection hour. A TAF used as a predictor plays the role MOS plays in LAMP: the "slow" prior that the observation term decays toward.
- Publishing a per-category *threshold* (choosing a category when its probability exceeds a tuned cutoff, rare categories first) is how LAMP trades bias against POD for rare IFR/LIFR. This maps directly onto a WAIT/REROUTE decision threshold.

### Gaps
- The exact LAMP vs persistence vs TAF threat scores by hour (e.g., IFR ceiling at 1, 2, 3, 6 h) are in Ghirardelli & Glahn (2010, *Wea. Forecasting* 25(4), "The Meteorological Development Laboratory's Aviation Weather Prediction System"). The AMS PDF returned 403, so no numbers are reported here.
- The current (post-2015, HRRR/MRMS-based) LAMP ceiling/visibility redevelopment and its verification were not retrieved.

---

## 2. Analog ensemble / k-nearest-neighbour forecasting of ceiling and visibility

### Takeaway
Hansen's fuzzy-kNN analog system (WIND, Canada) is the closest published analog to a METAR-only nowcaster. It searches decades of hourly airport observations for past METAR sequences similar to the current one, beats persistence and TAFs (HSS up to ~0.56), and runs operationally at ~190–198 Canadian airports. Its success rests on **long archives (decades)**. Analog ensembles in the Delle Monache style (Verlinden & Bright 2017; Alaoui et al. 2022) are NWP-driven: the analogs are found in model space, not observation space.

### Cited Findings
- **WIND, early version.** WIND fuses fuzzy logic with case-based reasoning: a fuzzy similarity measure finds the k nearest neighbours in an airport's historical database. A 2000 test produced 6-h predictions using **34 years of hourly observations**. — [Hansen, AMS 2000, analog forecasting of ceiling and visibility using fuzzy sets [foundational]](https://ams.confex.com/ams/annual2000/webprogram/Paper5500.html)
- **WIND-2.** The neighbours were adapted into probabilistic time-evolution forecasts and compared against persistence and official forecasts. Each forecast took about 1 s. — [Hansen et al., AMS 2003 [foundational]](https://ams.confex.com/ams/annual2003/webprogram/Paper52859.html)
- **WIND-3.** Deterministic (2007) and probabilistic (2008) predictions of ceiling and visibility. It uses "historical and current airport observations (METARs), and model-based guidance". Similarity is measured between "complete series of METARs" (the past situation) and the current situation. Coverage is 198 Canadian airports. — [Hansen 2007, *Wea. Forecasting* 22(6):1319–1330 [foundational]](https://journals.ametsoc.org/waf/article/22/6/1319/39024/A-Fuzzy-Logic-Based-Analog-Forecasting-System-for); [Hansen et al., AMS 2008, update on WIND-3 [foundational]](https://ams.confex.com/ams/88Annual/techprogram/paper_133359.htm)
- **WIND-3 skill (secondary citation).** Alaoui et al. (2022) describe Hansen (2007) as an analog system at 190 Canadian airports "reaching HSS up to 0.56 and outperforming persistence and TAFs". — [Alaoui et al. 2022, *Atmosphere* 13:1704](https://mdpi.com/2073-4433/13/10/1704)
- **Verlinden & Bright (2017, *Wea. Forecasting* 32(5):1765–1780).** Analogs were drawn from the full 30-year NOAA GEFS reforecast (GEFS/R) and verified against historical METAR ceiling and visibility. The method "yielded skillful probabilistic forecasts of flight conditions (IFR vs VFR) at most of the FAA's Core 30 airports" through 30 h. This is **NWP-dependent**: it needs a 30-year reforecast. — [Verlinden & Bright, AMS 2016 manuscript](https://ams.confex.com/ams/96Annual/webprogram/Manuscript/Paper283616/NGGPS_VerlindenBright_AMS2016.pdf); [NOAA repository](https://repository.library.noaa.gov/view/noaa/54949)
- **Alaoui et al. (2022), Morocco AnEn.**
  - Setup: 8 AROME (2.5 km) predictors, 25 members, trained 2016–2018, verified 2019, at 15–17 airports; visibility capped at 10 km.
  - Skill vs persistence (same hour, previous day): the 30th-percentile member gives HSS ≈ 0.6 vs ≈ 0.5 for persistence (abstract: 0.65), and BSS ≈ 0.4 for thresholds < 1000 m.
  - Weaknesses: the ensemble is **under-dispersive** with a large positive (too-high) visibility bias for fog (~+2600 m in the morning). Climatology beat the AnEn in the morning hours.
  - On rare events, the authors note that rare thresholds shrink the sample and BSS needs more samples to stabilize. They suggest rare-event calibration as future work.
  - — [Alaoui et al. 2022](https://mdpi.com/2073-4433/13/10/1704)
- **Analog k-NN as a baseline.** In a 21.8-year METAR fog nowcasting study at Ankara (non-peer-reviewed student project), analog k-NN was one of 13 methods. Tree boosting and RNNs were the top performers (numbers in section 3). — [Esenboğa fog nowcasting repository](https://github.com/AtaSakik/esenboga-fog-nowcasting)

### Inferences
- Observation-space kNN is conceptually the nonparametric cousin of the HMM: "find past hours whose last N METARs look like now, then report what happened next". Its strength is that it automatically respects persistence: if the current state is LIFR, the nearest neighbours were also LIFR.
- Its weakness for this project is data volume. Hansen used 30+ years per airport. With ~3 months per airport, LIFR/fog neighbour sets will contain only a handful of events. Pooling analogs across the 12 airports (normalising features, adding airport as a soft feature) is the only realistic way to use kNN here. Even then, expect noisy probabilities for LIFR and below-minimums.
- Pulling more historical winters from IEM is cheap (decades of METARs are available), and it is exactly what makes analog methods work.

### Gaps
- Hansen (2007) verification tables (HSS by lead time and category, vs persistence and TAF) were not retrievable; the 0.56 figure is a secondary citation.
- No Delle Monache paper applying AnEn specifically to ceiling/visibility was found; his group's AnEn aviation work appears to be done by others (Verlinden & Bright; Alaoui et al.).

---

## 3. Logistic regression, gradient boosting, random forests for fog, low ceiling, visibility and flight category

### Takeaway
The best-documented cold-season low-visibility nowcasts use **ordered (proportional-odds) logistic regression or boosted trees on station observations**. They consistently beat persistence, but by margins that are **small at +30 min to +1 h and grow with lead time**. The single most important predictor at ≤ 2 h is the current category or state, followed by visibility, dew-point depression or RH, and time of day (solar zenith angle). NWP predictors matter only beyond ~2–3 h.

### Cited Findings
- **Kneringer, Dietz, Mayr & Zeileis (2018/2019, *Pure Appl. Geophys.*): Vienna airport, cold season.**
  - Model: ordered logistic regression (OLR) on standard station measurements, forecasting 4 ordered low-visibility-procedure (LVP) states defined by RVR and ceiling thresholds.
  - Data: 30-min data, Sep 2008–Mar 2017 (9 cold seasons, ~85,000 observations, ~5,000 in LVP states). LVP ≥ 1 occurs in ~4.5% of all hours. Leads were +30, +60, +90 and +120 min, with one model per lead.
  - Predictors: chosen by forward stepwise RPS selection with 10-fold CV and bootstrap. The **current LVP state is selected first at every lead**, then horizontal visibility and humidity measures (vis, dpd, RH). Ceiling enters only at +90/+120 min. Solar zenith angle grows in importance with lead. Wind speed and the 2 m–tower temperature difference were *never* selected.
  - Results: OLR beats climatology and persistence at every lead, and "the benefit of OLR over persistence increases" with lead. Persistence is "a strong contender at the shortest lead times". Human nowcasts were "comparable to persistence", so OLR also beat the human forecasters.
  - — [Kneringer et al., Springer](https://link.springer.com/article/10.1007/s00024-018-1863-4); [working-paper version](https://www2.uibk.ac.at/downloads/c4041030/wpaper/2017-21.pdf)
- **Same paper, OLR coefficients.** The persistence coefficient (current LVP ≥ 1 vs 0) decays with lead: 2.77 → 1.87 → 1.51 → 1.25 for +30 → +120 min. Coefficients for dpd (~ −0.7) and solar zenith angle (0.003 → 0.009) stay level or grow. The model "converge[s] to climatology with increasing lead times". — [Kneringer et al. working paper](https://www2.uibk.ac.at/downloads/c4041030/wpaper/2017-21.pdf)
- **Dietz, Kneringer, Mayr & Zeileis (2019, *ASCMO* 5:101–114): Vienna.**
  - Model: component-wise gradient boosting with conditional-inference-tree base learners for an **ordinal** response, compared with ordered logistic regression, persistence and climatology. Data: Nov 2011–Nov 2017 cold seasons.
  - Predictors by lead: at +1 h the most important is the observed LVP state (~107% permutation impact), then dew-point depression, RVR and visibility. Up to ~+2 h, the latest observations of LVP state, dpd and visibility dominate. From ~+3 to +18 h, NWP dew-point depression takes over.
  - Results: observation-based boosted trees beat persistence and climatology at every lead, with the margin over persistence smallest at the shortest leads. Persistence beat NWP-only (HRES) boosted trees up to +2 h. Combined observation+NWP trees were ~10% better than ordered logistic regression (RPSS) at short leads.
  - — [Dietz et al. 2019](https://ascmo.copernicus.org/articles/5/101/2019/)
- **Herman & Schumacher (2016, *Wea. Forecasting*): random forests, boosting, kNN and SVM.** These were trained on GEFS reforecasts for KSEA, KDEN, KSFO and KIAH fog/visibility. They showed "statistically significantly enhanced skill… relative to both operational guidance and climatology at all stations", with skill scores of ~0.3–0.4 (least at KSEA, most at KIAH). No single algorithm was best overall. **NWP-dependent.** — [AMS 2016 abstract](https://ams.confex.com/ams/96Annual/webprogram/Paper286982.html)
- **Ankara Esenboğa (non-peer-reviewed student project, 2026).** 21.8 years of METAR/SPECI, 13 methods (logistic regression, k-NN, RF, XGBoost, LightGBM, CatBoost, EBM, MLP, GRU/LSTM/TCN/Transformer, ensemble), with test seasons 2022/23–2025/26 held out.
  - Fog (vis < 1000 m) CSI, best model vs persistence: 0.729 vs 0.652 (1 h), 0.472 vs 0.321 (3 h), 0.341 vs 0.129 (6 h).
  - Best Brier skill: 0.742 / 0.463 / 0.317. ILS-category RPSS for the ensemble: 0.64 / 0.43 / 0.28, vs persistence 0.43 / −0.17 / −0.70.
  - At 1 h, LightGBM beat the official METAR TREND by ΔCSI +0.106 (95% CI 0.073–0.138).
  - SHAP: at 1 h, current humidity/visibility state accounts for 78% of attribution. At 6 h, the solar cycle (28%) and boundary-layer memory (21%) lead.
  - — [Esenboğa repository](https://github.com/AtaSakik/esenboga-fog-nowcasting)
- **North India airports (short-term fog).** "The most important feature is visibility at the current time point, and this explains why the persistence model is a strong baseline." The best gradient boosting model reached macro-F1 0.76 and accuracy 0.87, vs persistence accuracy 0.85. (Search-result excerpt.) — [ACM, Short-Term Fog Forecasting… North India](https://dl.acm.org/doi/fullHtml/10.1145/3632410.3632449)
- **Marine fog (NOAA repository).** SVR's nowcasting skill for dense fog beat persistence even where it was less skillful than persistence for high visibility, so gains are class-dependent. (Search-result excerpt.) — [NOAA repository, marine fog visibility ML](https://repository.library.noaa.gov/view/noaa/69534/noaa_69534_DS1.pdf)
- **Transferability.** A 2025 preprint warns that many airport-fog ML models rely on location-specific features and fail to transfer across sites. (Search excerpt; arXiv could not be fetched.) — [arXiv 2510.21819](https://arxiv.org/pdf/2510.21819)
- **MIT Lincoln Lab, NYC (Robasky & Wilson 2006): regional-observation regression for LGA ceiling.**
  - Data and method: non-linear regression in the GAM spirit on hourly surface observations from ~20 reliable stations within 200 km of NYC (including TEB, EWR, LGA, JFK). Base variables were u/v wind, T, Td, pressure, ceiling, visibility and dew-point depression, plus lags and differences. Training covered 1977–2004 and was **conditioned on ceiling ≤ 2000 m already present at LGA** (~40,000 hourly cases).
  - Models: separate models for each lead from 1–12 h, focusing on 1–3 h, with the explicit goal of predicting IFR onset/cessation. A 10-member ensemble of regression models, each cross-validated 100 times on 90/10 splits.
  - Context: the authors note Northeast cool-season IFR is "more affected by synoptic dynamics, and less by the diurnal component" than SFO stratus.
  - — [Robasky & Wilson 2006, MIT LL / AMS [foundational]](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/Robasky_2006_ARAM_MS-21565_WW-12662.pdf)

### Inferences
- The consistent recipe at ≤ 2 h is an ordinal model of the *next* category given the *current* category (a persistence term with a large, lead-decaying coefficient) plus dpd/RH, visibility and ceiling values within the current category (distance to the category boundary), short trends, wind direction sector and time of day. This is essentially an input-dependent transition matrix.
- An HMM with a single fixed transition matrix (or a semi-Markov duration model) cannot condition transitions on dpd, trend or solar angle. That is the most likely reason it loses to persistence. A cheap fix that the literature supports is to replace or augment HMM transitions with an ordered-logit or multinomial-logit transition model fed by these covariates (an "input-output HMM" or covariate-dependent Markov chain).
- For the 5-category flight-category target, ordered logistic regression is the natural first model: few parameters, robust on small data, and calibrated probabilities. Gradient boosting tends to win only with several years of data (Dietz: 6 cold seasons; Esenboğa: 18 training years).
- Northeast IFR is largely synoptic (Robasky). Regional predictors such as upstream station ceilings and pressure tendencies, all of which are available among the 12 airports themselves, are likely more valuable than local radiation-fog predictors, except at radiation-fog-prone sites (e.g., KORH, KALB, KBDL in calm clear nights) and advection-fog coastal sites (KACK, KISP, KBOS). This is an inference, not tested in the sources.

### Gaps
- Robasky & Wilson 2006 skill numbers for LGA (vs persistence or TAF) were not in the retrieved pages. Follow-up NECV verification reports were not found.
- No peer-reviewed study was found that reports multi-class *flight-category* accuracy vs persistence at 1 h for US Northeast winter specifically.

---

## 4. TAF verification: accuracy for IFR/LIFR, onset/cessation, biases, statistical post-processing

### Takeaway
Human TAFs have modest skill for IFR in the first 6 h. Historically national IFR POD was ~0.45–0.48 with FAR ~0.62–0.69 (FY02–04), and a 2018 sample shows IFR-ceiling POD 0.56 and FAR 0.81 for TAFs vs 0.78 and 0.48 for LAMP. The TAF is therefore a weak, biased sensor for low categories: it misses and over-forecasts. Treating it as a down-weighted predictor, as the agent already does, is consistent with the evidence. No source was found that quantifies onset/cessation *timing* error.

### Cited Findings
- **NWS GPRA metric.** The headline NWS TAF metric is IFR POD and FAR in the first 6 h of the TAF, run at NWS HQ for ~565 TAF sites. Starting FY04, the thresholds changed from 200 ft / ½ mi to 1000 ft / 3 mi. National IFR POD stayed around the mid-40s to ~48%, while FAR fell from 69% to 62% over FY02–FY04; "the biggest improvement has been the FAR; POD has stayed". — [NWS aviation newsletter 2004 [foundational]](https://webharvest.gov/peth04/20041019020240/http:/nws.noaa.gov/om/aviation/pdfs/wtf-sum04.pdf)
- **Verification practice.** NWS forecasters use the Performance Management "Aviation Verify" tool (data 2005–present). POD = hits/(hits+misses) and FAR = false alarms/(hits+false alarms). — [Maxwell, NWS IWAWS 2022, Using TAF verification to improve forecasts](https://www.weather.gov/media/rev/IWAWS/PDFs/2022/Brandt%20Maxwell%20-%20Using%20TAF%20Verification%20to%20Improve%20Forecasts%20and%20Decision.pdf); [NWS TAF Verification & DSS](https://weather.gov/media/aviation/afp/TAF_Verification_Improving_Forecasts_DSS.pdf)
- **TAF vs LAMP, ceiling categories.** TAF IFR-ceiling POD was 0.56 vs LAMP 0.78, and TAF IFR FAR 0.81 vs LAMP 0.48 (823 forecasts, Jul–Dec 2018). — [Boyd & Guinn 2019](https://portfolio.erau.edu/en/publications/efficacy-of-the-localized-aviation-mos-program-in-ceiling-flight-/)
- **LIFR.** An AOPA summary of the Embry-Riddle work says TAFs missed LIFR (ceiling < 500 ft and/or visibility < 1 sm) "44 percent of the time". This is secondary, and the summary does not make clear whether it is a miss rate or a false-alarm rate. — [AOPA, "TAF or LAMP?", 2022](https://www.aopa.org/news-and-media/all-news/2022/august/pilot/wx-watch-taf-or-lamp)
- **European practice (Austro Control).** TAFs are verified using time windows and ranges of forecast conditions (to handle BECMG/TEMPO). Hit rate/POD "shows rather low ability to forecast low maximum values, but much better scores for minimum values". — [Mahringer 2008, Austro Control TAF verification [foundational]](https://wiki.met.no/_media/nordavimet-taf-verification/2008_mahringer_taf_verification_fulltext.pdf)
- **IFR-frequency effects.** POD/FAR comparisons across sites are confounded by how often IFR occurs; a scale normalization has been proposed. — [National Weather Association *J. Operational Meteorology* 2013](https://nwafiles.nwas.org/file/nwafiles/jom/articles/2013/2013-JOM22/2013-JOM22.pdf)
- **Statistical guidance designed for TAF production.** LAMP was explicitly redeveloped to supply hourly guidance to TAF writers and is ingested into the TAF-preparation software (AvnFPS). TAF lengths (to 30–36 h) exceed LAMP's 25 h. — [Ghirardelli 2009](https://www.weather.gov/media/mdl/pres/LAMP_Gray_Aviation_Workshop.pdf); [MDL, AMS 2008 [foundational]](https://vlab.noaa.gov/documents/6609493/36173392/AMSPaper_2008_final.pdf)
- **ML vs official short-range forecast.** At Ankara, LightGBM beat the official METAR TREND (a 2-h landing forecast) for fog at 1 h by ΔCSI +0.106 (non-peer-reviewed). — [Esenboğa repository](https://github.com/AtaSakik/esenboga-fog-nowcasting)

### Inferences
- The TAF's IFR FAR is high (0.6–0.8) and its POD is middling (0.45–0.57). As evidence for "IFR or lower in the next hours", a TAF should be encoded with *asymmetric*, category-specific likelihoods learned from data: P(TAF says IFR | truth IFR) ≈ 0.5–0.6, and P(TAF says IFR | truth not IFR) high relative to the base rate. That is better than a single global down-weighting factor.
- The project can do statistical TAF post-processing cheaply. Estimate a confusion matrix of TAF-predicted category (including TEMPO/PROB groups as separate features) vs observed METAR category, by lead hour and airport group, on the training winter. Use it either as the HMM emission model for the TAF "sensor" or as features in an ordinal-logit nowcaster. This is the direct analogue of what MOS does for NWP.

### Gaps
- No source quantifies TAF **onset/cessation timing errors** for IFR/LIFR (e.g., mean absolute timing error of the IFR-to-MVFR improvement). The literature found verifies occurrence (POD/FAR) only.
- A figure of NWS FY2024 national IFR POD 0.657 / FAR 0.359 / CSI 0.48 appeared in a search summary, but no traceable primary URL was returned, so it is **unverified**.
- No peer-reviewed paper was found that statistically post-processes TAF text, e.g., learning calibrated probabilities from TAF groups. This appears to be an under-studied niche.

---

## 5. Forecasting dissipation timing of fog / low ceilings and duration of freezing precipitation

### Takeaway
Dissipation (burn-off) timing has a small operational literature built on regression of clearing time against morning observations. The best documented is MIT Lincoln Lab's SFO Marine Stratus system, with median absolute error ~0.5–1.0 h. Dissipation is described as under-researched relative to onset. No statistical or survival-analysis study of freezing-precipitation duration was found.

### Cited Findings
- **SFO Marine Stratus Forecast System (MIT LL, FAA AWRP).** Inputs were field sensors, regional surface observations, the Oakland sounding and GOES-West satellite data. The "Local Model" used separate regression equations for each issuance hour, 13–18 UTC, correlating predictors with historical clearing times. A Regional Statistical Forecast Model used GAM-style regression. Transferred to the NWS Monterey office in 2004. — [Clark 2006, MIT LL ATC-319 [foundational]](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/atc-reports/Clark_2006_ATC-319_WW-15318.pdf); [Clark 2002 [foundational]](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/Clark_2002_ARAM_MS-15290_WW-10474.pdf)
- **SFO regional statistical model, operational verification (2003–04 warm seasons).**

  | Issue time (UTC) | n | Median absolute error (h) | Bias (h) |
  |---|---|---|---|
  | 09 | 107 | 0.96 | 0.40 |
  | 11 | 121 | 1.03 | 0.58 |
  | 13 | 124 | 0.84 | 0.27 |
  | 15 | 123 | 0.89 | 0.45 |
  | 16 | 116 | 0.74 | 0.33 |
  | 17 | 87 | 0.51 | 0.01 |
  | 18 | 55 | 0.45 | 0.28 |

  Burn-off is typically 16–18 UTC. The positive bias means the model predicted clearing too late. — [Robasky & Wilson 2006, Table 1 [foundational]](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/Robasky_2006_ARAM_MS-21565_WW-12662.pdf)
- **SFO vs Northeast regimes.** SFO stratus dissipation is "a diurnal phenomenon, governed primarily by mesoscale and radiative processes". The Northeast winter ceiling problem "is more affected by synoptic dynamics, and less by the diurnal component". — [Robasky & Wilson 2006](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/Robasky_2006_ARAM_MS-21565_WW-12662.pdf)
- **US Air Force bases.** A 2004 AFIT thesis built a statistically based probabilistic tool for fog/low-stratus dissipation times at Dover, McGuire and Andrews AFB, which are in the Mid-Atlantic, near the target region. (Search excerpt; full text not reviewed.) — [AFIT thesis via CORE [foundational]](https://core.ac.uk/download/354268587.pdf)
- **Dissipation as classification/regression.** A Korean sea-fog study formulated dissipation as binary classification (dissipate or not) and as regression. It notes that "fog dissipation is a relatively under-researched area when compared with fog prediction". — [MDPI *Sensors* 21:5232](https://mdpi.com/1424-8220/21/15/5232)
- **Time-of-day as a dissipation driver.** Solar zenith angle's importance grows with lead time in the Vienna OLR nowcasts, and the solar cycle is the top SHAP driver at 6 h at Ankara. Both say timing of radiative dissipation is captured largely by a diurnal predictor. — [Kneringer et al.](https://www2.uibk.ac.at/downloads/c4041030/wpaper/2017-21.pdf); [Esenboğa repository](https://github.com/AtaSakik/esenboga-fog-nowcasting)

### Inferences
- The project's semi-Markov duration extension is the right *structure* for dissipation and freezing-precipitation timing. The literature suggests making the duration (hazard) depend on covariates: hour of day or solar angle for radiation fog, and dpd trend, wind shift or pressure tendency for synoptic IFR. A discrete-time hazard model, i.e., logistic regression on "does the event end in the next hour, given it has lasted d hours and covariates x", is the survival-analysis equivalent. It is trivially fit with the same tools as the ordinal-logit nowcaster.
- With ~3 months of data, a duration model per category per airport will be data-starved. Pool across airports and use a parametric hazard (e.g., Weibull or log-logistic) with a few covariates.

### Gaps
- **Freezing-precipitation duration:** no statistical, ML or survival-analysis forecasting study was found in this search.
- Survival analysis applied explicitly to IFR or fog duration at airports was not found. A 2026 arXiv title "A stochastic model for fog forecasting" (arXiv 2606.05590) appeared in results but was not reviewed.

---

## 6. What is realistic from ~3 months × 12 airports, and how much more data helps

### Takeaway
The one direct experiment found (Vienna, ordered logistic regression) shows that **1 cold season (~5,000 half-hourly obs) is already enough to fit a parsimonious ordinal-logit nowcaster, 2 cold seasons gives a measurable improvement, and more than 2 adds little**. Flexible methods need much more: analog/kNN systems used 30+ years and ML boosting studies 6–20 years. For this project, the evidence favours low-parameter models (ordinal or multinomial logit with persistence plus a few covariates, pooled across airports) and adding more historical winters from IEM. The expected gain over persistence at 1 h is small: a few points of accuracy or RPSS at best, larger at 3–6 h.

### Cited Findings
- **Training-length experiment.** Kneringer et al. trained +60-min OLR models on 1 to 6 cold seasons and tested out-of-sample on 3 cold seasons. Results show "a slight model improvement… from 1 cold season to 2 cold seasons". Models on ≥ 2 seasons have similar skill (4 seasons best). "The shortest training data set length of 1 cold season includes about 5000 observations which is already an appropriate data set to estimate an OLR model." Summary: "forecast accuracy improves with increasing training data set length up to 2 cold seasons and remains similar for longer training data sets." — [Kneringer et al. working paper](https://www2.uibk.ac.at/downloads/c4041030/wpaper/2017-21.pdf)
- **Rare-event volume.** Vienna's 9 cold seasons gave ~85,000 observations, of which only ~5,000 were LVP states. The authors call this "sufficient… despite the rare occurrence". — [Kneringer et al.](https://www2.uibk.ac.at/downloads/c4041030/wpaper/2017-21.pdf)
- **Data volumes in other successful systems:**
  - Hansen's WIND: 34 years of hourly observations — [Hansen 2000](https://ams.confex.com/ams/annual2000/webprogram/Paper5500.html)
  - MIT LL NYC: 1977–2004, ~40,000 conditional cases — [Robasky & Wilson 2006](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/Robasky_2006_ARAM_MS-21565_WW-12662.pdf)
  - Dietz et al.: 6 years (1,177 cold-season 06 UTC cases for the longer-range models) — [Dietz et al. 2019](https://ascmo.copernicus.org/articles/5/101/2019/)
  - Verlinden & Bright: a 30-year reforecast — [NOAA repository](https://repository.library.noaa.gov/view/noaa/54949)
  - Ankara: 21.8 years — [Esenboğa repository](https://github.com/AtaSakik/esenboga-fog-nowcasting)
  - Morocco AnEn: 3 training years, under-dispersive with fog bias — [Alaoui et al. 2022](https://mdpi.com/2073-4433/13/10/1704)
- **Size of the gain over persistence at short leads.** Gains are consistently smallest at the shortest leads. At 1 h fog, Ankara reports CSI 0.73 vs 0.65 for persistence. North India reports accuracy 0.87 vs 0.85 for persistence. Vienna shows OLR beating persistence with a gap that widens from +30 to +120 min. LAMP is roughly equal to persistence for 2–3 h. — [Esenboğa](https://github.com/AtaSakik/esenboga-fog-nowcasting); [ACM North India](https://dl.acm.org/doi/fullHtml/10.1145/3632410.3632449); [Kneringer et al.](https://link.springer.com/article/10.1007/s00024-018-1863-4); [MDL 2005 [foundational]](https://vlab.noaa.gov/documents/6609493/7858387/LAMP_overview_paper_AMS2005_final.pdf)
- **Site specificity.** Kneringer et al. say their system "is transferable to other airports but it needs to consider site-specific predictors". The 2025 arXiv preprint reports cross-site transfer failures for location-specific ML models. — [Kneringer et al.](https://www2.uibk.ac.at/downloads/c4041030/wpaper/2017-21.pdf); [arXiv 2510.21819](https://arxiv.org/pdf/2510.21819)

### Inferences
- **Arithmetic for this project.** ~52k METARs across 12 airports over 5 months is ≈ 4,300 per airport, including SPECIs. The Nov–Jan training split is ≈ 2,600 per airport, ≈ 31k pooled. Pooled, that is in the same order as Vienna's single-season ~5,000 (30-min) observations ×6. So a pooled ordinal or multinomial logit with ≲ 20–30 coefficients is well within reach. Per-airport boosted trees or kNN are not, especially for LIFR or below-minimums, which may number only tens of hours per airport.
- **Train/test seasonal shift.** Training on Nov–Jan and testing on Feb–Mar is a distribution shift: more daylight, different fog/snow regimes. That alone could cost the HMM against persistence, which needs no training. Adding prior winters' Feb–Mar data from IEM directly addresses this and is the single highest-value data action suggested by the training-length evidence. Kneringer's curve suggests 2+ winters capture most of the benefit for a parsimonious model.
- **Realistic targets** at 1 h, from the literature's margins: +1–3 points of category accuracy and a few percent RPSS over persistence. Larger gains should be expected at 2–6 h, and in *probabilistic* scores (Brier, RPS) rather than hit rate. Persistence is a degenerate 100%-confidence forecast and is punished by proper scores. For a WAIT/REROUTE decision, calibrated probabilities matter more than beating persistence on categorical accuracy.
- **Deep learning comparison point.** At Ankara, GRU/LSTM won at 3–6 h only with ~18 training years. In Herman & Schumacher, no single algorithm dominated. Neither result supports deep learning on one winter.

### Gaps
- No study was found that reports learning curves specifically for multi-airport, pooled flight-category models, or for fewer than one full season of data.
- No direct evidence was found on how much pooling across airports helps vs per-airport models for ceiling/visibility nowcasting.
