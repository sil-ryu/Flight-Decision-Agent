"""The agent reads dataset/data/raw directly; the documented METAR corrections are applied in code."""
import numpy as np
import pandas as pd

from flight_agent.data import store
from flight_agent.data.metar_fixes import KNOWN_FIXES, clean
from flight_agent.data.store import load_raw_metar


def test_weather_store_rebuilds_incompatible_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(store.C, "PROCESSED", tmp_path)
    monkeypatch.setattr(store.C, "TRAIN_START", None)
    monkeypatch.setattr(store.C, "STATIONS", ["KBOS"])
    metar = pd.DataFrame({"station": ["KBOS"], "time": pd.to_datetime(["2026-01-01"])})
    monkeypatch.setattr(store, "load_tafs", lambda station: [])
    monkeypatch.setattr(store, "load_pireps", pd.DataFrame)
    monkeypatch.setattr(store, "load_airports", pd.DataFrame)
    cache = tmp_path / f"store_v{store.CACHE_VERSION}.pkl"
    cache.write_bytes(b"old cache")

    def load_incompatible_pickle(_file):
        raise TypeError("incompatible pandas dtype")

    with monkeypatch.context() as patch:
        patch.setattr(store.pickle, "load", load_incompatible_pickle)
        patch.setattr(store, "load_metar", lambda: metar)
        pd.testing.assert_frame_equal(store.WeatherStore.load().metar, metar)

    pd.testing.assert_frame_equal(store.WeatherStore.load().metar, metar)


def test_raw_metar_is_cleaned_like_the_notebook():
    m, log = load_raw_metar()
    w26 = lambda d: d[(d["valid"] >= "2025-11-01") & (d["valid"] < "2026-04-01")]   # other winters may be present
    assert len(w26(m)) == 52_118 and len(w26(log)) == len(KNOWN_FIXES)
    row = lambda st, t: m[(m["station"] == st) & (m["valid"] == t)]
    assert row("LGA", "2026-03-12 07:20")["vsby"].item() == 2.5          # 62 1/2SM typo
    assert row("ORH", "2026-03-21 16:54")["sknt"].item() == 10.0         # 101 kt typo
    assert row("ALB", "2026-03-01 12:54").empty                          # stray report dropped
    assert row("BOS", "2026-03-16 22:46").empty                          # stray 0SM FG report dropped
    assert np.isnan(row("ORH", "2026-01-05 22:54")["drct"].item())       # VRB has no direction


def test_plausibility_checks_screen_new_files():
    df = pd.DataFrame({"station": ["XYZ"] * 3, "valid": ["2027-01-01 00:00", "2027-01-01 01:00", "2027-01-01 01:00"],
                       "vsby": [80.0, 3.0, 4.0], "sknt": [10.0, 200.0, 5.0], "gust": [np.nan] * 3,
                       "drct": [90.0, 270.0, 180.0], "tmpf": [30.0] * 3, "dwpf": [20.0] * 3, "alti": [30.0] * 3,
                       "peak_wind_gust": [np.nan] * 3,
                       "metar": ["XYZ 010000Z VRB03KT 80SM", "XYZ 010100Z 27200KT", "XYZ 010100Z 18005KT"]})
    out, log = clean(df)
    assert len(out) == 2                                                 # duplicate (station, time) removed
    assert np.isnan(out.loc[0, "vsby"]) and np.isnan(out.loc[0, "drct"])  # impossible vis, VRB direction
    assert out.loc[1, "sknt"] == 5.0                                     # later duplicate kept
    assert set(log["column"]) == {"vsby", "drct"}
