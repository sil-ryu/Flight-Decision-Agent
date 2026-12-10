# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 153 storm days (before 2026-02-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 2338 | 35443 | 5883 | 1056 | best |
| 75,000 | 50 | 2529 | 35750 | 6104 | 975 |  |
| 75,000 | 100 | 2426 | 35160 | 5942 | 994 |  |
| 150,000 | 0 | 2417 | 35443 | 5961 | 1042 |  chosen (defaults) |
| 150,000 | 50 | 2610 | 36013 | 6211 | 975 |  |
| 150,000 | 100 | 2516 | 35750 | 6091 | 977 |  |
| 400,000 | 0 | 2469 | 35443 | 6014 | 1047 |  |
| 400,000 | 50 | 2470 | 35590 | 6029 | 1013 |  |
| 400,000 | 100 | 2529 | 35750 | 6104 | 975 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
