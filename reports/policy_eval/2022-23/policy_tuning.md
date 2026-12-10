# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 141 storm days (before 2022-11-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 1857 | 31338 | 4991 | 1106 |  |
| 75,000 | 50 | 2010 | 33250 | 5335 | 1091 |  |
| 75,000 | 100 | 2105 | 33571 | 5462 | 1058 |  |
| 150,000 | 0 | 1857 | 31338 | 4991 | 1106 |  chosen (defaults) |
| 150,000 | 50 | 1844 | 31338 | 4977 | 1112 | best |
| 150,000 | 100 | 2179 | 34096 | 5588 | 1054 |  |
| 400,000 | 0 | 1870 | 31338 | 5004 | 1104 |  |
| 400,000 | 50 | 1857 | 31338 | 4991 | 1106 |  |
| 400,000 | 100 | 2010 | 33250 | 5335 | 1091 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
