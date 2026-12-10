# Partial pooling of the weather model across airports (Weeks 10-11)

Training data before 2021-11-01 00:00:00; leave-one-winter-out over 2015, 2016, 2017, 2018, 2019, 2020.

## Held-out log-loss per observed 15-minute step (lower is better)

| prior strength alpha | transitions | duration hazards |
|---|---|---|
| 1 | 0.157291 | 0.125767 |
| 4 | 0.157272 | 0.125763 |
| 16 | 0.157252 | 0.125754 |
| 64 | 0.15723 | 0.125736 |
| 256 | 0.157206 | 0.125723 |
| 1024 | 0.157211 | 0.12577 |
| 4096 | 0.157344 | 0.125919 |
| complete pooling | 0.158183 | 0.126218 |

Chosen: alpha = 256 for the transition rows, 256 for the duration hazards -> **airport models adopted**.

## Airport estimates after shrinkage

Pooled: P(BLM stays 15 min) 0.889, P(LIFR -> BLM) 0.035, BLM ends in 15 min, <1 h old 0.144, BLM ends in 15 min, >=4 h old 0.077

| airport | 15-min steps | P(BLM stays 15 min) | P(LIFR -> BLM) | BLM ends in 15 min, <1 h old | BLM ends in 15 min, >=4 h old |
|---|---|---|---|---|---|
| KBOS | 87144 | 0.857 | 0.023 | 0.182 | 0.084 |
| KJFK | 87161 | 0.922 | 0.036 | 0.1 | 0.075 |
| KLGA | 87059 | 0.886 | 0.023 | 0.13 | 0.087 |
| KEWR | 87077 | 0.884 | 0.022 | 0.126 | 0.078 |
| KHPN | 87151 | 0.913 | 0.031 | 0.111 | 0.066 |
| KISP | 87158 | 0.896 | 0.035 | 0.115 | 0.088 |
| KBDL | 87093 | 0.899 | 0.027 | 0.117 | 0.081 |
| KPVD | 86674 | 0.864 | 0.032 | 0.17 | 0.085 |
| KORH | 86798 | 0.892 | 0.059 | 0.153 | 0.075 |
| KACK | 86925 | 0.839 | 0.042 | 0.215 | 0.072 |
| KMHT | 86973 | 0.88 | 0.029 | 0.159 | 0.077 |
| KALB | 87067 | 0.889 | 0.025 | 0.135 | 0.073 |
