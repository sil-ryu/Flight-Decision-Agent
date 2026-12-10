# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 152 storm days (before 2024-11-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 1519 | 29374 | 4456 | 1331 |  |
| 75,000 | 50 | 1675 | 32237 | 4899 | 1285 |  |
| 75,000 | 100 | 2266 | 36018 | 5868 | 1135 |  |
| 150,000 | 0 | 1213 | 23613 | 3574 | 1335 | best chosen (defaults) |
| 150,000 | 50 | 1675 | 32237 | 4899 | 1285 |  |
| 150,000 | 100 | 1775 | 34221 | 5198 | 1236 |  |
| 400,000 | 0 | 1213 | 23613 | 3574 | 1335 |  |
| 400,000 | 50 | 1509 | 29186 | 4428 | 1325 |  |
| 400,000 | 100 | 1841 | 35271 | 5368 | 1227 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
