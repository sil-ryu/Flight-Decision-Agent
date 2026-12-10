# Tuning the utility-based agent's settings (Weeks 3 and 12)

200 training-month flights on 130 storm days (before 2020-11-01 00:00:00); objective = mean regret + 0.1 x CVaR95 regret against the hindsight oracle. The hold penalty is used in planning only. One-standard-error rule toward the defaults ($150,000 risk tolerance, no hold penalty).

| risk tolerance $ | hold penalty $/min | mean regret $ | CVaR95 regret $ | objective $ | SE $ | note |
|---|---|---|---|---|---|---|
| 75,000 | 0 | 1443 | 23386 | 3781 | 914 | best |
| 75,000 | 50 | 1793 | 29737 | 4766 | 943 |  |
| 75,000 | 100 | 2090 | 32560 | 5346 | 862 |  |
| 150,000 | 0 | 1518 | 23911 | 3909 | 894 |  chosen (defaults) |
| 150,000 | 50 | 1653 | 27464 | 4399 | 962 |  |
| 150,000 | 100 | 1934 | 32084 | 5142 | 904 |  |
| 400,000 | 0 | 1588 | 24431 | 4031 | 873 |  |
| 400,000 | 50 | 1716 | 28067 | 4523 | 934 |  |
| 400,000 | 100 | 1934 | 32084 | 5142 | 904 |  |

Chosen: risk tolerance $150,000, hold penalty $0/min -> **defaults kept**.
