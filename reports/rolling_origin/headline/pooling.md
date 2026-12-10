# Partial pooling of the weather model across airports (Weeks 10-11)

Training data before 2026-02-01 00:00:00; leave-one-winter-out over 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025.

## Held-out log-loss per observed 15-minute step (lower is better)

| prior strength alpha | transitions | duration hazards |
|---|---|---|
| 1 | 0.156345 | 0.126127 |
| 4 | 0.156343 | 0.126127 |
| 16 | 0.15634 | 0.126124 |
| 64 | 0.156336 | 0.126118 |
| 256 | 0.15633 | 0.126111 |
| 1024 | 0.156335 | 0.126136 |
| 4096 | 0.15642 | 0.126251 |
| complete pooling | 0.157432 | 0.126656 |

Chosen: alpha = 256 for the transition rows, 256 for the duration hazards -> **airport models adopted**.

## Airport estimates after shrinkage

Pooled: P(BLM stays 15 min) 0.889, P(LIFR -> BLM) 0.034, BLM ends in 15 min, <1 h old 0.146, BLM ends in 15 min, >=4 h old 0.075

| airport | 15-min steps | P(BLM stays 15 min) | P(LIFR -> BLM) | BLM ends in 15 min, <1 h old | BLM ends in 15 min, >=4 h old |
|---|---|---|---|---|---|
| KBOS | 153907 | 0.87 | 0.024 | 0.18 | 0.078 |
| KJFK | 154069 | 0.919 | 0.035 | 0.094 | 0.078 |
| KLGA | 153919 | 0.897 | 0.02 | 0.115 | 0.09 |
| KEWR | 153939 | 0.879 | 0.018 | 0.14 | 0.079 |
| KHPN | 154039 | 0.913 | 0.037 | 0.101 | 0.067 |
| KISP | 153687 | 0.891 | 0.034 | 0.121 | 0.085 |
| KBDL | 153962 | 0.91 | 0.024 | 0.107 | 0.072 |
| KPVD | 153338 | 0.868 | 0.032 | 0.181 | 0.089 |
| KORH | 153648 | 0.893 | 0.056 | 0.155 | 0.071 |
| KACK | 153738 | 0.817 | 0.042 | 0.234 | 0.074 |
| KMHT | 153825 | 0.884 | 0.029 | 0.152 | 0.074 |
| KALB | 153866 | 0.883 | 0.024 | 0.151 | 0.072 |
