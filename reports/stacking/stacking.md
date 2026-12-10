# Stacking the HMM, the TAF and JEV for P(landable before the fuel runs out) (Weeks 9, 10, 12)

576 hard training decisions (approach banned, holding allowed) on 239 storm days before 2026-02-01 00:00:00; landable in time in 26%. Logistic stacking on the sources' logits, scored by storm-day-grouped 5-fold CV (mean of 5 fold seeds). No new JEV calls.

| model | auc | brier | log_loss |
|---|---|---|---|
| constant base rate (CV) | 0.4572 | 0.1932 | 0.5752 |
| HMM as is (no fitting) | 0.709 | 0.1785 | 0.7875 |
| HMM recalibrated (Platt) | 0.6982 | 0.1769 | 0.5386 |
| TAF (stack) | 0.5568 | 0.1892 | 0.5643 |
| HMM + TAF (stack) | 0.691 | 0.1767 | 0.5366 |

Stack coefficients (all data): {'intercept': -0.7583, 'logit_hmm': 0.1862, 'taf_share': 0.3779, 'taf_missing': 0.0}.

HMM + TAF is **not adopted**: it must reach a CV log-loss of at most 98% of the recalibrated HMM's.

## The 100 pilot decisions with a cached JEV answer

Landable in time in 35%. JEV is reported, never deployed (an API call at every decision; see reports/jev_pilot/pilot_report.md).

| model | auc | brier | log_loss |
|---|---|---|---|
| constant base rate (CV) | 0.4036 | 0.2337 | 0.661 |
| HMM as is (no fitting) | 0.704 | 0.2201 | 0.8325 |
| HMM recalibrated (Platt) | 0.6718 | 0.2117 | 0.6235 |
| HMM + TAF (stack) | 0.676 | 0.2082 | 0.6096 |
| HMM + JEV (stack) | 0.7074 | 0.2035 | 0.6005 |
| HMM + TAF + JEV (stack) | 0.7102 | 0.2026 | 0.5953 |

## Item 7 analysis

- **Recalibration does almost all the work.** The agent's raw P(landable in time) on hard decisions is overconfident
  (log-loss 0.788, worse than the base rate's 0.575). A two-parameter Platt map brings it to 0.539.
- **The TAF adds almost nothing on top** (0.539 -> 0.537, below the 2% adoption margin). The HMM already reads the
  TAF as evidence, so a second TAF feature has little left to add.
- **JEV adds a little** on the 100 pilot decisions (0.624 -> 0.600; 0.595 with the TAF too), consistent with the
  pilot. It still stays out of the decision: an API call at every decision, a model that can change, and the pilot
  found that following JEV's recommendation costs money.
- **Decision.** Nothing is deployed. The recalibration itself is the existing W12 hold calibration, which stays off
  because over five winters it made decisions worse (see the README's Findings).
