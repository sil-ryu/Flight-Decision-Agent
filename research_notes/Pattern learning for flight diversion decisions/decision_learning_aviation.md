# Decision learning from hindsight-costed historical data, and aviation hold-vs-divert decision support

Context recap (from the assignment, not from sources): the agent makes an APPROACH / HOLD / DIVERT decision every 15 min. Its parts are an HMM forecast, a Bayesian network, risk-averse expectimax and a rule book. There are about 300 training scenarios and 120 test scenarios. A hindsight oracle gives the realised cost of every open-loop plan. Results so far: 88.3% match with the hindsight-best first action, mean regret $1,448 per flight. The main error is "held below minimums, the weather did not clear, diverted anyway" (+$2.6k–13k). The reverse error also occurs: diverting when a 15–60 min hold would have landed (about $33k lost).

Research note: tool budget was about 20 calls. Several primary PDFs (arXiv 2604.20288, the Vilnius Transport paper, Google Patents) could not be fetched or decoded, so some numbers are second-hand from search-result abstracts. Those cases are flagged.

---

## Q1. Imitation learning from a hindsight or clairvoyant oracle (BC, DAgger, AggreVaTe, hindsight optimisation) and its pitfalls

### Takeaway
Imitating the hindsight-best action is the cheapest way to get a learned policy. However, this oracle is clairvoyant: it knows whether the weather will clear. A student that cannot see the future cannot reproduce its choices. Theory and experiments show such students converge to policies that "marginalise out" the privileged information. The better small-data variant regresses the oracle's cost-to-go for each action (AggreVaTe-style) rather than copying its argmax, and scores the agent against the best non-anticipative policy rather than per-scenario clairvoyance.

