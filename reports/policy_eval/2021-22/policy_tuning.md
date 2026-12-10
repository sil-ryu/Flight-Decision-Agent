# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 125 storm days (before 2021-11-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 1382 | 21388 | 3521 | 956 |  |
| 75,000 | 50 | 1457 | 23135 | 3770 | 955 |  |
| 75,000 | 100 | 1274 | 21545 | 3428 | 969 | best |
| 150,000 | 0 | 1395 | 21388 | 3534 | 955 |  chosen (defaults) |
| 150,000 | 50 | 1330 | 21125 | 3442 | 945 |  |
| 150,000 | 100 | 1352 | 22333 | 3585 | 952 |  |
| 400,000 | 0 | 1408 | 21388 | 3547 | 955 |  |
| 400,000 | 50 | 1356 | 21388 | 3495 | 960 |  |
| 400,000 | 100 | 1391 | 22562 | 3647 | 944 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
