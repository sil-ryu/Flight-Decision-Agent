# Partial pooling of the weather model across airports (Weeks 10-11)

Training data before 2022-11-01 00:00:00; leave-one-winter-out over 2015, 2016, 2017, 2018, 2019, 2020, 2021.

## Held-out log-loss per observed 15-minute step (lower is better)

| prior strength alpha | transitions | duration hazards |
|---|---|---|
| 1 | 0.157792 | 0.126633 |
| 4 | 0.157782 | 0.12663 |
| 16 | 0.15777 | 0.126623 |
| 64 | 0.157757 | 0.126609 |
| 256 | 0.15774 | 0.126596 |
| 1024 | 0.157743 | 0.126634 |
| 4096 | 0.157861 | 0.126774 |
| complete pooling | 0.158749 | 0.127102 |

Chosen: alpha = 256 for the transition rows, 256 for the duration hazards -> **airport models adopted**.

## Airport estimates after shrinkage

Pooled: P(BLM stays 15 min) 0.889, P(LIFR -> BLM) 0.036, BLM ends in 15 min, <1 h old 0.146, BLM ends in 15 min, >=4 h old 0.078

| airport | 15-min steps | P(BLM stays 15 min) | P(LIFR -> BLM) | BLM ends in 15 min, <1 h old | BLM ends in 15 min, >=4 h old |
|---|---|---|---|---|---|
| KBOS | 101638 | 0.875 | 0.026 | 0.178 | 0.081 |
| KJFK | 101657 | 0.92 | 0.036 | 0.098 | 0.078 |
| KLGA | 101551 | 0.891 | 0.022 | 0.131 | 0.087 |
| KEWR | 101569 | 0.88 | 0.021 | 0.132 | 0.079 |
| KHPN | 101644 | 0.914 | 0.034 | 0.11 | 0.066 |
| KISP | 101654 | 0.894 | 0.035 | 0.117 | 0.084 |
| KBDL | 101585 | 0.893 | 0.027 | 0.121 | 0.084 |
| KPVD | 101116 | 0.87 | 0.034 | 0.171 | 0.091 |
| KORH | 101290 | 0.891 | 0.06 | 0.154 | 0.075 |
| KACK | 101377 | 0.835 | 0.044 | 0.221 | 0.074 |
| KMHT | 101445 | 0.88 | 0.029 | 0.165 | 0.078 |
| KALB | 101559 | 0.888 | 0.028 | 0.137 | 0.08 |
