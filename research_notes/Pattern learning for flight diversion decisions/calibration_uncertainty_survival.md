# Calibration, Uncertainty Quantification and Survival Modelling for a Small-Data Hold-vs-Divert Agent

Context for the reader: the agent's P(land at destination if it holds now) has AUC 0.66 but log-loss 1.02 on 100 hard training decisions (base rate 35%). A constant 35% gets 0.647, and leave-one-out (LOO) logistic recalibration gets 0.638. The agent also shows "holding optimism". The training data is about 300 decision scenarios and the test set is 120 flights. The weather record is about 52k METARs over one winter.

Sanity check of the baseline (my arithmetic, not from a source): the climatology log-loss is -(0.35 ln 0.35 + 0.65 ln 0.65) = 0.367 + 0.280 = 0.647. This matches the reported figure. A log-loss of 1.02 can only come from some predictions very close to 0 or 1 that turned out wrong. A single outcome predicted at p = 0.99 against costs ln(100) = 4.6 nats on that case.

---

## 1. Post-hoc calibration methods and small samples (Platt, isotonic, beta, histogram binning, temperature scaling; multiclass and multi-step)

### Takeaway
With 100–300 labelled examples, use a parametric calibrator with few parameters: Platt/logistic (2 parameters), temperature (1) or beta calibration (3). Fit it in logit space with cross-validation, and possibly shrink it toward the identity map. Isotonic regression and histogram binning overfit below roughly 1,000 calibration points. Venn-Abers is the main non-parametric option that degrades gracefully at small n, because it reports its own uncertainty as an interval. For multi-class or multi-step probabilities, recalibrate only the few probabilities that actually drive the decision, or use decision calibration (Section 7).

