# Partial pooling of the weather model across airports (Weeks 10-11)

Training data before 2024-11-01 00:00:00; leave-one-winter-out over 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023.

## Held-out log-loss per observed 15-minute step (lower is better)

| prior strength alpha | transitions | duration hazards |
|---|---|---|
| 1 | 0.159327 | 0.127693 |
| 4 | 0.159324 | 0.127692 |
| 16 | 0.159321 | 0.127689 |
| 64 | 0.159316 | 0.12768 |
| 256 | 0.159307 | 0.127672 |
| 1024 | 0.159312 | 0.127702 |
| 4096 | 0.159409 | 0.12783 |
| complete pooling | 0.160405 | 0.128213 |

Chosen: alpha = 256 for the transition rows, 256 for the duration hazards -> **airport models adopted**.

## Airport estimates after shrinkage

Pooled: P(BLM stays 15 min) 0.887, P(LIFR -> BLM) 0.035, BLM ends in 15 min, <1 h old 0.147, BLM ends in 15 min, >=4 h old 0.079

| airport | 15-min steps | P(BLM stays 15 min) | P(LIFR -> BLM) | BLM ends in 15 min, <1 h old | BLM ends in 15 min, >=4 h old |
|---|---|---|---|---|---|
| KBOS | 130720 | 0.869 | 0.026 | 0.18 | 0.08 |
| KJFK | 130745 | 0.918 | 0.036 | 0.099 | 0.079 |
| KLGA | 130619 | 0.894 | 0.022 | 0.121 | 0.091 |
| KEWR | 130649 | 0.882 | 0.019 | 0.135 | 0.079 |
| KHPN | 130723 | 0.912 | 0.035 | 0.104 | 0.068 |
| KISP | 130740 | 0.893 | 0.034 | 0.118 | 0.087 |
| KBDL | 130661 | 0.906 | 0.024 | 0.112 | 0.076 |
| KPVD | 130126 | 0.871 | 0.035 | 0.173 | 0.09 |
| KORH | 130346 | 0.888 | 0.058 | 0.159 | 0.076 |
| KACK | 130422 | 0.822 | 0.043 | 0.228 | 0.076 |
| KMHT | 130521 | 0.88 | 0.029 | 0.159 | 0.079 |
| KALB | 130631 | 0.879 | 0.025 | 0.146 | 0.082 |
