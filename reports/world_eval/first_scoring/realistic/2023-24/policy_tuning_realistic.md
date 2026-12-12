# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 138 storm days (before 2023-11-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 773 | 14563 | 2229 | 1039 | best |
| 75,000 | 50 | 773 | 14563 | 2229 | 1039 |  |
| 75,000 | 100 | 773 | 14563 | 2229 | 1039 |  |
| 150,000 | 0 | 773 | 14563 | 2229 | 1039 |  chosen (defaults) |
| 150,000 | 50 | 773 | 14563 | 2229 | 1039 |  |
| 150,000 | 100 | 773 | 14563 | 2229 | 1039 |  |
| 400,000 | 0 | 773 | 14563 | 2229 | 1039 |  |
| 400,000 | 50 | 773 | 14563 | 2229 | 1039 |  |
| 400,000 | 100 | 773 | 14563 | 2229 | 1039 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