### Cited Findings
- Niculescu-Mizil & Caruana (ICML 2005), "Predicting Good Probabilities with Supervised Learning", is the reference comparison of Platt scaling and isotonic regression across learning algorithms. The scikit-learn docs summarise it this way: isotonic calibration "is more prone to overfitting, especially on small datasets", and it performs as well as or better than sigmoid (Platt) calibration only "when there is enough data (greater than ~1000 samples)" — [scikit-learn 1.0 calibration docs](https://scikit-learn.org/1.0/modules/calibration.html)
- scikit-learn gives this practical rule: sigmoid calibration is preferable when the calibration curve is sigmoid-shaped and calibration data is limited, while isotonic suits non-sigmoid curves when data is plentiful — [scikit-learn 0.21 docs](https://scikit-learn.org/0.21/modules/calibration.html)
- Calibration must be done on data not used to fit the model — [scikit-learn 0.19 docs](https://scikit-learn.org/0.19/modules/calibration.html)
- Alasalmi et al. (ACM TKDD 2020), "Better Classifier Calibration for Small Datasets": a held-out calibration set must be large enough to avoid overfitting, which makes traditional calibrators hard to use on small datasets — [academia.edu copy](https://www.academia.edu/110268651/Better_Classifier_Calibration_for_Small_Datasets); [Crossref 10.1145/3385656](https://api.crossref.org/works/10.1145%2F3385656)
- Beta calibration, Kull, Silva Filho & Flach (AISTATS 2017, PMLR 54:623–631), is a three-parameter family of maps derived from beta-distributed class-conditional scores. It nests the logistic (Platt) map and can also represent the identity and inverse-sigmoid shapes that Platt cannot. It outperformed logistic calibration for Naive Bayes and AdaBoost — [PMLR](https://proceedings.mlr.press/v54/kull17a.html). An extended version is "Beyond sigmoids" (Electron. J. Statist. 2017) — [Project Euclid](https://projecteuclid.org/euclid.ejs/1513306867). It is implemented in the `betacal` R package (a Python `betacal` package also exists) — [CRAN refman](https://packages.oit.ncsu.edu/cran/web/packages/betacal/refman/betacal.html)
  - In practice beta calibration is a logistic regression on the two features [ln p, −ln(1−p)] with an intercept, so it fits in numpy or scikit-learn with no special library.
- Temperature scaling, Guo, Pleiss, Sun & Weinberger (ICML 2017), "On Calibration of Modern Neural Networks", is a single-parameter post-hoc method that divides logits by a learned T. They found it the most effective of the simple methods for modern deep nets — [PMLR v70](https://proceedings.mlr.press/v70/guo17a.html); [arXiv 1706.04599](https://arxiv.org/abs/1706.04599)
- Venn-Abers predictors (Vovk & Petej, 2012/2014) are a modification of the Zadrozny–Elkan isotonic method. Because they are a special case of Venn prediction, they carry a validity (calibration) guarantee. They output a probability interval [p0, p1] whose width shrinks as the calibration set grows, and the interval is wide when calibration data is scarce. On 9 UCI datasets and 6 classifiers they "work better than the original Zadrozny–Elkan method" — [arXiv 1211.0025](https://arxiv.org/pdf/1211.0025)
- Vovk, Petej & Fedorova (NeurIPS 2015) introduced inductive and cross Venn-Abers predictors (IVAP/CVAP). Merging the interval into one probability gives up strict calibration, but in the authors' experiments CVAPs were "consistently more accurate" than Platt scaling and isotonic regression. The same paper repeats that isotonic regression overfits more than Platt scaling when data is scarce — [NeurIPS 2015 paper](https://proceedings.nips.cc/paper_files/paper/2015/file/a9a1d5317a33ae8cef33961c34144f84-Paper.pdf); [arXiv 1511.00213](https://arxiv.org/pdf/1511.00213)
- A 2024 paper also notes that with small samples standard isotonic calibration can overfit, giving poorly calibrated point predictions — [Self-Calibrating Conformal Prediction, arXiv 2402.07307](https://arxiv.org/pdf/2402.07307)
- Multi-class calibration: Zhao et al. (NeurIPS 2021) argue that full distribution calibration of multi-class predictors is infeasible to achieve or verify in general. They show that calibrating only what a decision maker with a bounded number of actions can distinguish ("decision calibration") is feasible — [NeurIPS 2021](https://proceedings.neurips.cc/paper/2021/hash/bbc92a647199b832ec90d7cf57074e9e-Abstract.html)
- Probability calibration trees (2018) fit different calibration maps in different regions of the input space. They typically outperform Platt scaling and isotonic regression when calibrating Naive Bayes — [arXiv 1808.00111](https://arxiv.org/pdf/1808.00111). Note that this method needs more data than a single global map.

### Inferences
- **Parameter count is what matters at n of about 100–300.** Platt has 2 parameters (slope a and intercept b on logit p), beta has 3, and temperature has 1. Isotonic, histogram binning with 10 bins, and calibration trees effectively have 10 or more. With about 35 positives among 100 hard decisions, even 3 parameters is moderate. The agent's LOO logistic result (0.638) is consistent with this: it is a 2-parameter Platt map.
- **Temperature scaling alone is probably wrong here.** It fixes the intercept at 0, so it can only shrink logits toward p = 0.5, not toward the 35% base rate. The agent's problem looks like overconfidence plus a level bias (holding optimism means P(land) is too high on average), so the intercept matters. Fit Platt as logit(p') = a·logit(p) + b, with p clipped to [ε, 1−ε] (for example ε = 0.01) before taking the logit. Expect a fitted slope a well below 1, which is the overconfidence signature.
- **Regularise the calibrator itself.** Put a weak Gaussian prior (L2 penalty) on (a, b) centred on a sensible default, not on (1, 0). One option is the map that returns climatology. Another is a slope of about 0.5 with the intercept chosen to match the 35% mean. Choose the penalty strength by LOO or 10-fold cross-validation on log-loss. This is the same idea as the logistic-recalibration shrinkage used in clinical prediction, applied here by analogy.
- **Use the ~300 training scenarios for calibration, not only the 100 hard ones.** Fit on all 300 with nested cross-validation, then report hard-case performance separately. If the hard subset is miscalibrated differently from the rest, add a single "hard" indicator to the calibrator (3 parameters), which is a Mondrian-style split.
- **Multi-step (sequential) probabilities.** Expectimax chains per-step probabilities: P(clear in each 15-min step) × P(no missed approach) and so on. If each step is overconfident, the errors compound. Two cheap fixes:
  1. Calibrate the end-to-end quantity the decision uses, P(land before fuel runs out | hold now), and back out a per-step adjustment.
  2. Apply one shared temper or slope parameter to every transition probability, and fit it by maximising the likelihood of the observed decision outcomes.
  Option 2 has one parameter and keeps the dynamic model's internal consistency.
- Venn-Abers is attractive for a course project because the interval width [p0, p1] is itself a useful uncertainty signal for the decision layer, for example "if the interval straddles the decision threshold, choose the risk-averse action". It is computable in numpy with two isotonic fits per test point.

### Gaps
- I could not extract the primary Niculescu-Mizil & Caruana (2005) text: the PDF did not decode. The "~1000 samples" threshold is cited from scikit-learn's summary of that paper, not verified against the original. My recollection is that the paper varied calibration-set size from about 32 to about 8,192 and found Platt better at small sizes, but treat that as unverified.
- I found no published head-to-head of Platt vs beta vs Venn-Abers specifically at n = 100–300 for binary weather or event probabilities. The evidence is general-ML benchmarks, mostly from the methods' own authors.

---

## 2. Why HMM / Bayesian-network outputs are overconfident, and remedies (tempering, evidence weighting)

### Takeaway
The best-documented mechanism is double counting of correlated evidence under conditional-independence assumptions. In Naive Bayes, posteriors drift exponentially toward 0 or 1 as redundant features are added. An HMM that treats autocorrelated METARs (and a TAF that already summarises the same information) as independent emissions given the hidden state suffers the same effect. Remedies, from cheapest to most principled:
1. Post-hoc Platt or beta recalibration (Section 1).
2. A power or tempered likelihood (emission^η, η < 1), with η chosen by held-out log-loss or by SafeBayes-style sequential prediction.
3. Fewer or decorrelated evidence nodes: use the TAF either as a prior or as an observation, not both.

### Cited Findings
- Bennett (CMU-CS-00-155, 2000): Naive Bayes posteriors move toward 0 or 1 exponentially with document length. This is attributed to the independence assumption, because new words do not always bring new information — [Microsoft Research page](https://www.microsoft.com/en-us/research/?p=354140)
- scikit-learn's calibration example: uncalibrated GaussianNB is poorly calibrated because redundant features violate the independence assumption. This produces an overconfident classifier with a transposed-sigmoid reliability curve, which isotonic or sigmoid calibration corrects — [scikit-learn calibration curve example](https://scikit-learn.org/stable/auto_examples/calibration/plot_calibration_curve.html)
- Power posteriors raise the likelihood to a power η (the "learning rate" or temperature). They are also called fractional or α-posteriors (Grünwald & van Ommen 2017; Holmes & Walker 2017). Their purpose is robustness when the model is misspecified: with η < 1, uncertainty is no longer driven by an overconfident likelihood — [McLatchie et al., arXiv 2408.08806](https://pdf.arxiv.org/pdf/2408.08806)
- Grünwald & van Ommen (Bayesian Analysis 2017) showed that standard Bayesian ridge regression, model selection and model averaging can severely overfit small-sample data under misspecification. Their SafeBayes method learns η from the data by a sequential-prediction criterion. It was competitive with standard Bayes when the model was correct and "very significantly" better under misspecification — [arXiv 1412.3730](https://www.arxiv.org/pdf/1412.3730)
- Caveats: de Heide et al. found that under a modified example the standard η = 1 Bayesian lasso fails too, and argued that a single temperature cannot be read as simply fixing a wrong likelihood — [Safe-Bayesian GLR, arXiv 1910.09227](https://arxiv.org/pdf/1910.09227)

### Inferences (mapping to the agent)
- **Likely sources of overconfidence in this agent:**
  1. Hourly and special METARs are strongly autocorrelated, so an HMM that conditions on each one as independent evidence given the state over-updates.
  2. Sharp emission models: if P(observed category | hidden category) is close to the identity, the filtered state distribution collapses to a near point mass.
  3. Combining an HMM forecast with a TAF and a separately conditioned BN can count the same synoptic signal two or three times.
  4. Semi-Markov age-bucket hazards estimated from few long spells (the "≥4h" bucket) are noisy but are used as if exact. That is parameter uncertainty that a plug-in estimate ignores.
- **Tempering recipe (numpy, one parameter).** In the forward filter, replace the emission term b_j(o_t) with b_j(o_t)^η and renormalise. Optionally also flatten the transition matrix toward its stationary distribution, A' = (1−λ)A + λ·1π^T. Grid-search η ∈ {0.2, …, 1} (and λ) to minimise log-loss of the downstream P(land) on training scenarios, using cross-validation. This is a "model-internal" calibration. Unlike post-hoc Platt, it propagates consistently into every expectimax node.
- **Bayesian smoothing of hazard counts.** For each age bucket, use a Beta(α, β) posterior on the per-15-min clearing probability instead of the maximum-likelihood ratio. Predictive probabilities then integrate over parameter uncertainty. This matters most for the sparse ≥4h bucket.
- **Evidence weighting for the TAF.** Enter the TAF as a single log-odds term with a learned weight w (logistic stacking, Section 3), not as a fully trusted BN node. w < 1 corresponds to tempering that one source.
- Power posteriors in the literature concern parameter posteriors. Applying η to state-filtering emissions is a direct analogue, but I found no paper that validates it specifically for HMM weather filtering. Treat it as an engineering heuristic and evaluate it empirically.

### Gaps
- No source found that quantifies HMM state-posterior overconfidence from autocorrelated emissions in meteorological applications. The mechanism is inferred from the Naive Bayes and power-posterior literature.
- No source found on calibrating Bayesian-network outputs for P(missed approach) specifically.

---

## 3. Combining probability sources (EMOS/NGR, BMA, linear and log pools, stacking)

### Takeaway
A plain weighted average (linear pool) of calibrated forecasts is provably uncalibrated: it is under-dispersed in its confidence and lacks sharpness, so it must be recalibrated. For binary events with 2–3 sources and about 300 labels, the practical equivalent of EMOS is logistic stacking, a generalised logarithmic pool:

logit p = b0 + Σ_k b_k · logit p_k

This uses only K+1 parameters. The beta-transformed linear pool (Ranjan & Gneiting 2010) is the principled alternative if a linear mixture is preferred.

### Cited Findings
- Ranjan & Gneiting (JRSS-B 2010, 72(1):71–91), "Combining probability forecasts": "any non-trivial weighted average of two or more distinct, calibrated probability forecasts is necessarily uncalibrated and lacks sharpness". They propose the beta-transformed linear pool (BLP), a beta CDF applied to the linear pool, fitted by maximum likelihood. The case study combined statistical and NWS probability-of-precipitation forecasts — [RePEc abstract](https://econpapers.repec.org/RePEc:bla:jorssb:v:72:y:2010:i:1:p:71-91)
- Gneiting & Ranjan (Electron. J. Statist. 2013), "Combining predictive distributions", note that the traditional linear pool is the special case α = β = 1 of the beta-transformed pool — [Project Euclid PDF](https://projecteuclid.org/journals/electronic-journal-of-statistics/volume-7/issue-none/Combining-predictive-distributions/10.1214/13-EJS823.pdf); [arXiv 1106.1638](https://arxiv.org/pdf/1106.1638)
- Wang et al., "Forecast combinations: an over 50-year review" (2022), list maximum likelihood as the usual estimation route for BLP weights and beta parameters — [arXiv 2205.04216](https://arxiv.org/pdf/2205.04216)
- EMOS, Gneiting, Raftery, Westveld & Goldman (Monthly Weather Review 2005, 133:1098–1118), "Calibrated probabilistic forecasting using ensemble model output statistics and minimum CRPS estimation", fits a Gaussian predictive distribution whose mean and variance are linear in ensemble members and ensemble spread. The coefficients are chosen to minimise CRPS over a rolling training window — [UW PDF](https://sites.stat.washington.edu/raftery/Research/PDF/gneiting2005.pdf)
- Later EMOS studies commonly use rolling training periods of the previous few weeks. For example, a temperature study used the past 45 days and cited Gneiting et al. (2005) as supporting that window length (a secondhand attribution) — [Seamless multi-model postprocessing, arXiv 2008.07857](https://arxiv.org/pdf/2008.07857)

### Inferences
- **The agent's three sources:** the HMM forecast p_H, a TAF-derived probability p_T (for example from the TAF category or PROB30/TEMPO groups), and the external model p_X. Fit logit p = b0 + b_H·logit p_H + b_T·logit p_T (+ b_X·logit p_X) by L2-penalised logistic regression on the ~300 training scenarios. Fitted weights summing to well below 1 is a direct diagnostic of double counting or overconfidence. This is a logarithmic opinion pool with learned, unconstrained weights plus a bias term, and it doubles as the recalibration step.
- If the HMM already conditions on the TAF, stacking will tend to give the TAF term a small or zero weight. That is the data-driven answer to the double-counting question.
- EMOS/NGR in the strict sense applies to continuous variables (for example a forecast ceiling or visibility distribution, from which P(above minima) is derived). It needs an ensemble spread input, which the agent does not have. Logistic stacking is the binary analogue.
- Full Bayesian model averaging (Raftery et al. 2005, not fetched in this session) needs per-model predictive densities and EM fitting. It is feasible, but it adds little over stacking with 2–3 sources and about 300 labels.

### Gaps
- No direct source found on combining TAF probabilities with statistical nowcasts for terminal ceiling or visibility. The PoP case study in Ranjan & Gneiting (2010) is the closest analogue.
- I did not verify the exact training-window length used in Gneiting et al. (2005).

---

## 4. Conformal prediction: what it offers a cost-based decision maker

### Takeaway
Split (inductive) conformal prediction gives a finite-sample, distribution-free guarantee: P(true label ∈ prediction set) ≥ 1 − α, assuming only exchangeability. It is valid even at n of about 100 (the quantile index is ⌈(n+1)(1−α)⌉/n). For a binary hold-or-divert decision, though, the output is a set ({land}, {no-land}, or {both}), not a calibrated probability. A set-valued answer does not by itself minimise expected cost.

Conformal methods therefore add value here in three ways: as an abstention or "both possible, so take the risk-averse action" rule; as class-conditional (Mondrian) coverage for the rare costly class; and through Venn-Abers, its probabilistic sibling. Time-series dependence breaks exchangeability, which matters for spells within one winter.

### Cited Findings
- Angelopoulos & Bates, "A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification" (arXiv 2107.07511, 2021; Foundations and Trends in ML 2023), give the guarantee as marginal coverage, P(Y_test ∈ C(X_test)) ≥ 1 − α, for i.i.d. or exchangeable calibration and test points (their Theorem D.1). Their reference code uses q_level = ceil((n+1)(1−α))/n with the "higher" empirical quantile. The matching upper bound holds only when scores are continuous (no ties) — [arXiv 2107.07511](https://arxiv.org/abs/2107.07511v6); [PDF](https://people.eecs.berkeley.edu/~angelopoulos/publications/downloads/gentle_intro_conformal_dfuq.pdf)
- If α < 1/(n+1), then q̂ = ∞ and the prediction set is the whole label space, so coverage holds trivially. The guarantee only has content when α ≥ 1/(n+1) — [arXiv 2107.07511](https://arxiv.org/html/2107.07511v6)
- Venn-Abers predictors are the conformal-family method that outputs calibrated probabilities, as an interval, instead of sets — [arXiv 1211.0025](https://arxiv.org/pdf/1211.0025)

### Inferences
- **Small-sample arithmetic (computed from the formula above).** With n = 100 calibration points and α = 0.1, the threshold is the ⌈101 × 0.9⌉ = 91st smallest score. Coverage is guaranteed only on average over calibration draws. With n of about 100, realised coverage on a given calibration set varies by several percentage points.
- **Mondrian (class-conditional) conformal** splits calibration by true label: about 35 "landed" and about 65 "not landed" among the hard cases. It then guarantees coverage within each class. With about 35 points in a class, α below about 0.03 is not achievable.
- **Decision use.** If the set is {no-land} only, divert. If it is {land} only, hold. If it is {land, no-land}, the agent is uncertain, so apply the risk-averse default (divert) or fall back to expected-utility maximisation with calibrated probabilities. This is a selective-prediction rule. It does not optimise the asymmetric cost of an unnecessary divert versus a fuel-critical hold. Calibrated probabilities plugged into expected utility are the more direct tool for the stated objective.
- **Exchangeability.** Decision scenarios drawn from the same storm are correlated, and the Nov–Jan versus Feb–Mar split is a distribution shift. Weighted or adaptive conformal methods (for example Gibbs & Candès 2021 adaptive conformal inference) address this, but I did not verify them in this session.
- **Conformal survival.** There is a line of work on conformalised survival analysis (lower predictive bounds on time-to-event under censoring; for example Candès, Lei & Ren 2023). A lower bound on "time until destination becomes landable" is directly decision-relevant: if a 90% lower bound exceeds the remaining holding fuel, divert now. This was not verified in this session.

### Gaps
- No source found that evaluates conformal prediction for downstream decision cost in aviation or weather. Literature on "conformal decision theory" or risk control exists (for example conformal risk control, Angelopoulos et al.), but I did not fetch it in this session.

---

## 5. Proper scoring rules and evaluation with small samples

### Takeaway
Report log-loss and Brier score together with the Murphy decomposition (reliability, resolution, uncertainty). With n = 100–120, binned reliability diagrams are unstable. Use CORP (isotonic/PAV-based) reliability diagrams with consistency bands, or binned diagrams with Bröcker–Smith consistency bars. Compare methods with paired tests, such as a paired bootstrap of per-case score differences on the same flights, rather than with separate confidence intervals.

### Cited Findings
- Gneiting & Raftery (JASA 2007), "Strictly proper scoring rules, prediction, and estimation", is the standard reference on proper scoring rules (log score, Brier/quadratic, CRPS). It is not fetched here but is cited throughout the post-processing literature, for example in the EMOS paper — [Gneiting et al. 2005 PDF](https://sites.stat.washington.edu/raftery/Research/PDF/gneiting2005.pdf)
- Dimitriadis, Gneiting & Jordan (PNAS 2021, 118:e2016191118), "Stable reliability diagrams for probabilistic classifiers", introduce the CORP approach (Consistent, Optimally binned, Reproducible, PAV-based). It uses isotonic regression to produce reliability diagrams without ad hoc binning choices, plus 90% consistency bands obtained by resampling or asymptotic theory. It also gives a CORP score decomposition into miscalibration (MCB), discrimination (DSC) and uncertainty (UNC). It is implemented in the R package `reliabilitydiag` — [PMC full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC7923594); [arXiv 2008.03033](https://arxiv.org/pdf/2008.03033); [reliabilitydiag manual](https://erised.las.iastate.edu/CRAN/web/packages/reliabilitydiag/reliabilitydiag.pdf)
- Bröcker & Smith (Weather and Forecasting 2007), "Increasing the reliability of reliability diagrams", add consistency bars: the range of observed frequencies expected in each bin if the forecast were perfectly reliable, obtained by resampling. This shows whether a deviation from the diagonal is significant at the given sample size — [LSE PDF](https://www.lse.ac.uk/CATS/Assets/PDFs/Publications/Papers/2007/73-IncreasingReliabilityDiagrams-2006-Brocker-Smith.pdf). The method is implemented in the R package `SpecsVerification` — [ReliabilityDiagram docs](https://search.r-project.org/CRAN/refmans/SpecsVerification/html/ReliabilityDiagram.html)

### Inferences (with computed numbers for this dataset)
- **AUC uncertainty.** I computed the Hanley–McNeil (1982) standard-error formula for AUC = 0.66 with 35 positives and 65 negatives: SE ≈ 0.059, so the approximate 95% CI is 0.54–0.78. Discrimination is real but weak. With the 120-flight test set, a test AUC anywhere from about 0.55 to 0.75 would be consistent with the training figure.
- **Log-loss differences.** 0.638 (LOO Platt) versus 0.647 (climatology) is a difference of 0.009 nats. With n = 100, the standard error of a mean per-case log-loss difference is typically a few hundredths, so this gap is very likely not significant. The robust conclusion is that the raw model is far worse than climatology (1.02 versus 0.647), and recalibration removes that damage. It does not yet show skill beyond climatology. Report the Brier skill score and log-score skill against climatology with paired bootstrap CIs: resample scenarios, preferably whole storm episodes as a block bootstrap, because decisions within one storm are correlated.
- **Decomposition with tiny n.** The binned Murphy decomposition, Brier = REL − RES + UNC, is biased at small n (both REL and RES are inflated by within-bin noise). The CORP MCB/DSC/UNC decomposition avoids choosing bins and suits n of about 100.
- **Practical numpy plan.**
  1. Log-loss with predictions clipped at [0.01, 0.99].
  2. Brier score.
  3. CORP-style reliability: PAV via `sklearn.isotonic.IsotonicRegression`, with the MCB term computed as score(original) − score(PAV-recalibrated).
  4. Paired block-bootstrap CIs (2,000 resamples) on per-case score differences.
  5. Decision-cost metric (Section 7).
- **Pre-registration.** Fix the calibrator family and hyperparameters on Nov–Jan before looking at the Feb–Mar test flights. Otherwise 120 test cases will be overfit through model selection.

### Gaps
- The exact width of CORP bands at n = 100 was not extracted from the paper.
- No small-sample-specific guidance on log-loss significance tests (for example Diebold–Mariano with n of about 100) was retrieved this session.

---

## 6. Survival / time-to-event models for "time until the destination becomes landable" and "time until freezing precipitation ends"

### Takeaway
Treat weather-spell duration as time-to-event data with right censoring, and model the hazard of clearing per 15-minute interval with a discrete-time logistic hazard model (Singer & Willett 1993). This is ordinary logistic regression on a "spell-interval" long table. It handles censoring naturally and accepts covariates (spell age, category, time of day, TAF improvement flag, trend in ceiling or visibility). It also generalises the agent's existing age-bucket semi-Markov hazard.

Crucially, it is trained on every bad-weather spell in the ~52k METARs (thousands of intervals), not on the ~300 decision scenarios. That bypasses the small-label problem. Kaplan–Meier is the non-parametric baseline. Cox regression and random survival forests are feasible, but they offer little over discrete-time logistic hazard at this data size.

The survival curve feeds hold-or-divert directly through the conditional probability of clearing within the remaining fuel:

P(clear within F | lasted a) = 1 − S(a+F)/S(a)

### Cited Findings
- Singer & Willett (J. Educational and Behavioral Statistics 1993, 18(2):155–195), "It's about time: using discrete-time survival analysis to study duration and the timing of events", derive maximum likelihood estimators for discrete-time hazard models and show they can be fitted with standard logistic regression on person-period data. Their application covered 3,941 special educators — [RePEc/IDEAS](https://ideas.repec.org/a/sae/jedbes/v18y1993i2p155-195.html)
- The discrete-time hazard is P(event in interval j | no event before j). The data are reshaped into person-period (long) format with an event indicator per period. The model is a binomial logistic regression with period dummies (or a smooth function of time) plus covariates — [UCLA OARC ALDA ch. 11 examples](https://stats.oarc.ucla.edu/r/examples/alda/r-applied-longitudinal-data-analysis-ch-11); [Portland State handout](https://web.pdx.edu/~newsomj/cdaclass/ho_survival.pdf)
- Random survival forests, Ishwaran, Kogalur, Blackstone & Lauer (Annals of Applied Statistics 2008, 2(3):841–860), extend random forests to right-censored data. They introduce new survival splitting rules, a missing-data imputation algorithm, and "ensemble mortality" as a predicted outcome — [Project Euclid](https://www.projecteuclid.org/euclid.aoas/1223908043); [arXiv 0811.1645](https://arxiv.org/pdf/0811.1645). A Python implementation exists in scikit-survival (`RandomSurvivalForest`) — [scikit-survival docs](https://scikit-survival.readthedocs.io/en/v0.17.2/api/generated/sksurv.ensemble.RandomSurvivalForest.html)
- **Evidence on weather durations.** I found no paper applying formal survival or hazard modelling (Kaplan–Meier, Cox, discrete-time hazard) to airport fog or low-ceiling dissipation. The closest operational work is descriptive or statistical:
  - Lussier (2004, AFIT thesis): a statistically based forecasting tool for fog and low-stratus dissipation times at Dover, McGuire and Andrews AFB, producing probability forecasts — [CORE PDF](https://core.ac.uk/download/354268587.pdf)
  - Wilson (2000, MIT Lincoln Laboratory): forecast algorithms for marine-stratus onset and dissipation at San Francisco, where mistimed dissipation forecasts drive arrival delays — [MIT LL PDF](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/Wilson_2000_ARAM_MS-14107_WW-10148.pdf)
  - NASA KSC Applied Meteorology Unit: fog onset and dissipation climatology at Titusville, 1986–1990 — [AMU fog study](https://kscweather.ksc.nasa.gov/amu/files/final-reports/fog-study.pdf)

### Inferences (design for this agent)
- **Data construction.**
  1. From the ~52k METARs, extract every spell in which each destination is below landing minima, or every freezing-precipitation (FZRA/FZDZ/PL) spell.
  2. Discretise each spell into 15-minute intervals.
  3. For each interval, record the event indicator (spell ended in this interval, confirmed by k consecutive landable observations so that one-off SPECI blips do not count as clearing) and the covariates.
  4. Spells still running at the end of the record or at a data gap are right-censored. They contribute "no event" rows up to the censoring time and nothing afterward. This is exactly how discrete-time logistic hazard handles censoring, with no special code.
- **Model.**

  logit h(t | x) = α(age bucket or spline of spell age) + β·x

  where x includes airport (or region) random-effect-like dummies, hour of day (radiative fog clears after sunrise), category, ceiling and visibility trend over the last hour, wind, and a TAF "improvement expected" flag. This is the agent's existing age-bucket semi-Markov hazard plus covariates. With thousands of interval rows, about 10–20 coefficients is safe with an L2 penalty in scikit-learn `LogisticRegression`.
- **Baseline and diagnostic.** The Kaplan–Meier curve by category reveals duration dependence. A decreasing hazard (the longer a spell lasts, the less likely it is to end in the next 15 minutes) is plausible for synoptic IFR. If true, a model with too-coarse age buckets or a memoryless HMM will over-predict clearing for long spells. **This is a likely mechanical cause of "holding optimism"**: a Markov HMM assumes a constant hazard and so overstates clearing chances late in old spells. It is an inference to test, not a sourced finding.
- **Feeding the decision.** Let a be the current spell age and F the remaining holding endurance (for example in 15-minute steps). Then:

  P(land by hold) ≈ [1 − S(a+F | x)/S(a | x)] × P(approach succeeds | conditions at clearing)

  The optimal-stopping structure is: at each 15-minute step, hold if the expected utility of continuing (the hazard of clearing this step, plus the discounted value of continuing to hold) exceeds the utility of diverting now. Re-evaluate every step with the updated age. With a decreasing hazard, the continuation value falls over time, which gives a principled "give up holding" rule. Expectimax over 15-minute steps is exactly this backward induction, as long as the step-transition probabilities come from the age-dependent hazard h(a+k | x) and not from a constant HMM transition.
- **Cox and random survival forests.** Cox proportional hazards is continuous-time and needs `lifelines` or `scikit-survival`. With the discrete 15-minute decision grid, discrete-time logistic hazard is simpler and equivalent for this purpose. Random survival forests (or gradient-boosted survival) can capture interactions, but with one winter (perhaps a few hundred to a thousand qualifying spells across 12 airports) they risk overfitting, and their survival curves also need calibration checks. Use one only as a challenger model, evaluated by time-dependent Brier score or integrated Brier score against censoring-adjusted outcomes.
- **Uncertainty in S(t).** Use Greenwood-type or bootstrap bands for Kaplan–Meier. For the logistic hazard, bootstrap spells (not intervals) to obtain a distribution over P(clear within F). A risk-averse agent can use a lower quantile, or integrate over that distribution in the exponential utility, which penalises parameter uncertainty automatically.
- **Calibration of the survival model.** Check calibration at the decision horizon: predicted versus observed P(clear within 30, 60 or 90 min) on held-out February–March spells, using the same CORP machinery as Section 5. This calibration set is large (all spells), unlike the decision scenarios.

### Gaps
- No peer-reviewed study found applying Kaplan–Meier, Cox or discrete-time hazard models to fog, low-ceiling or freezing-precipitation duration at airports. The Lussier (2004) thesis method details were not read.
- Tutz & Schmid's discrete-time survival book (2016) did not surface in searches and is not verified.
- No sourced evidence on whether IFR spell hazards are decreasing in age in the US Northeast in winter. This should be checked empirically with Kaplan–Meier on the project's own data.

---

## 7. Effect of calibration on downstream decision cost (decision calibration)

### Takeaway
Calibration matters for decisions only where predictions cross the action threshold implied by the utilities. Zhao et al. (NeurIPS 2021) formalise this as "decision calibration": predicted and true outcome distributions should be indistinguishable to decision makers with a bounded number of actions. They show it is achievable and improves decisions in experiments.

For a binary hold-or-divert choice, a monotone recalibration leaves AUC unchanged. It changes decisions only by moving cases across the expected-utility threshold, so it is equivalent to choosing the threshold. In a multi-step expectimax, however, miscalibrated per-step probabilities distort the value of continuing to hold. Calibration therefore matters more there than in a one-shot threshold rule.

### Cited Findings
- Zhao, Kim, Sahoo, Ma & Ermon (NeurIPS 2021), "Calibrating Predictions to Decisions: A Novel Approach to Multi-Class Calibration":
  - A predictor is distribution calibrated if and only if it is decision calibrated with respect to all decision makers.
  - Under a mild restriction (decision makers with a bounded number of actions), decision calibration is feasible, unlike full distribution calibration.
  - They give an efficient recalibration algorithm, and decision calibration improved decision-making on skin-lesion and ImageNet classification — [NeurIPS proceedings](https://proceedings.neurips.cc/paper/2021/hash/bbc92a647199b832ec90d7cf57074e9e-Abstract.html); [arXiv 2107.05719](https://arxiv.org/abs/2107.05719v1); [paper PDF](https://papers.neurips.cc/paper_files/paper/2021/file/bbc92a647199b832ec90d7cf57074e9e-Paper.pdf)

### Inferences
- **One-shot view.** With a risk-averse exponential utility U(x) = −exp(−γx), holding is preferred when p·U(land after hold) + (1−p)·U(divert after holding) > U(divert now), which defines a threshold p*. Only predictions near p* matter. The overconfident model sends many cases to p ≈ 0.9+ or ≈ 0.05. Overconfidence above p* is the "holding optimism" failure. After Platt recalibration with slope a < 1, those cases are pulled toward 0.35, and many drop below p*, so the agent diverts earlier.
- **Measure decision cost directly.** For each training or test scenario, compute the realised cost (fuel, delay, divert penalty, safety penalty) of the action the agent takes under each probability model: raw, Platt, beta, tempered HMM, stacking, and survival-based. Report the mean cost difference with a paired block-bootstrap CI. Also report the regret relative to an oracle that knows the outcome, and the counts of "held, then diverted anyway" (holding optimism) and "diverted unnecessarily". These are the course-relevant metrics, and they connect calibration to expected utility.
- **Decision calibration in the binary case** reduces to requiring E[Y | p̂ ≥ p*] and E[Y | p̂ < p*] to match the mean predicted probabilities in those two groups. That is checkable with two numbers and about 100 cases, so it is far less data-hungry than full reliability. A cheap version of Zhao et al.'s idea is to fit the Platt intercept so that the mean predicted P(land) equals the observed rate among cases with p̂ ≥ p*.
- **Danger of tuning on cost.** Directly optimising the threshold or γ on 100–300 decisions is equivalent to fitting one parameter and is fine. Optimising many cost-related knobs on the same scenarios will overfit. Keep the separation: probabilities are learned from weather data and calibrated with few parameters, and utilities are fixed a priori.
- **Expected gains.** In the Zhao et al. experiments, improvements came from multi-class settings with many samples. I found no source quantifying cost reduction from recalibration at n of about 100 in a binary sequential decision problem. Any claim of a percentage cost reduction for this agent must come from the agent's own evaluation.

### Gaps
- I did not extract the specific numerical gains reported by Zhao et al. (2021). Only the qualitative result is cited.
- No source found that measures the effect of calibration on cost in aviation or weather hold-or-divert decisions.

---

## Recommended pipeline (synthesis of the above; all items are inferences)
1. **Survival model trained on all METAR spells.** Use a discrete-time logistic hazard with 15-minute intervals, spell age, hour of day, trend and a TAF flag, with censoring handled by construction. Use it to replace the constant-hazard HMM transitions in expectimax hold nodes, which targets holding optimism.
2. **Model-internal tempering.** Use a single η on HMM emissions (and possibly on TAF evidence), chosen by cross-validated log-loss.
3. **Logistic stacking** of HMM, TAF and external probabilities (3–4 parameters, L2 penalty), which doubles as recalibration. Use beta calibration if the reliability curve is not sigmoid-shaped.
4. **Optional Venn-Abers interval** as a "low-confidence, so default to divert" flag.
5. **Evaluation.** Log-loss and Brier with skill against climatology, a CORP reliability diagram and MCB/DSC decomposition, AUC with CI, and realised decision cost with paired block-bootstrap CIs. Fix every choice on Nov–Jan before scoring Feb–Mar.
