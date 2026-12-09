# Small-data learning, cross-airport pooling and honest evaluation for the WAIT/REROUTE agent

Scope: (a) getting more and better data cheaply, (b) sharing statistical strength across 12 airports and across seasons, (c) rigorous evaluation of small differences between decision policies (120 test flights, about 300 training scenarios), plus meteorological verification standards. Power and sample-size figures marked "computed" were calculated by me with the cited formulas (Python, normal approximation). They are not quoted from a source.

## Q1. Data availability: how far back IEM METAR/TAF/PIREP archives go, other free sources, and the value of more winters

### Takeaway
The project uses one winter, but the free archives go back decades. IEM TAFs start 1 Jan 1996, IEM METARs advertise 1900 to present (via NCEI ISD backfill), and IEM PIREPs start Dec 2000 (an older page said Jan 2015) but are explicitly "not complete". Adding winters is the cheapest way to fix rare-state sparsity: standard errors shrink with the square root of the number of winters, so 5 winters roughly halve them and 10 winters cut them by about 3.2x.

### Cited Findings
- **IEM TAF archive start:** "The TAF archive dates back to 1 January 1996." IEM describes its processing as an attempt at "high fidelity processing and archival of Terminal Aerodome Forecasts (TAF)s". For raw NWS text it points to the AFOS TAFDSM product. Encoding caveat: visibility "Greater than 6 miles is encoded as 6.01". The page states no gaps or quality metrics. — [IEM TAF download](https://mesonet.agron.iastate.edu/request/taf.php)
- **IEM METAR/ASOS archive:** the dataset page lists a "Temporal Domain: 1900-present". Data are sourced from "Unidata IDD, NCEI ISD, MADIS One Minute ASOS, and NCEI GHCNh". Some reports carry only whole-degree Celsius temperatures unless the METAR T-group is present. Some MADIS 5-minute values are stored as missing in the download, although the raw METAR strings keep them. — [IEM METAR dataset page](https://mesonet.agron.iastate.edu/info/datasets/metar.html)
- **One-minute ASOS:** NCEI's 1-minute archive only goes back to 2000, and IEM calls its processing of that format a best-guess effort. — [IEM 1-minute ASOS download](https://mesonet.agron.iastate.edu/request/asos/1min.phtml)
- **Official status:** the AWC archive tool says "NCEI is our official source of archived data". IEM is unofficial and non-operational. — [aviationweather.gov archive tool](https://aviationweather.gov/tools/archive/)
- **IEM PIREP archive:**
  - The current download page says the archive starts December 2000 and warns it "should not be considered 'complete'".
  - The page calls the location-decoding library "crude" and suggests users process the raw reports themselves.
  - Icing and turbulence fields were added in Jan 2023. An IEM product-identifier field was added 31 Jul 2024.
  - An archived 2017 copy of the same page said "Archive starts 20 Jan 2015". The start date is therefore contested and coverage before 2015 is probably sparse or backfilled; verify empirically.
  - Sources: [IEM PIREP download](https://mesonet.agron.iastate.edu/request/gis/pireps.php); [2017 archived copy (UNT web archive)](https://webarchive.library.unt.edu/web/20170119132425/http://mesonet.agron.iastate.edu/request/gis/pireps.php)
- **NOAA NCEI Integrated Surface Database (ISD):** "overall period of record is currently 1901 to present", with many station gaps. It has "over 35,000 stations" (more than 14,000 active) and combines "more than 100 original data sources". ISD v1 was released in 2001, and v2 added QC in 2003. QC covers formats, extreme values, cross-parameter consistency and temporal continuity. NCEI says it is "currently moving its data and applications to the cloud", and some portals are temporarily unavailable. — [NCEI ISD product page](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database)
- **GHCNh:** NCEI's newer hourly product is the Global Historical Climatology Network-hourly, and IEM already lists it as a source. — [NCEI GHCNh](https://ncei.noaa.gov/products/global-historical-climatology-network-hourly)

### Inferences
- **Practical recipe:** pull Nov–Mar for winters 2015/16 through 2024/25 (10 winters) for the same 12 stations from the IEM ASOS and TAF endpoints, using the same parser already in use. Fetch PIREPs only from 2015 onward, and treat their spatial coverage as non-uniform.
- **TAFs are the bottleneck variable for coverage.** The TAF archive (1996+) is long enough for any multi-winter design.
- **Effect on rare-event estimates (computed, binomial SE = sqrt(p(1−p)/n), with p = 0.3 as an example transition probability):**

  | Training events (n) | SE |
  |---|---|
  | 20 (a rare state at one airport) | 0.10 |
  | 50 | 0.065 |
  | 100 | 0.046 |
  | 279 (the current freezing-precipitation sample) | 0.027 |
  | 1,400 (about 5 winters) | 0.012 |

  More winters is the single biggest lever for the 279-report freezing-precipitation survival curve and for the below-minimums states.
- **Use more winters for training, not just testing.** A natural design is to train on winters 1..k and test on winter k+1, or use rolling-origin evaluation over winters (see Q5). This also turns "test Feb–Mar" into many test seasons and multiplies the test-flight count.
- **Quality checks before pooling years:**
  - Station changes: ASOS sensor moves, and the switch to 1-minute sensors after 2000.
  - Encoding changes: present-weather codes, the 6.01 visibility cap in TAFs, and whole-degree Celsius reports.
  - Duplicate or corrected (COR/SPECI) reports.
  - Run per-winter frequency tables of each weather category per station to detect breaks.

### Gaps
- No source found for Ogimet archive depth or terms of use.
- No source found for the exact AWC Data API retention window.
- No source was found documenting known IEM TAF format changes (e.g., the 2008 transition to 30-hour TAFs at major US airports) or TAF archive completeness by year. This should be checked empirically with per-year TAF counts per station.
- No published study was found quantifying how much added winters improve aviation rare-event (LIFR/FZRA) probability estimates. The figures above are statistical arithmetic, not empirical results.
- The PIREP archive start date conflicts (Dec 2000 vs 20 Jan 2015) between page versions.

## Q2. Hierarchical / empirical-Bayes partial pooling across airports (transition matrices, hazards, CPTs)

### Takeaway
Partial pooling (a hierarchical or empirical-Bayes compromise between "one model for all airports" and "one model per airport") is the textbook answer to "few examples per airport". It has well-documented out-of-sample gains (Efron–Morris shrinkage about 2x as efficient as the MLE; Gelman's radon example has the lowest CV error for the multilevel model). For count-based parameters it can be implemented in a few lines by replacing additive smoothing with a Dirichlet prior centred on the pooled (all-airport) estimate, with a strength fitted by empirical Bayes.

### Cited Findings
- **Efron & Morris:** Stein's estimator has uniformly lower mean squared error than the sample mean for a multivariate normal mean (3+ dimensions). In the baseball application (predicting final 1970 batting averages from early-season data) it was "more accurate than the maximum likelihood estimator for every batter". Across examples (including toxoplasmosis prevalence in 36 El Salvador cities) it was "approximately twice as efficient" as the MLE. — [Efron & Morris, RAND R-1394 (1974)](https://www.rand.org/pubs/reports/R1394.html); journal version Efron & Morris, JASA 1975 ([PDF](https://www.medicine.mcgill.ca/epidemiology/hanley/bios602/MultilevelData/EfronMorrisJASA1975.pdf)). Note: the RAND abstract says 14 players. The commonly cited JASA version uses a slightly different player set, which I did not verify.
- **Complete, no and partial pooling (Gelman 2006):** using radon measurements from the 85 counties of Minnesota, Gelman contrasts complete pooling (one estimate for all), no pooling (separate per county) and multilevel partial pooling. Counties with few measurements are pulled further toward the overall mean. In cross-validation, prediction errors were 0.84 (complete pooling), 0.86 (no pooling) and 0.79 (multilevel). — [Gelman, "Multilevel (hierarchical) modeling: what it can and cannot do," Technometrics 2006](https://www.stat.cmu.edu/~brian/463-663/week06/some%20nice%20papers/multi.pdf); book treatment in Gelman & Hill, *Data Analysis Using Regression and Multilevel/Hierarchical Models* (2007), §12.2 "Partial pooling with no predictors" ([PDF](https://www.math.pku.edu.cn/teachers/yaoy/SummerSchool_2010/Gelman_Hill2007))
- **Empirical-Bayes transition matrices:** Seal & Hossain (2015, *Journal of Applied Statistics* 42(3)) estimate Markov transition probabilities by MAP under a conjugate Dirichlet prior, with hyperparameters estimated by EM. Their application is internal migration, not weather. — [Taylor & Francis](https://www.tandfonline.com/doi/abs/10.1080/02664763.2014.963525)
- **Hierarchical priors on HMM transition matrices:** the sticky HDP-HMM (Fox, Sudderth, Jordan, Willsky) places a hierarchical Dirichlet process prior on transition matrices. A shared global base measure ties the rows/groups together, and a "sticky" self-transition bias models persistent states. — [Sticky HDP-HMM tech report](https://people.eecs.berkeley.edu/~jordan/papers/stickyHDPHMM_LIDS_TR.pdf)
- **Weather HMMs with multiple sites and seasonality:** a Bayesian HMM of daily precipitation over South and East Asia models multi-site rainfall with hidden states and lets the hidden-state transition matrix vary with time of year. — [J. Hydrometeorology 17(1), AMS](https://journals.ametsoc.org/view/journals/hydr/17/1/jhm-d-14-0142_1.pdf). A Bayesian hierarchical HMM for hourly rainfall uses Dirichlet(1) priors on transition rows (single series). — [arXiv 1906.03846](https://arxiv.org/pdf/1906.03846v2)

### Inferences
- **Simple, CPU-only implementation (Dirichlet–multinomial empirical Bayes), for each transition row, CPT column or hazard bin:**
  1. Compute the pooled all-airport distribution m (already done today).
  2. For airport a with counts n_a, use the posterior mean θ_a = (n_a + α·m) / (N_a + α).
  3. Choose the concentration α by maximising the Dirichlet–multinomial marginal likelihood across the 12 airports (a 1-D optimisation), or by leave-one-winter-out log-loss.

  This strictly generalises the current setup: additive smoothing is α·m with m uniform, and full pooling is α → ∞. Airports with many observations keep their own estimate; rare states at an airport shrink toward the regional pattern.
- **Hazard curves by spell age:** treat each age bin's hazard as a binomial (ended vs continued). Apply the same Beta(α·h_pooled, α·(1−h_pooled)) shrinkage per airport. Optionally add a second level of pooling across neighbouring age bins (monotone or smoothed hazards).
- **Freezing-precipitation survival curve (279 reports):** pool across airports by default. Allow only an airport-level scale factor, for example a proportional-hazards style multiplier shrunk toward 1.
- **Pooling across seasons:** with multiple winters, add a month or early/late-winter level. That gives a three-level hierarchy (region → airport → month) using the same posterior-mean formula with the parent estimate as m.
- **What to report:** the fitted α values (how much the data say airports differ), and an ablation of no pooling vs full pooling vs partial pooling on held-out log-loss/Brier score per weather state.

### Gaps
- No published study was found that applies hierarchical Dirichlet pooling to airport-level METAR category transition matrices or aviation decision support. Evidence of benefit is from general statistics (Efron–Morris, Gelman radon) and from precipitation HMMs, not from this exact use case.
- No quantified transportation-domain benefit of partial pooling was found in this search.

## Q3. Non-stationarity / seasonality and train(Nov–Jan) to test(Feb–Mar) shift

### Takeaway
The current split confounds "model quality" with "early vs late winter climate". The standard remedies are adding time-of-year as a covariate or hierarchy level, letting transition matrices vary by season (as in published precipitation HMMs), and evaluating with rolling origins across several winters rather than one calendar split. Evidence that cross-validation works for time series is limited to stationary series, so seasonality must be handled explicitly.

### Cited Findings
- **Seasonal transition matrices:** a published Bayesian precipitation HMM lets the hidden-state transition matrix change with time of year. — [J. Hydrometeorology, AMS](https://journals.ametsoc.org/view/journals/hydr/17/1/jhm-d-14-0142_1.pdf)
- **Limits of CV evidence:** Bergmeir & Benítez (2012) concluded their study was limited to stationary time series. Later work (Bergmeir et al. 2018) gave theoretical support for CV only for purely autoregressive stationary models. — [Bergmeir & Benítez, Information Sciences 191 (2012) 192–213](https://research.monash.edu/en/publications/on-the-use-of-cross-validation-for-time-series-predictor-evaluati/); summary in [Petropoulos et al., "Forecasting: theory and practice" (arXiv 2012.03854)](https://arxiv.org/pdf/2012.03854)
- **Walk-forward vs purged CV:** purged k-fold suits model selection, while walk-forward (rolling-origin) validation "answers the live deployment question more directly". — [Purged cross-validation overview](https://en.wikipedia.org/wiki/Purged_cross-validation) (secondary source)

### Inferences
- **Cheapest fix:** add a month (or early/late-winter) indicator as a parent of the weather-state node in the BN and as a covariate or hierarchy level in the transition model. Shrink month-specific counts toward the all-winter estimate (Q2 formula) so late-winter parameters are not estimated from scratch.
- **With multiple winters, evaluate by rolling origin over seasons:** train on winters ≤ k (all months) and test on winter k+1 (Feb–Mar, or all months). Repeating for k = 1..K gives K independent test seasons and a direct estimate of between-season variability.
- **Simple shift diagnostics** (basic domain adaptation):
  - Compare category frequencies (IFR/LIFR/FZRA rates) between training and test months, which is label shift.
  - Train a classifier to distinguish training-period from test-period rows. AUC near 0.5 means little covariate shift.
  - If the shift is mainly in prevalence, prior-shift correction (Saerens et al. 2002, cited in Dal Pozzolo et al. 2015, see Q4) can re-weight posterior probabilities.

### Gaps
- No source was found that quantifies early-vs-late-winter differences in IFR/LIFR or freezing-rain frequency at Northeast US airports. This would have to be measured from the multi-winter IEM data.
- No aviation-specific domain-adaptation study was retrieved.

## Q4. Rare-event learning: imbalance remedies (LIFR, freezing precipitation) and their effect on calibration

### Takeaway
Reweighting or undersampling the rare class leaves ranking (AUC) unchanged but biases posterior probabilities upward. Since this agent feeds probabilities into a cost-based WAIT/REROUTE decision, the better approach is to keep calibrated probabilities (via pooling and more data) and handle asymmetry through the decision threshold or cost matrix. If resampling is used, the probabilities must be corrected afterwards.

### Cited Findings
- **Effect of undersampling (Dal Pozzolo et al. 2015, IEEE SSCI):**
  - Undersampling "does not affect the ranking order returned by the posterior probability, but it significantly impacts classification accuracy and probability calibration".
  - The bias grows with class non-separability.
  - The remedy is Bayes minimum-risk thresholding, building on the prior-shift correction of Saerens et al. (2002).
  - Sources: [IEEE Xplore 7376606](https://ieeexplore.ieee.org/document/7376606); [authors' "warping" code](https://github.com/dalpozz/warping)
- **Correction formula (unverified):** the commonly cited form is p = β·p_s / (β·p_s − p_s + 1), where β is the negative-class sampling rate. It was not confirmed in the retrieved text; check Section 2 of the paper before use. — [IEEE Xplore 7376606](https://ieeexplore.ieee.org/document/7376606)
- **Limits of analytic correction:** a 2024 preprint reports that this analytic calibration is not suitable for all models (e.g., some tree-based models) and can yield poorly calibrated probabilities. — [arXiv 2412.16209](https://arxiv.org/pdf/2412.16209)
- **Brier score on rare events:** "the more rare an event, the easier it is to get a good BS without having any real skill". Evaluating rare events needs skill scores and base-rate-independent measures (Q6). — [JWGFVR verification FAQ](https://jwgfvr.github.io/forecastverification)

### Inferences
- For count-based models (HMM/HSMM, BN CPTs), "class imbalance" shows up as sparse counts, not as a loss function. The relevant remedies are hierarchical shrinkage (Q2) and more winters (Q1), not resampling.
- **Focal loss** is a deep-learning loss reweighting and is not applicable to count-based CPT estimation. This is general knowledge; no source was retrieved here.
- **Prefer cost-sensitive thresholds.** Keep the probabilities honest, then pick the WAIT/REROUTE threshold from the cost ratio (Bayes decision rule: act when p > C_FP / (C_FP + C_FN)) or from the tuned threshold already in the system. Check calibration with a reliability diagram for the rare states.
- **If oversampling scenarios is used** (e.g., deliberately building more freezing-rain decision scenarios for threshold tuning), report results re-weighted to the true prevalence, so accuracy and cost are not inflated.

### Gaps
- No source quantified the calibration damage of reweighting specifically for Dirichlet/count-based models or Bayesian networks.
- No retrieved source covers focal-loss calibration, which is out of scope for CPU-only count models anyway.

## Q5. Rigorous evaluation with small samples: time-series CV, paired tests, power, multiple comparisons

### Takeaway
With 120 paired test flights, a 2–5 point accuracy difference is essentially undetectable.
- McNemar power at n = 120 is about 16–41% (computed) for plausible discordance rates.
- Detecting a 5-point difference at 80% power needs roughly 150–630 flights; detecting 2 points needs about 1,000–3,900 (computed, Connor 1987). The number depends on how often the two policies disagree.

The honest protocol is:
1. Paired tests (McNemar for accuracy; paired bootstrap or Diebold–Mariano/HLN for cost or score).
2. Blocked or rolling-origin CV with purge/embargo gaps between consecutive hours.
3. A single pre-registered primary comparison, with Holm/BH correction for the rest.
4. A test set that is touched as rarely as possible (or a reusable-holdout style mechanism).

### Cited Findings
- **Dietterich (1998), Neural Computation 10(7):1895–1923:**
  - Two widely used tests (including the resampled t-test) have high Type I error and "should never be used".
  - McNemar's test has low Type I error.
  - The new 5×2cv test also has good Type I error and is slightly more powerful.
  - For algorithms that can be run only once, McNemar is the only test with acceptable Type I error. If they can be run 10 times, 5×2cv is recommended.
  - Sources: [Dietterich 1998 PDF](https://web.engr.oregonstate.edu/~tgd/publications/dietterich-approximate-statistical-tests-nc1998.pdf); [ML Anthology](https://mlanthology.org/neco/1998/dietterich1998neco-approximate/)
- **McNemar statistic:** only discordant pairs matter. Q_M = (n01 − n10)² / (n01 + n10). Power depends on the difference of discordant proportions (π01 − π10), which sets the effect, and on their sum, which sets the variance. — [SAS PROC POWER, McNemar details](https://support.sas.com/documentation/cdl/en/statug/66103/HTML/default/statug_power_details55.htm)
- **Connor (1987) sample size (one-sided):** N = {z_{1−α}·√(π10+π01) + z_power·√[π10+π01 − (π01−π10)²]}² / (π01−π10)². Miettinen (1968) gives an alternative variance correction. — [SAS PROC POWER](https://support.sas.com/documentation/cdl/en/statug/66103/HTML/default/statug_power_details55.htm)
- **Diebold–Mariano and the HLN (1997) small-sample fix:**
  - Harvey, Leybourne & Newbold (1997), *International Journal of Forecasting* 13:281–291, multiply the DM statistic by √[(T + 1 − 2h + h(h−1)/T)/T] and compare it with Student-t critical values.
  - This reduces size distortion in small samples.
  - Later work notes the long-run variance estimate can be negative for multi-step forecasts in small samples, and that "fixed-m" approaches can outperform HLN.
  - Sources: [Nottingham repository](https://nottingham-repository.worktribe.com/OutputFile/892033); [R `fDMA::mdmtest` documentation](https://search.r-project.org/CRAN/refmans/fDMA/html/mdmtest.html); [Coroneo & Iacone (J. Applied Econometrics)](https://eprints.whiterose.ac.uk/155897/15/jae.2756.pdf)
- **Bergmeir & Benítez (2012):** blocked cross-validation is recommended for time series. It gave more robust model selection than last-block (holdout-at-end) evaluation, which was the least robust, but the study covered only stationary series. Bergmeir et al. (2014) found blocked CV preferable to forward validation for small samples. — [Monash research portal](https://research.monash.edu/en/publications/on-the-use-of-cross-validation-for-time-series-predictor-evaluati/); [Petropoulos et al. review, arXiv 2012.03854](https://arxiv.org/pdf/2012.03854)
- **Purging and embargo (López de Prado, *Advances in Financial Machine Learning*, Wiley 2018, ch. 7):**
  - Purging drops training observations whose label windows overlap the test fold.
  - The embargo excludes a buffer after the test fold to block serial-correlation leakage.
  - Folds must be contiguous time blocks, not shuffled.
  - Informal sources quote embargoes of about 1–2% of samples. Treat that figure as anecdotal.
  - Sources: [Wikipedia: Purged cross-validation](https://en.wikipedia.org/wiki/Purged_cross-validation); [purging/embargo lesson](https://5x5x5x5.github.io/quant-lessons/backtest/purging-embargo/) (secondary)
- **Reusable holdout (Dwork, Feldman, Hardt, Pitassi, Reingold, Roth, *Science* 2015):**
  - Repeatedly querying a holdout set adaptively causes overfitting to it.
  - The fix is to access the holdout only through a differentially private mechanism. Thresholdout answers from the training set and only reveals holdout information (with noise) when training and holdout answers diverge by more than a threshold.
  - It can answer a number of queries exponential in n, provided the number of overfitting events is at most about quadratic in n.
  - The "Ladder" variant targets benchmark leaderboards.
  - Sources: [Google Research blog, Aug 2015](https://research.google/blog/the-reusable-holdout-preserving-validity-in-adaptive-data-analysis/); [arXiv 1506.02629](https://arxiv.org/abs/1506.02629); [Roth's paper page](https://cis.upenn.edu/~aaroth/reusable.html)

### Inferences
**Power for paired accuracy (computed with the Connor formula, two-sided α = 0.05, 80% power).** Flights needed, by accuracy difference d and the fraction of flights on which the two policies disagree (π01 + π10):

| d \ discordance | 5% | 10% | 20% |
|---|---|---|---|
| 2 points | 979 | 1,960 | 3,922 |
| 3 points | 434 | 870 | 1,742 |
| 5 points | 155* | 312 | 626 |

*At 5% discordance, a 5-point difference means every disagreement favours one policy. This is a degenerate best case.

- **Power at the current n = 120 (computed):** about 0.41 for d = 5 points with 10% discordance, 0.23 for d = 5 points with 20% discordance, 0.18 for d = 3 points with 10% discordance, and 0.16 for d = 2 points with 5% discordance. Non-significant results on 120 flights are therefore expected even if real differences exist. Report them as "inconclusive", not "no difference".
- **Unpaired comparison** (two separate sets of flights at about 85% accuracy) would need about 800 flights per arm for 5 points and about 5,000 for 2 points (computed, standard two-proportion formula). Always evaluate variants on the same flights and use paired tests.
- **95% CI half-width for a single accuracy on 120 flights (computed):** ±7.7 points at 75% accuracy and ±6.4 points at 85%. This matches the project's ±6 estimate.
- **Cost differences:** the per-flight cost difference d_i = cost_A(i) − cost_B(i) is a paired series.
  - Use a paired bootstrap (resample flights, or resample whole days/airport-days as blocks, because flights on the same storm day are correlated) to get a CI for the mean of d_i.
  - The DM/HLN test is the analytic analogue for score or cost loss series.
  - Report the CI, not just the p-value.
- **Cheaply increasing effective test size:**
  - (i) Generate many more test flights from more winters (Q1). Scenario generation is cheap relative to data.
  - (ii) Evaluate on all hours or decision points, not only 120 flights, with block bootstrap by day to respect dependence.
  - (iii) Use continuous proper scores (Brier/log-loss of the weather model, expected cost) which have more power than 0/1 accuracy.
- **Time-series CV protocol for tuning thresholds/hyperparameters:**
  - Use contiguous blocks (e.g., by week, or by storm episode) within the training period.
  - Purge at least the decision horizon (hours of look-ahead used to label WAIT vs REROUTE) on both sides of each validation block, and add an embargo of about one weather-spell length (e.g., 12–24 h) after it.
  - Never let consecutive hours of the same spell straddle train and validation.
- **Multiple comparisons / forking paths:**
  - Pre-declare one primary comparison (e.g., full agent vs best baseline on expected cost).
  - Apply Holm (family-wise) or Benjamini–Hochberg (FDR) correction to the secondary variants. These are standard methods; no source was retrieved here.
  - Keep a log of every test-set evaluation.
  - If the test set has been consulted repeatedly during development, state this, and re-test on a fresh, untouched season (e.g., winter 2026/27 or an older held-out winter). Thresholdout is the principled alternative but is probably over-engineering for a student project.

### Gaps
- The original Diebold & Mariano (1995, *Journal of Business & Economic Statistics* 13:253–263) text was not retrieved. The citation details come from my knowledge, and the test is described here via the HLN sources.
- No source was retrieved for Holm (1979) or Benjamini–Hochberg (1995).
- No source gives empirically recommended purge/embargo sizes for hourly weather data. The 12–24 h suggestion is an inference from spell lengths.
- No power analysis for paired cost differences was found. It requires the empirical SD of d_i, which the project can estimate from its own 120 flights (n ≈ (z_{α/2}+z_β)²·SD²/Δ²).

## Q6. Forecast verification standards to present (categorical and probabilistic)

### Takeaway
A credible student report should show, for each weather category or rare event:
- the 2×2 contingency table with POD, false-alarm rate/POFD and frequency bias;
- the Peirce (Hanssen–Kuipers) skill score and the Heidke skill score;
- for rare events, SEDI;
- for probabilities, Brier score and Brier skill score against both climatology and persistence references, plus a reliability diagram, ROC/AUC, and bootstrap confidence intervals on every score.

### Cited Findings
- **Peirce skill score (Hanssen–Kuipers, true skill statistic):** HK = POD − POFD = hits/(hits+misses) − false alarms/(false alarms+correct negatives). Range −1 to 1, with 0 meaning no skill. It does not depend on climatological event frequency, but "for rare events HK is unduly weighted toward the first term". — [JWGFVR verification FAQ](https://jwgfvr.github.io/forecastverification)
- **Heidke skill score (Cohen's κ):** "the fraction of correct forecasts after eliminating those forecasts which would be correct due purely to random chance". Range −∞ to 1. The multi-category version "requires a large sample size". — [JWGFVR](https://jwgfvr.github.io/forecastverification)
- **Equitable threat score (Gilbert skill score):** range −1/3 to 1. It adjusts the threat score for chance hits and does not distinguish misses from false alarms. — [JWGFVR](https://jwgfvr.github.io/forecastverification)
- **Frequency bias:** (hits + false alarms)/(hits + misses). A value of 1 is unbiased; below 1 is underforecasting and above 1 is overforecasting. — [JWGFVR](https://jwgfvr.github.io/forecastverification)
- **Brier score and Brier skill score:**
  - BS decomposes into reliability, resolution and uncertainty.
  - BSS = 1 − BS/BS_ref, usually with climatology as the reference.
  - BSS is "not strictly proper" and "unstable when applied to small data sets".
  - Sources: [JWGFVR](https://jwgfvr.github.io/forecastverification); [CAWCR mirror of the same FAQ](https://cawcr.gov.au/projects/verification/verif.html)
- **Reliability diagram and ROC:**
  - Reliability diagram: proximity to the diagonal indicates reliability, and its bin-count histogram shows sharpness.
  - ROC (POD vs false-alarm rate over thresholds): measures discrimination, with AUC 0.5 meaning no skill. It "is not sensitive to bias", so it says nothing about reliability.
  - The two are good partners.
  - Source: [JWGFVR](https://jwgfvr.github.io/forecastverification)
- **Reference forecasts:** skill is measured against an unskilled reference: random chance, persistence or climatology. "Random chance is usually not the best forecast to compare to." Skill scores "can be unstable for small sample sizes". — [JWGFVR](https://jwgfvr.github.io/forecastverification); [NOAA CPC verification tutorial](https://cpc.ncep.noaa.gov/products/verification/summary/index.php?page=tutorial)
- **Rare events (EDS, EDI, SEDI):** EDI and SEDI are independent of the base rate. SEDI "approaches 1 only as the forecast approaches perfection", while EDS and EDI can be optimised by biased forecasts. EDS should be shown with frequency bias. — [JWGFVR](https://jwgfvr.github.io/forecastverification)
- **Uncertainty on scores:** "It is always a good idea to put some error bounds on the verification results themselves", especially "for rare events where the sample size is typically small". Use analytic or bootstrap CIs, and when stratifying, "be sure that the subsets contain enough samples". — [JWGFVR](https://jwgfvr.github.io/forecastverification)
- **Governance:** JWGFVR is a joint WWRP/WGNE working group that also advises the WMO Integrated Processing and Prediction System (WIPPS) verification standards. — [WMO JWGFVR page](https://wmo.int/node/37326)

### Inferences
- **For hourly weather-category forecasts, persistence is the critical baseline** ("same category as now"), because ceilings and visibility are highly autocorrelated. Climatology (airport-month category frequencies) is the second baseline. A model that beats climatology but not persistence at short lead times has no operational value. Report BSS_persistence and BSS_climatology separately by lead time.
- **Rare states (LIFR, FZRA):**
  - Prefer PSS and SEDI with frequency bias over raw accuracy and the plain Brier score.
  - Pool categories or airports for reliability diagrams (too few events per bin otherwise).
  - Block-bootstrap by day for CIs.
- **Decision-level evaluation:** also present the decision contingency table (REROUTE correct/incorrect vs WAIT correct/incorrect) with PSS/HSS. This connects weather verification to the WAIT/REROUTE value metric (expected cost), which is the "value" counterpart that verification literature distinguishes from "quality".

### Gaps
- Wilks, *Statistical Methods in the Atmospheric Sciences* (4th ed., 2019), was not retrieved. Its specific guidance (e.g., on Brier score decomposition variance and on multi-category Gerrity scores) is not cited here.
- The JWGFVR page's bootstrap/CI section was only partially read (the page is truncated after about 100k characters).
