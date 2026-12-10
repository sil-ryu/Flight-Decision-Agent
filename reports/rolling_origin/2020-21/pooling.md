# Partial pooling of the weather model across airports (Weeks 10-11)

Training data before 2020-11-01 00:00:00; leave-one-winter-out over 2015, 2016, 2017, 2018, 2019.

## Held-out log-loss per observed 15-minute step (lower is better)

| prior strength alpha | transitions | duration hazards |
|---|---|---|
| 1 | 0.158508 | 0.126709 |
| 4 | 0.158487 | 0.126704 |
| 16 | 0.158465 | 0.12669 |
| 64 | 0.15844 | 0.126664 |
| 256 | 0.158414 | 0.126648 |
| 1024 | 0.158428 | 0.12671 |
| 4096 | 0.158597 | 0.126873 |
| complete pooling | 0.159408 | 0.127147 |

Chosen: alpha = 256 for the transition rows, 256 for the duration hazards -> **airport models adopted**.

## Airport estimates after shrinkage

Pooled: P(BLM stays 15 min) 0.89, P(LIFR -> BLM) 0.034, BLM ends in 15 min, <1 h old 0.143, BLM ends in 15 min, >=4 h old 0.074

| airport | 15-min steps | P(BLM stays 15 min) | P(LIFR -> BLM) | BLM ends in 15 min, <1 h old | BLM ends in 15 min, >=4 h old |
|---|---|---|---|---|---|
| KBOS | 72648 | 0.858 | 0.024 | 0.18 | 0.078 |
| KJFK | 72665 | 0.924 | 0.035 | 0.102 | 0.072 |
| KLGA | 72587 | 0.89 | 0.02 | 0.129 | 0.082 |
| KEWR | 72593 | 0.891 | 0.02 | 0.123 | 0.076 |
| KHPN | 72659 | 0.915 | 0.03 | 0.11 | 0.067 |
| KISP | 72662 | 0.898 | 0.033 | 0.117 | 0.082 |
| KBDL | 72608 | 0.896 | 0.026 | 0.112 | 0.078 |
| KPVD | 72247 | 0.864 | 0.033 | 0.166 | 0.084 |
| KORH | 72376 | 0.895 | 0.058 | 0.152 | 0.071 |
| KACK | 72501 | 0.842 | 0.043 | 0.213 | 0.071 |
| KMHT | 72577 | 0.881 | 0.028 | 0.158 | 0.074 |
| KALB | 72595 | 0.889 | 0.026 | 0.13 | 0.072 |
