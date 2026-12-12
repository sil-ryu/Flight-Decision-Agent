# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 153 storm days (before 2026-02-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 1507 | 26847 | 4192 | 1066 | best |
| 75,000 | 50 | 1507 | 26847 | 4192 | 1066 |  |
| 75,000 | 100 | 1507 | 26847 | 4192 | 1066 |  |
| 150,000 | 0 | 1507 | 26847 | 4192 | 1066 |  chosen (defaults) |
| 150,000 | 50 | 1507 | 26847 | 4192 | 1066 |  |
| 150,000 | 100 | 1507 | 26847 | 4192 | 1066 |  |
| 400,000 | 0 | 1507 | 26847 | 4192 | 1066 |  |
| 400,000 | 50 | 1507 | 26847 | 4192 | 1066 |  |
| 400,000 | 100 | 1507 | 26847 | 4192 | 1066 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
