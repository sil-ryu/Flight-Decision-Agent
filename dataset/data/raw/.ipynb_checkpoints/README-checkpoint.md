# Ham veri (data/raw)

Bu klasördeki dosyalar sunucuların döndürdüğü haliyle, **hiçbir temizleme veya dönüştürme yapılmadan** kaydedildi.

- Bölge: ABD Kuzeydoğu (Boston–New York–Albany çevresi)
- Dönem: 2025-11-01 00:00 UTC – 2026-04-01 00:00 UTC (2025-26 kışı)
- Havalimanları (12): KBOS, KJFK, KLGA, KEWR, KHPN, KISP, KBDL, KPVD, KORH, KACK, KMHT, KALB
- İndirme tarihi: 2026-12-07, 09:52–09:56 UTC (`curl` ile)
- Satır sayıları `wc -l` çıktısıdır (başlık satırı dahil). Boyutlar bayt cinsindendir.

## ourairports/ — Havalimanı ve pist bilgileri (OurAirports)

İndirme: 2026-12-07 09:52 UTC. Tam dosyalar, filtre yok.

| Dosya | Kaynak URL | Satır | Boyut (bayt) |
|---|---|---|---|
| airports.csv | https://davidmegginson.github.io/ourairports-data/airports.csv | 86493 | 12776833 |
| runways.csv | https://davidmegginson.github.io/ourairports-data/runways.csv | 49944 | 4092764 |

## metar/ — METAR gözlemleri (IEM ASOS arşivi)

İndirme: 2026-12-07 09:52–09:54 UTC. İstasyon başına bir istek; `<KOD>` = 3 harfli kod (BOS, JFK, …).

Sorgu:

```
https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=<KOD>&data=all&tz=Etc/UTC&format=onlycomma&latlon=yes&elev=yes&missing=M&trace=T&report_type=3&report_type=4&sts=2025-11-01T00:00Z&ets=2026-04-01T00:00Z
```

(`report_type=3` rutin, `4` özel (SPECI) raporlar; 1 dakikalık HF veriler hariç.)

| Dosya | Satır | Boyut (bayt) |
|---|---|---|
| KACK_metar_2025-11_2026-03.csv | 4819 | 1158078 |
| KALB_metar_2025-11_2026-03.csv | 4885 | 1224180 |
| KBDL_metar_2025-11_2026-03.csv | 4429 | 1113148 |
| KBOS_metar_2025-11_2026-03.csv | 4285 | 1056459 |
| KEWR_metar_2025-11_2026-03.csv | 4165 | 1058875 |
| KHPN_metar_2025-11_2026-03.csv | 3998 | 951933 |
| KISP_metar_2025-11_2026-03.csv | 4010 | 988289 |
| KJFK_metar_2025-11_2026-03.csv | 4002 | 1020298 |
| KLGA_metar_2025-11_2026-03.csv | 4189 | 1063891 |
| KMHT_metar_2025-11_2026-03.csv | 4328 | 1027316 |
| KORH_metar_2025-11_2026-03.csv | 4516 | 1099361 |
| KPVD_metar_2025-11_2026-03.csv | 4506 | 1099994 |

## taf/ — TAF tahminleri (IEM TAF arşivi)

İndirme: 2026-12-07 09:55–09:56 UTC. İstasyon başına bir istek; `<ICAO>` = KBOS, KJFK, … Dönemdeki tüm TAF'lar (yalnızca sonuncusu değil).

Sorgu:

```
https://mesonet.agron.iastate.edu/cgi-bin/request/taf.py?station=<ICAO>&fmt=csv&tz=Etc/UTC&sts=2025-11-01T00:00Z&ets=2026-04-01T00:00Z
```

| Dosya | Satır | Boyut (bayt) |
|---|---|---|
| KACK_taf_2025-11_2026-03.csv | 3374 | 578261 |
| KALB_taf_2025-11_2026-03.csv | 5255 | 950560 |
| KBDL_taf_2025-11_2026-03.csv | 5081 | 863653 |
| KBOS_taf_2025-11_2026-03.csv | 5656 | 971021 |
| KEWR_taf_2025-11_2026-03.csv | 8395 | 1486835 |
| KHPN_taf_2025-11_2026-03.csv | 6781 | 1241648 |
| KISP_taf_2025-11_2026-03.csv | 7200 | 1278468 |
| KJFK_taf_2025-11_2026-03.csv | 8584 | 1525596 |
| KLGA_taf_2025-11_2026-03.csv | 8352 | 1484895 |
| KMHT_taf_2025-11_2026-03.csv | 3469 | 596023 |
| KORH_taf_2025-11_2026-03.csv | 3363 | 572430 |
| KPVD_taf_2025-11_2026-03.csv | 4629 | 789104 |

## pirep/ — Pilot raporları (IEM PIREP arşivi)

İndirme: 2026-12-07 09:56 UTC. Tek istek; 41.5K, 72.5B merkezli 3 derece yarıçaplı mekânsal filtre.

Sorgu:

```
https://mesonet.agron.iastate.edu/cgi-bin/request/gis/pireps.py?fmt=csv&artcc=_ALL&filter=1&lat=41.5&lon=-72.5&degrees=3&sts=2025-11-01T00:00Z&ets=2026-04-01T00:00Z
```

| Dosya | Satır | Boyut (bayt) |
|---|---|---|
| pireps_NE_r3deg_2025-11_2026-03.csv | 32671 | 5340444 |