### Cited Findings
- **Hindsight optimisation, HOP (Yoon, Fern, Givan, Kambhampati, AAAI 2008, pp. 1010–1016).** HOP is an online method. It evaluates one-step-reachable states by sampling future outcomes, which produces several non-stationary deterministic planning problems that are then solved by search. The implementation is FF-Hindsight. It builds on FF-Replan (Yoon, Fern, Givan, ICAPS 2007), which solved a deterministic approximation of the MDP with the FF planner to pick each action. — [AAAI 2008 record](https://mlanthology.org/aaai/2008/yoon2008aaai-probabilistic); [FF-Replan ICAPS 2007 PDF](https://engineering.purdue.edu/~givan/papers/icaps07-ffreplan.pdf)
- A follow-up appeared: "Improving Determinization in Hindsight for On-line Probabilistic Planning" (Yoon, Ruml, Benton, Do, ICAPS 2010, pp. 209–216). — [ICAPS 2010](https://ojs.aaai.org/index.php/ICAPS/article/view/13413)
- **DAgger (Ross, Gordon, Bagnell, AISTATS 2011; arXiv 1010.0686/1011.0686).** It reduces imitation learning to no-regret online learning. It fixes the compounding error of behaviour cloning, which trains only on states the expert visits, by repeatedly collecting expert labels on states the learner itself visits. Demonstrated on a 3D car-racing game and Super Mario Bros. — [arXiv 1011.0686](https://ar5iv.labs.arxiv.org/html/1011.0686)
- **AggreVaTe (Ross and Bagnell, 2014, arXiv 1406.5979).** A simple extension of DAgger that "learns to choose actions to minimize the cost-to-go of the expert rather than the zero-one classification loss of mimicking its actions". — [arXiv 1406.5979](https://arxiv.org/pdf/1406.5979)
- **Deeply AggreVaTeD (Sun et al., ICML 2017).** A differentiable, policy-gradient version of AggreVaTe that uses recurrent policies to handle partial observability. — [arXiv 1703.01030](https://arxiv.org/pdf/1703.01030)
- **Clairvoyant oracles for partially observed decisions (Choudhury et al., "Adaptive Information Gathering via Imitation Learning", RSS 2017).** The learner imitates a clairvoyant oracle that sees the world map. The oracle is needed only at training time. The learner is a stationary policy trained with AggreVaTe, using a clairvoyant one-step-reward oracle or a clairvoyant reward-to-go oracle for hidden variables. — [arXiv 1705.07834](https://arxiv.org/pdf/1705.07834)
- **Pitfall: the imitation gap (Weihs, Jain et al., NeurIPS 2021, "Bridging the Imitation Gap by Adaptive Insubordination").** Imitating an expert that uses privileged information "results in a policy which marginalizes out the privileged information." The student can be sub-optimal, and even near-uniform, over many states. Their fix, ADVISOR, weights imitation and RL losses per state. It beat pure imitation, pure RL, and their sequential and parallel combinations. — [NeurIPS 2021 abstract](https://proceedings.neurips.cc/paper/2021/hash/9fc664916bce863561527f06a96f5ff3-Abstract.html); [arXiv 2007.12173](https://arxiv.org/abs/2007.12173)

### Inferences
- The project's "hindsight oracle" is the HOP or clairvoyant-oracle construct: it picks the best open-loop plan for one realised weather trajectory. Two consequences follow.
  1. **The oracle's expected cost is optimistically biased.** For any scenario, min over plans of realised cost is at most the realised cost of the best non-anticipative policy. Some regret ($1,448 per flight) can never be removed, and nobody can achieve 100% agreement.
  2. **"Held, didn't clear, diverted" is often not an error.** At decision time, scenarios where holding pays off look the same as scenarios where it does not. A clairvoyant label says DIVERT in the second group and HOLD in the first. A student that copies the labels learns roughly the base rate of clearing (the imitation gap above), which is what a calibrated expected-cost decision already does.
- **Recommended evaluation fix.** Report regret against the best policy from a fixed, non-clairvoyant class chosen in hindsight, as well as against the per-scenario oracle. Examples are "hold up to T min if P(clear) > c, else divert", tuned on train, or the agent with its best parameters. That gives a reachable target.
- **Recommended learning variant (AggreVaTe-lite, feasible with 300 scenarios on CPU).**
  1. At every 15-min decision state, compute from replay the cost-to-go of each first action followed by the best continuation. Better: follow it by the agent's own continuation policy, which makes the targets non-clairvoyant for later steps.
  2. Fit a small regulariser-heavy regressor per action (ridge or monotone GBM with fewer than 10 features) to these costs.
  3. Use it as a correction to expectimax values, or as a tie-breaker, rather than as a replacement.
  4. One or two DAgger iterations: roll out the corrected policy in replay, add the states it visits, and refit. This is cheap because the simulator is a replay.
- With about 300 flights and perhaps 3–10 decision points each, there are roughly 1–3k labelled states. They are heavily correlated within a flight and within a weather day. Cross-validation must be grouped by date or storm.

### Gaps
- I found no paper that quantifies how often hindsight-oracle imitation fails in an optimal-stopping or "wait for weather" problem specifically.
- HOP's known weakness is its optimistic value of information: it assumes the future becomes known, so it overvalues waiting and flexibility. I did not fetch the full text to quote this from Yoon et al. Treat it as well-known, but not verified here.

---

## Q2. Cost-sensitive classification, offline policy learning with full-information feedback, and CRM: sample efficiency with hundreds of examples

### Takeaway
Because replay gives the cost of every action, this is full-information cost-sensitive classification, not a bandit problem. Propensity-weighting machinery such as CRM and POEM is unnecessary, and so is its variance penalty. Cost-weighted classification or per-action cost regression with heavy regularisation is the sample-efficient route. Elkan's 2001 result implies the existing probabilistic model can be made cost-sensitive just by moving the decision threshold.

### Cited Findings
- **Elkan, "The Foundations of Cost-Sensitive Learning", IJCAI 2001 (pp. 973–977/978).** It covers optimal learning and decisions when error types carry different costs. It argues that rebalancing positive and negative training examples has little effect on classifiers from standard Bayesian and decision-tree learners. The cost-optimal decision should therefore come from thresholding calibrated probabilities. — [IJCAI 2001](https://ijcai.org/proceedings/2001/133)
- **Cost-sensitive multiclass reductions (Beygelzimer, Langford, Ravikumar, "Error-Correcting Tournaments", arXiv 0902.3176, 2009).** The filter tree uses O(log k) computation per example, and its multiclass regret is bounded by log k times the average binary regret. The paper notes that this simple reduction is inconsistent under noise. — [arXiv 0902.3176](https://ar5iv.labs.arxiv.org/html/0902.3176)
- **Counterfactual Risk Minimization (Swaminathan and Joachims, ICML 2015, PMLR 37:814–823; JMLR 16:1731–1755, 2015).** It handles logged bandit feedback, where only the chosen action's outcome is seen, with propensity scoring. It adds a generalisation bound that penalises the variance of the propensity-weighted risk estimate (the POEM algorithm). The authors report better robustness and generalisation than prior methods. — [JMLR 2015](https://jmlr.org/papers/v16/swaminathan15a.html); [arXiv 1502.02362](https://arxiv.org/abs/1502.02362)

### Inferences
- The setting is not partial-information. The replay oracle supplies the full cost vector (C_approach, C_hold, C_divert) for every state, so CRM's propensities and variance penalty solve a problem the project does not have. This is the project's main statistical advantage.
- **Most sample-efficient option.** Keep the agent's model-based structure and learn only a few scalars, such as the decision threshold on P(clear within k min) and the risk-aversion coefficient (Elkan-style thresholding). With 3 actions and about 300 scenarios, a direct cost-sensitive policy over 5–10 features is fittable. A 1–2 parameter threshold policy is fittable with much lower variance.
- **The cost asymmetry is large and already explains the error pattern.** From the assignment's numbers:
  - One extra 15-min hold costs about 15 × ($100 + $75) = $2,625.
  - Missing a clearing that would have avoided diversion costs about $35k plus the extra airborne and delay time ($33k observed).
  - A myopic one-step rule therefore holds whenever P(landing becomes possible in the next interval) ≳ 2,625 / 35,000 ≈ 7.5%. This is approximate; it ignores the second-diversion risk and fuel limits.
  - The observed "held but had to divert" errors ($2.6k–13k, i.e. 1–5 hold intervals) are what a correctly calibrated agent should produce in many scenarios. Reducing them would raise the frequency of the much costlier reverse error.
- **Evaluation metric.** Optimise and report mean regret in dollars, not top-1 agreement. The reflex rule shows why: it reaches 93.3% agreement but includes a $2M emergency. Cost-sensitive learning is the formal statement of that point.

### Gaps
- I did not find a published head-to-head of cost-sensitive learners on datasets of a few hundred examples with 3 actions.
- The doubly-robust offline policy evaluation literature (Dudík et al. 2011) was not fetched. It is not needed for full-information feedback.

---

## Q3. Decision-focused learning (SPO, task-based end-to-end) vs two-stage estimate-then-optimize: when it helps with small data

### Takeaway
Decision-focused training (SPO+, task-based learning) helps mainly when the predictive model is misspecified. When the model class contains the truth, two-stage estimate-then-optimize (ETO) is provably better asymptotically. For a small-data agent with a structured HMM and Bayesian network, the practical lesson is to keep ETO. At most, tune a few decision-relevant parameters, such as the forecast temper, against replayed cost.

### Cited Findings
- **Elmachtoub and Grigas, "Smart 'Predict, then Optimize'", Management Science 2022 (arXiv 1710.08005, 2017).** The SPO loss measures decision error, and SPO+ is a convex, statistically consistent surrogate. On shortest-path and portfolio experiments it gives significant gains over standard predict-then-optimize, "especially when the prediction model is misspecified". Linear models trained with SPO+ tended to beat random forests even when the ground truth was highly nonlinear. — [arXiv 1710.08005](https://arxiv.org/pdf/1710.08005v4); [Berkeley IEOR](https://ieor.berkeley.edu/publication/smart-predict-then-optimize-2/)
- **Elmachtoub, Lam, Zhang, Zhao, "Estimate-Then-Optimize versus Integrated-Estimation-Optimization: A Stochastic Dominance Perspective" (arXiv 2304.06833, 2023; revised 2025).** Integrated approaches beat ETO when the model is misspecified. When the model class is "rich enough to cover the ground truth", ETO stochastically dominates integrated estimation-optimisation in asymptotic optimality gap for nonlinear problems, including its mean, other moments and full distribution. The result extends to constrained and contextual settings. — [arXiv 2304.06833](https://www.arxiv.org/abs/2304.06833v1)

### Inferences
- The decision has only 3 actions, so the "optimisation layer" is a trivial argmin. Decision-focused learning reduces to cost-sensitive classification (Q2). The SPO machinery adds nothing beyond weighting errors by their cost consequences.
- **Where misspecification probably exists.** HMM transition rates from one winter, Bayesian network conditional probability tables, and the assumption that weather is independent across 15-min steps. A light decision-focused fix is to choose the HMM temper, smoothing prior or calibration temperature by minimising replayed regret instead of log-likelihood. This is one or two scalars, so it is low-variance.
- Neither paper gives finite-sample guidance at n ≈ 300. Both results are asymptotic or empirical on synthetic problems, so the small-data recommendation is an inference.

### Gaps
- I found no study comparing SPO+ and ETO at a few hundred samples.
- Donti, Amos, Kolter, "Task-based End-to-end Model Learning in Stochastic Optimization" (NeurIPS 2017) was not fetched. Its reported numbers are not included.

---

## Q4. Optimal stopping and threshold policies for "wait or give up" (holding before diversion)

### Takeaway
Hold-vs-divert is a finite-horizon optimal stopping problem. The fuel and holding limit gives the horizon. "Divert" is the stop action with a known cost, and "approach" becomes available when the hidden weather state clears. Aviation operations treat it as a fuel-bounded threshold decision against an uncertain expected further clearance (EFC) time. The OR literature on stochastic ground holding (Richetta and Odoni 1993/94; Mukherjee and Hansen 2007) gives the closest formal analogues. I found no peer-reviewed optimal-stopping paper specific to airborne hold vs divert.

### Cited Findings
- **Operational practice.** A pilot account describes a crew that, after several hold turns, saw it would reach minimum fuel before its expected further clearance time, so it diverted. Release before the EFC is common, but EFCs are also extended, so the decision is made against a moving target. — [Air & Space, "Divert? Stick to the Plan?"](https://www.airspacemag.com/daily-planet/divert-stick-to-the-plan-8696049/)
- Asked for the exact holding time beyond which holding is uneconomic, pilots said there are too many variables for a single cutoff. A common rule of thumb is to hold if fuel allows and the weather or approach availability is expected to improve. This is a forum source and anecdotal. — [PPRuNe thread](https://www.pprune.org/tech-log/printthread-158750-cost-diversion-vs-holding.html)
- The dispatch flight plan gives the fuel expected on arrival at the holding fix, which serves as a pre-computed backstop. Alternate weather can deteriorate while holding, which can leave the crew with fuel only for unusable airports. This is a journalistic source. — [The Points Guy](https://thepointsguy.com/airline/land-or-divert-decision/)
- **Patent on hold-and-divert optimisation (US 11,156,461, "System and method for optimizing hold and divert operations").** Per the search-result summary: the same fuel might allow a 25-min hold at the destination, or a 15-min hold before diverting to a farther alternate. Holding long enough can eliminate the more distant alternate, so worsening alternate weather forces an earlier decision. — [USPTO PDF](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11156461)
- **Stochastic ground-holding problem (the closest formal analogue).**
  - Richetta and Odoni, Transportation Science 27(3):228–238 (1993): a stochastic linear programme for the static single-airport GHP under probabilistic capacity scenarios. — [RePEc](https://econpapers.repec.org/RePEc:inm:ortrsc:v:27:y:1993:i:3:p:228-238)
  - Their 1994 dynamic version (Transportation Research Part A) revises ground delays as partial capacity information arrives. — [MIT CDC 2014 paper summarising](https://www.mit.edu/~hamsa/pubs/RamanujamBalakrishnanCDC2014.pdf)
  - Mukherjee and Hansen, "A Dynamic Stochastic Model for the Single Airport Ground Holding Problem", Transportation Science (2007). — [INFORMS](https://pubsonline.informs.org/doi/references/10.1287/trsc.1070.0210)
  - Wu, Estes, Li (2023): a distributionally robust version that hedges against errors in the capacity scenarios. — [arXiv 2306.09836](https://arxiv.org/html/2306.09836v2)
- **Dynamic rerouting under updated weather forecasts (Mukherjee and Hansen, Transportation Research Part B, 2009, online 2008).** Letting rerouting decisions adapt to forecast updates cut delay cost by 10–15% compared with static rerouting. The same model can support whether to ground-hold a flight or release it and risk airborne holding. — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0191261508000672)
- **Multi-objective LP for diversion after an abrupt destination outage (Transport journal, Vilnius Tech).** It weighs waiting against alternate-airport costs, with reopening time as a key input. The PDF could not be decoded, so authors and numbers are unverified. — [Transport (VGTU)](https://journals.vilniustech.lt/index.php/Transport/article/download/20537/13341/119109)

### Inferences
- **The structure suggests a two-parameter threshold policy that can be learned from 300 scenarios.** Hold while (a) fuel and holding time used is below T_max, and (b) the forecast P(above minimums within the next 15–30 min) is at least p*. Otherwise divert. Hard rules still override; for example, freezing rain gives p = 0.
  - A first value comes from the costs: p* ≈ c_hold_interval / (C_divert − C_later_landing) ≈ 2,625 / ~35,000 ≈ 7–8%. This is the one-step look-ahead rule, which is optimal for monotone stopping problems.
  - Then refine p* and T_max by grid search on replayed regret. Two parameters on about 300 scenarios is low-variance.
- **"Options-style" value of waiting.** One hold interval is worth p × (diversion cost avoided) − hold cost. The agent's expectimax computes this already if the HMM's clearing probabilities are calibrated. The leverage is therefore in calibrating P(clear within k intervals), for example with reliability diagrams per airport and by precipitation type, more than in changing the planner.
- The relevant clock for a "Gittins-like" index is fuel-to-minimum-diversion-fuel, not wall-clock time. The patent's point that alternates become unreachable means T_max should be per-flight (fuel- and alternate-dependent), not global.

### Gaps
- I found no published optimal-stopping or MDP formulation specific to airborne hold vs divert with a stochastic clearance time. Searches surfaced only patents, practitioner accounts and ground-holding OR.
- Secretary-problem and Gittins-index results were not researched further. They are less apt, because divert is a fixed-cost stop rather than a choice among sequentially arriving options.

---

## Q5. Tuning planner parameters against replayed cost (model-based tuning, Bayesian optimisation) and the optimizer's curse

### Takeaway
Tuning a handful of planner parameters against replayed cost is the most practical improvement lever: risk aversion, hold-time cap, HMM temper, and an approach-attempt threshold. The danger is the optimizer's curse. The best in-sample configuration will disappoint out of sample, even with unbiased per-configuration estimates. The danger grows with the number of configurations tried and shrinks with the gap between them. Use grouped CV and keep the 120-flight test set untouched.

### Cited Findings
- **Smith and Winkler, "The Optimizer's Curse: Skepticism and Postdecision Surprise in Decision Analysis", Management Science 52(3):311–322 (2006).** Choosing the alternative with the highest estimated value produces systematic post-decision disappointment even when the estimates are unbiased. The cause is the selection step itself. The remedy is Bayesian shrinkage of value estimates ("disciplined skepticism"). — [IDEAS/RePEc](https://ideas.repec.org/a/inm/ormnsc/v52y2006i3p311-322.html); [PDF](https://Www.Gwern.net/doc/statistics/decision/2006-smith.pdf)
- The authors' 2007 correction: the expected-disappointment values in Figure 3 were understated because of a simulation error. The corrected values are substantially larger and decay more slowly as alternatives separate; the qualitative conclusion is unchanged. — [Correction note](https://jimsmith.host.dartmouth.edu/wp-content/uploads/2022/04/pds_correction.pdf)
- Consistent with this, the training-to-test gap in the assignment (94.7% vs 88.3% agreement) is an observed instance of in-sample optimism. That is project data, not a source.

### Inferences
- **Practical recipe on CPU.**
  1. Keep 3–5 parameters.
  2. Use a coarse grid, or Bayesian optimisation with a Gaussian-process surrogate if each replay pass over 300 flights is slow. 50–100 evaluations is plenty.
  3. Use the objective "mean regret + λ·CVaR95 of regret", so the $2M tail is not traded for average gains.
  4. Run leave-one-storm-day-out CV.
  5. Pick the most conservative configuration within one standard error of the best (the 1-SE rule) to counter the optimizer's curse.
  6. Report the test result once.
- **Paired bootstrap over flights** is needed for any claimed improvement. With n = 120 and regret dominated by a few $33k–$60k events, a $200–300 change in mean regret is likely within noise. Compute this before claiming gains.
- The external advisor that recommended DIVERT 99% of the time shows an uncalibrated model. Any learned or advisory component should be gated by its own replayed regret on train scenarios before it influences decisions.

### Gaps
- No source fetched for Bayesian optimisation sample-efficiency claims (e.g., Snoek et al. 2012). The general "50–100 evaluations" guidance is an inference, not a cited figure.
- No source found on overfitting in simulation-based policy tuning specifically for aviation.

---

## Q6. Aviation literature: holding and diversion decision support and diversion prediction (features, methods, accuracy, benefit)

### Takeaway
Operational and research work splits into three groups:
1. **Strategic, pre-departure diversion-risk prediction.** EUROCONTROL-related gradient-boosted trees on about 13.6M flights reach precision 0.82 and recall 0.32.
2. **Fuel and contingency planning under uncertainty.** Kang and Hansen use quantile regression for statistical contingency fuel, saving about 11% of excess fuel at equal safety.
3. **Tactical decision aids for dispatchers and pilots.** Examples are NASA Diverter (1989–91), Dynamic Weather Routes and the Flight Awareness Collaboration Tool for winter-storm holds.

No published tool matches the project's 15-min hold/divert policy with quantified regret. Diversions are rare (about 0.2% of flights), so production ML relies on very large data, which a 300-scenario project cannot copy.

### Cited Findings
- **Weather-driven diversion prediction (Dalmau and Gawinowski, "Learning With Confidence the Likelihood of Flight Diversion Due to Adverse Weather at Destination", c. 2023).** As described in a secondary source:
  - Inputs: pre-departure flight plan attributes, METAR/SPECI weather and ATFM regulation data.
  - Model: gradient-boosted trees, trained on 13.6 million flights in the IFPS zone, of which 0.2% were diverted.
  - Confident learning pruned diversions likely due to non-weather causes, such as medical emergencies.
  - Reported precision 0.82, recall 0.32. The most influential predictors were destination airport, aircraft type and weather phenomena.
  - The primary PDF was not accessible, so the figures come from the 2026 arXiv paper's related-work summary and search snippets. — [ResearchGate record](https://www.researchgate.net/publication/367253272_Learning_With_Confidence_the_Likelihood_of_Flight_Diversion_Due_to_Adverse_Weather_at_Destination); [arXiv 2604.20288 (secondary)](https://arxiv.org/pdf/2604.20288)
- The same line of work describes an Early Diversion Detection System (EDDY), a binary weather-diversion classifier deployed alongside a regression model (FADE) for ATFM delay before departure. This is from a search summary and unverified in the primary source. — [arXiv 2604.20288](https://arxiv.org/html/2604.20288v1)
- **"Generative Augmentation of Imbalanced Flight Records for Flight Diversion Prediction: A Multi-objective Optimisation Framework" (arXiv 2604.20288, 2026; Aerospace Science and Technology).** It targets class imbalance, since diversions are far rarer than routine operations, using generative augmentation. Its own metrics could not be extracted (PDF fetch failed). — [arXiv 2604.20288](https://arxiv.org/html/2604.20288v1)
- **En-route weather-avoidance diversions.** A study used an SVM on historical flight and weather data, with PCA reducing ten weather indicators, and reported that it outperformed k-NN and logistic regression. Search summaries conflict on whether the 0.82/0.32 precision/recall belongs to this study or to Dalmau and Gawinowski; the arXiv 2026 description attributes it to the latter. — [arXiv 2604.20288](https://arxiv.org/pdf/2604.20288)
- **"The effectiveness of supervised clustering for characterising flight diversions due to weather", Expert Systems with Applications (2023/24).** Abstract only seen; no numbers retrieved. — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0957417423021541)
- **Industry patents on diversion and holding prediction (not peer-reviewed).**
  - "Predictive flight diversion management" (US 11,645,927): AI models trained on historical diversions and fed live ADS-B tracking, airport operational data and METAR. — [Google Patents](https://patents.google.com/patent/US11645927)
  - A related "Holding pattern detection and management" patent uses a random forest with features including weather, the number of flights currently holding at the airport, and distance to destination. — [USPTO 11935419](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11935419)
- **Contingency fuel: Kang and Hansen.**
  - "Improving airline fuel efficiency via fuel burn prediction and uncertainty estimation" (Transportation Research Part C, 2018): ensemble learning for fuel burn, with prediction intervals whose upper bound guides discretionary fuel. — [Berkeley ITS](https://its.berkeley.edu/publications/improving-airline-fuel-efficiency-fuel-burn-prediction-and-uncertainty-estimation-0)
  - "Quantile Regression–Based Estimation of Dynamic Statistical Contingency Fuel", Transportation Science 55(1):257–273 (2021). — [RePEc](https://ideas.repec.org/a/inm/ortrsc/v55y2021i1p257-273.html); [INFORMS](https://pubsonline.informs.org/doi/pdf/10.1287/trsc.2020.0997)
- **Hao, Hansen, Ryerson (2016).** A 1-min increase in the standard deviation of airborne time leads to a 0.88-min increase in loaded contingency fuel, and 1.66 min in contingency plus alternate fuel. Dispatchers price unpredictability, the same quantity that drives hold-vs-divert. — [Berkeley ITS, "Fueling for Contingencies"](https://its.berkeley.edu/node/5877)
- **Lothaller, Ribeiro, Sun et al. (2025, TU Delft).** A quantile-regression framework on fleet-wide data was tested out of sample over 4 months. A single fixed quantile matched the safety performance of the SCF process while reducing excess fuel carriage by up to 235,364 kg (≈11%). — [TU Delft repository](https://repository.tudelft.nl/record/uuid:aa85a4f7-5684-4176-b64d-02b36a411b68)
- Reserve definitions (EASA): final reserve fuel of 30 min holding at 1,500 ft, alternate fuel, and contingency fuel of typically 5% of trip fuel or 5 min holding. — [TU Delft repository (same record)](https://repository.tudelft.nl/record/uuid:aa85a4f7-5684-4176-b64d-02b36a411b68)
- **NASA decision-support programs.**
  - **Diverter (NASA Langley, c. 1989–1991):** a prototype pilot decision aid for in-flight diversions, motivated by crew workload. Diversion causes listed include weather, destination traffic, en-route traffic, airfield closures and malfunctions. — [NTRS 19910001642](https://ntrs.nasa.gov/citations/19910001642); [NTRS 19890014945](https://ntrs.nasa.gov/api/citations/19890014945/downloads/19890014945.pdf)
  - **Dynamic Weather Routes (NASA Ames with American Airlines and FAA, evaluated since 2012):** an example reroute saved 31 flying minutes and about 3,600 lb of fuel on a DFW to New Orleans flight. — [NASA](https://www.nasa.gov/aeronautics/nasa-tool-helps-airliners-minimize-weather-delays/)
  - **Flight Awareness Collaboration Tool (NASA Ames):** aimed at dispatchers in winter storms who need awareness of upcoming holds to evaluate the need for diversions. Per search summary; the primary page was not fetched. — [NASA NTRS 20190028249](https://ntrs.nasa.gov/api/citations/20190028249/downloads/20190028249.pdf)
  - **Honeywell AWIN study (NASA-funded):** a prototype dispatcher and pilot aid to suggest diversions through weather hazards. — [NTRS 19990027164](https://ntrs.nasa.gov/citations/19990027164)
- **MIT Lincoln Laboratory convective weather avoidance modelling (DeLaura et al., 2006 onwards).** Probabilistic models of whether pilots deviate around storms, including for arrivals in terminal airspace. These are summer convective models, not winter ceiling/visibility models. — [DeLaura 2006 (MIT LL)](https://archive.ll.mit.edu/mission/aviation/publications/publication-files/ms-papers/DeLaura_2006_ARAM_MS-21647_WW-12670.pdf); [Matthews and DeLaura, terminal CWAM](https://studio.m-anage.com/ams/91Annual/webprogram/Manuscript/Paper187071/Matthews-DeLaura_Terminal_CWAM-mpm_for%20review.pdf)

### Inferences
- **Feature lessons that transfer to the project (cheap to add).**
  - Destination-airport identity: a per-airport prior or random effect, which across 12 airports needs pooling.
  - Weather phenomenon type: FZRA, SN or FG, already partly in the rule book.
  - Current holding load at the destination, a proxy for traffic.
  - Distance and fuel to alternates.
  - Alternate weather trend.
- **Precision–recall lesson.** Production diversion predictors operate at high precision and low recall (0.82/0.32), which mirrors the project's goal: do not divert unless confident. With 300 scenarios, building a discriminative diversion predictor is not realistic; the production model used 13.6M flights at a 0.2% base rate. Use the HMM and Bayesian network as the predictor and calibrate it, rather than training a new classifier.
- **The fuel-planning literature fits the project's risk-averse utility.** The quantile-regression and prediction-interval approach to contingency fuel is a natural, small-data-compatible way to set a holding cap T_max per flight. One example: an upper quantile of minutes-until-landing given the current METAR state, estimated from the HMM.

### Gaps
- No primary-source numbers were retrieved for FAA, BTS or Eurocontrol winter diversion rates in the US Northeast, or for the benefit of hold/divert tools such as FACT.
- No peer-reviewed ML paper on predicting airborne holding duration (rather than delay) was found. Only patents surfaced.
- The 2026 arXiv paper's own results and the Vilnius LP model's numbers could not be extracted (binary PDF).
