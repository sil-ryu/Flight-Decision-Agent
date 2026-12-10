# Partial pooling of the weather model across airports (Weeks 10-11)

Training data before 2023-11-01 00:00:00; leave-one-winter-out over 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022.

## Held-out log-loss per observed 15-minute step (lower is better)

| prior strength alpha | transitions | duration hazards |
|---|---|---|
| 1 | 0.158104 | 0.126722 |
| 4 | 0.158097 | 0.126721 |
| 16 | 0.158089 | 0.126717 |
| 64 | 0.158079 | 0.126707 |
| 256 | 0.158066 | 0.126697 |
| 1024 | 0.158071 | 0.126731 |
| 4096 | 0.15818 | 0.126864 |
| complete pooling | 0.159121 | 0.127219 |

Chosen: alpha = 256 for the transition rows, 256 for the duration hazards -> **airport models adopted**.

## Airport estimates after shrinkage

Pooled: P(BLM stays 15 min) 0.887, P(LIFR -> BLM) 0.036, BLM ends in 15 min, <1 h old 0.149, BLM ends in 15 min, >=4 h old 0.079

| airport | 15-min steps | P(BLM stays 15 min) | P(LIFR -> BLM) | BLM ends in 15 min, <1 h old | BLM ends in 15 min, >=4 h old |
|---|---|---|---|---|---|
| KBOS | 116130 | 0.874 | 0.025 | 0.18 | 0.081 |
| KJFK | 116153 | 0.921 | 0.036 | 0.098 | 0.077 |
| KLGA | 116043 | 0.891 | 0.022 | 0.129 | 0.09 |
| KEWR | 116065 | 0.884 | 0.021 | 0.133 | 0.079 |
| KHPN | 116135 | 0.913 | 0.035 | 0.108 | 0.069 |
| KISP | 116148 | 0.89 | 0.035 | 0.124 | 0.087 |
| KBDL | 116081 | 0.896 | 0.025 | 0.12 | 0.085 |
| KPVD | 115582 | 0.865 | 0.034 | 0.174 | 0.092 |
| KORH | 115782 | 0.887 | 0.059 | 0.16 | 0.076 |
| KACK | 115858 | 0.827 | 0.043 | 0.228 | 0.075 |
| KMHT | 115941 | 0.879 | 0.03 | 0.163 | 0.081 |
| KALB | 116039 | 0.883 | 0.026 | 0.145 | 0.08 |
