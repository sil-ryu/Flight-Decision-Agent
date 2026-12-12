# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 153 storm days (before 2026-02-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 677 | 11436 | 1820 | 582 | best |
| 75,000 | 50 | 677 | 11436 | 1820 | 582 |  |
| 75,000 | 100 | 677 | 11436 | 1820 | 582 |  |
| 150,000 | 0 | 677 | 11436 | 1820 | 582 |  chosen (defaults) |
| 150,000 | 50 | 677 | 11436 | 1820 | 582 |  |
| 150,000 | 100 | 677 | 11436 | 1820 | 582 |  |
| 400,000 | 0 | 677 | 11436 | 1820 | 582 |  |
| 400,000 | 50 | 677 | 11436 | 1820 | 582 |  |
| 400,000 | 100 | 677 | 11436 | 1820 | 582 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
