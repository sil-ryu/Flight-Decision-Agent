# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 138 storm days (before 2023-11-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 2206 | 33578 | 5563 | 1263 |  |
| 75,000 | 50 | 2035 | 33051 | 5340 | 1313 |  |
| 75,000 | 100 | 1846 | 31441 | 4990 | 1341 | best |
| 150,000 | 0 | 2040 | 31314 | 5171 | 1304 |  chosen (defaults) |
| 150,000 | 50 | 2153 | 33316 | 5485 | 1272 |  |
| 150,000 | 100 | 1925 | 31630 | 5088 | 1316 |  |
| 400,000 | 0 | 2066 | 31314 | 5198 | 1303 |  |
| 400,000 | 50 | 2206 | 33578 | 5563 | 1263 |  |
| 400,000 | 100 | 2035 | 33051 | 5340 | 1313 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
