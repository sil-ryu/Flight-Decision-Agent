"""Multi-winter data plumbing: downloads, winters, folds, gaps, QC flags (no network)."""
import numpy as np
import pandas as pd

from flight_agent import config as C
from flight_agent.data import fetch_iem, qc
from flight_agent.evaluation import rolling
from flight_agent.w11_temporal.freezing import _spell_age_min


def test_fetch_reproduces_documented_queries():
    """For winter 2025-26 the generated URLs must equal the ones recorded in raw/README.md."""
    readme = (C.RAW / "README.md").read_text(encoding="utf-8")
    urls = dict((p.name, u) for u, p in fetch_iem.jobs(2025))
    for name, code in (("KBOS_metar_2025-11_2026-03.csv", "BOS"),):
        assert urls[name] == readme.split("```")[1].strip().replace("<CODE>", code)
    assert urls["KJFK_taf_2025-11_2026-03.csv"] == readme.split("```")[3].strip().replace("<ICAO>", "KJFK")
    assert urls["pireps_NE_r3deg_2025-11_2026-03.csv"] == readme.split("```")[5].strip()
    assert len(fetch_iem.jobs(2019)) == 2 * len(C.STATIONS) + 1


def test_winter_of():
    assert C.winter_of(pd.Timestamp("2026-02-07")) == 2025
    assert C.winter_of(pd.Timestamp("2025-11-01")) == 2025
    assert C.winter_of(pd.Timestamp("2016-03-31 23:59")) == 2015


def test_rolling_folds_are_forward_and_separate():
    names = [f["name"] for f in rolling.FOLDS]
    assert len(set(names)) == len(names)
    for k, f in enumerate(rolling.FOLDS):
        assert pd.Timestamp(f["train_end"]) < pd.Timestamp(f["test_end"])
        env = rolling.env(k)
        assert f'FLIGHT_TRAIN_END="{f["train_end"]}"' in env and f["name"] in env
    dirs = {rolling.env(k).split("FLIGHT_MODEL_DIR=")[1].split("\n")[0] for k in range(len(rolling.FOLDS))}
    assert len(dirs) == len(rolling.FOLDS)


def test_freezing_spell_age_resets_after_gap():
    t = pd.to_datetime(["2026-01-07 06:00", "2026-01-07 06:30", "2026-01-07 09:00", "2026-01-07 09:30"]).values
    age = _spell_age_min(t, np.array([True, True, True, True]))
    assert list(age) == [0, 30, 0, 30]


def test_restricted_store():
    from flight_agent.data.store import WeatherStore
    store = WeatherStore.load()
    r = store.restricted("2026-01-01")
    assert r.metar["time"].min() >= pd.Timestamp("2026-01-01")
    assert all(p.issued >= pd.Timestamp("2026-01-01") for ps in r.tafs.values() for p in ps)
    assert store.restricted(None) is store


def test_qc_flags_odd_winter():
    rows = [{"station": "KBOS", "winter": f"{w}", "w": w, "coverage_%": 99.0, "missing_vis_%": 0.1,
             "missing_sky_%": 0.1, "lifr_or_below_%": 5.0 + 0.2 * (w % 3), "taf_products": 1000, "pireps_region": 30000}
            for w in range(2015, 2025)]
    rows[3].update({"lifr_or_below_%": 15.0, "coverage_%": 70.0, "taf_products": 100})
    t = qc.flag(pd.DataFrame(rows))
    assert "category shift" in t.loc[3, "flags"] and "coverage" in t.loc[3, "flags"] and "few TAFs" in t.loc[3, "flags"]
    assert (t.drop(index=3)["flags"] == "").all()
