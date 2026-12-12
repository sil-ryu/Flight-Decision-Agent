"""Real flights (BTS): the weather join and the Laplace-smoothed probability tables - synthetic data only."""
import numpy as np
import pandas as pd

from flight_agent.evaluation import bts_eval as B


class _Store:
    def __init__(self, metar):
        self.metar = metar


def _flights(tmp_path, monkeypatch):
    rows = [  # date, dep, arr (local), origin, dest, cancelled, diverted, del15
        ("2026-02-10", 1700, 1945, "ORD", "BOS", 0, 0, 0.0),
        ("2026-02-10", 2200, 615, "LAX", "BOS", 0, 1, np.nan),      # red-eye: arrives the next morning
        ("2026-07-10", 900, 1100, "ORD", "BOS", 0, 0, 1.0),          # summer time: UTC-4
        ("2026-02-10", 900, 1100, "ORD", "SFO", 0, 0, 0.0),          # not one of our airports
    ]
    df = pd.DataFrame(rows, columns=["FlightDate", "CRSDepTime", "CRSArrTime", "Origin", "Dest", "Cancelled",
                                     "Diverted", "ArrDel15"])
    for c in B.BTS_COLUMNS_EXTRA:
        df[c] = np.nan
    p = tmp_path / "bts.parquet"
    df.to_parquet(p)
    monkeypatch.setattr(B, "BTS", p)
    metar = pd.DataFrame({"station": ["KBOS"] * 3,
                          "time": pd.to_datetime(["2026-02-11 00:30", "2026-02-11 11:00", "2026-07-10 14:55"]),
                          "category": [0, 4, 3], "precip": [0, 3, 0], "below_mins": [False, True, False]})
    return B.flights(_Store(metar))


def test_scheduled_arrival_is_converted_to_utc_and_joined_to_the_latest_report(tmp_path, monkeypatch):
    b = _flights(tmp_path, monkeypatch).set_index("Origin")
    assert set(b["Dest"]) == {"BOS"}
    assert b.loc["ORD", "sched_arr"].tolist() == [pd.Timestamp("2026-02-11 00:45"), pd.Timestamp("2026-07-10 15:00")]
    assert b.loc["LAX", "sched_arr"] == pd.Timestamp("2026-02-11 11:15")      # next day, 06:15 EST
    assert b.loc["LAX", "category"] == 4 and b.loc["LAX", "freezing"] and b.loc["LAX", "banned"]
    assert b.loc["LAX", "diverted"] == 1.0 and np.isnan(b.loc["LAX", "delay15"])


def test_tables_are_laplace_smoothed_and_airports_shrink_toward_the_weather_table():
    d = pd.DataFrame({"station": ["KBOS"] * 4 + ["KJFK"] * 4, "category": [4] * 8, "freezing": [False] * 8,
                      "y": [1, 1, 0, 0, 0, 0, 0, 0]})
    m = B.fit(d, "y", prior_weight=4.0)
    assert m["weather"][(4, False)] == (2 + 1) / (8 + 2)
    assert m["airport"][("KBOS", 4, False)] == (2 + 4 * 0.3) / (4 + 4)
    p = B.predict(m, pd.DataFrame({"station": ["KACK"], "category": [0], "freezing": [False]}))
    assert p["weather"][0] == p["climatology"][0] == m["clim"]                  # unseen cells fall back
