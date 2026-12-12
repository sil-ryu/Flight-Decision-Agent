"""The two worlds (flight_agent/world.py): rule books, the realistic simulator rule and the fair baselines."""
import pandas as pd
import pytest

from flight_agent import world as W
from flight_agent.w01_agents.agents import RuleBookGoalAgent, RuleBookReflexAgent


def metar(vis, below=True, precip=0, t="2024-01-10 12:00"):
    return pd.Series({"vis": vis, "below_mins": below, "precip": precip, "time": pd.Timestamp(t)})


def test_strict_rule_book_bans_below_cat1_and_freezing():
    assert W.rule_percepts("KJFK", metar(0.25), "strict") == (False, False)
    assert W.rule_percepts("KJFK", metar(3.0, below=False, precip=3), "strict") == (True, True)
    assert not W.weather_permits("KJFK", metar(3.0, below=False, precip=3), "strict")
    assert W.weather_permits("KJFK", metar(3.0, below=False), "strict")


def test_realistic_rule_book_tests_visibility_against_the_airport_floor():
    # CAT III airport: 1/8 SM allowed, 1/16 SM not
    assert W.weather_permits("KJFK", metar(0.125), "realistic")
    assert not W.weather_permits("KJFK", metar(0.06), "realistic")
    # SA CAT I/II airport: 1/4 SM allowed, 1/8 SM not
    assert W.weather_permits("KLGA", metar(0.25), "realistic")
    assert not W.weather_permits("KLGA", metar(0.125), "realistic")
    # no ceiling test (a low ceiling with good visibility is below CAT I but legal) and no freezing ban
    assert W.weather_permits("KACK", metar(2.0, below=True), "realistic")
    assert W.weather_permits("KBOS", metar(1.0, below=False, precip=3), "realistic")
    assert not W.weather_permits("KBOS", None, "realistic")


def test_every_station_has_a_floor():
    from flight_agent import config as C
    assert set(W.VIS_FLOOR_SM) == set(C.STATIONS)
    assert all(v in (0.125, 0.25) for v in W.VIS_FLOOR_SM.values())


def test_draw_is_fixed_by_airport_and_report_time():
    a = W.draw("KBOS", "2024-01-10 12:00")
    assert a == W.draw("KBOS", pd.Timestamp("2024-01-10 12:00"))
    assert 0 <= a < 1 and a != W.draw("KJFK", "2024-01-10 12:00")


def test_relative_availability_pools_and_caps():
    rows = []
    for st in ("KBOS", "KJFK"):
        rows += [{"station": st, "time": pd.Timestamp("2020-01-01"), "below_mins": False, "freezing": False,
                  "n_due": 3, "open": True}] * 40
        rows += [{"station": st, "time": pd.Timestamp("2020-01-01"), "below_mins": True, "freezing": False,
                  "n_due": 2, "open": o} for o in [True] * 10 + [False] * 10]
    av = pd.DataFrame(rows)
    t = W.relative_availability(av, prior_weight=0.0)
    assert t[("KBOS", "BLM")] == pytest.approx(0.5)            # open half the time below CAT I, always otherwise
    assert all(0 <= v <= 1 for v in t.values())
    # data after `before` is ignored
    late = av.assign(time=pd.Timestamp("2030-01-01"))
    t2 = W.relative_availability(pd.concat([av, late.assign(open=False)]), before="2025-01-01", prior_weight=0.0)
    assert t2[("KBOS", "BLM")] == pytest.approx(t[("KBOS", "BLM")])


def test_realistic_open_uses_real_landings_first(monkeypatch):
    t = pd.Timestamp("2024-01-10 12:00")
    monkeypatch.setattr(W, "_index", lambda: {("KBOS", t): (2, 3, None), ("KJFK", t): (0, 4, None)})
    monkeypatch.setattr(W, "_world_table", lambda: {(s, c): 0.0 for s in ("KBOS", "KJFK", "KLGA")
                                                    for c in ("BLM", "BLM+FZ", "ok+FZ")})
    assert W.realistic_open("KBOS", metar(0.25, t=t))          # real flights landed
    assert not W.realistic_open("KJFK", metar(0.25, t=t))      # flights were due and none landed
    assert not W.realistic_open("KLGA", metar(0.25, t=t))      # no traffic: table says 0
    monkeypatch.setattr(W, "_world_table", lambda: {(s, c): 1.0 for s in ("KLGA",) for c in ("BLM", "BLM+FZ", "ok+FZ")})
    assert W.realistic_open("KLGA", metar(0.25, t=t))
    # strict world never consults real landings
    assert not W.approach_allowed_by_weather("KBOS", metar(0.25, t=t), "strict")
    assert W.approach_allowed_by_weather("KBOS", metar(0.25, t=t), "realistic")


class _Store:
    def __init__(self, m):
        self.m = m

    def latest_metar(self, station, t, max_age_min=None):
        return self.m

    def pireps_near(self, *a, **k):
        return pd.DataFrame({"icing": []})

    def taf_category(self, dest, t0, t1):
        return 2


class _Env:
    def __init__(self, m):
        self.store = _Store(m)


class _P:
    def __init__(self, missed=0, fuel=60):
        self.dest, self.time, self.missed, self.fuel_min = "KJFK", pd.Timestamp("2024-01-10 12:00"), missed, fuel


def test_rule_book_baselines_follow_the_world(monkeypatch):
    env = _Env(metar(0.25, below=True))
    monkeypatch.setenv("FLIGHT_WORLD", "strict")
    assert RuleBookReflexAgent().act(_P(), env) == ("DIVERT", None)
    assert RuleBookGoalAgent().act(_P(), env) == ("HOLD", None)        # the TAF shows IFR ahead
    monkeypatch.setenv("FLIGHT_WORLD", "realistic")
    assert RuleBookReflexAgent().act(_P(), env) == ("APPROACH", None)  # 1/4 SM is legal at a CAT III airport
    assert RuleBookReflexAgent().act(_P(missed=2), env) == ("DIVERT", None)


def test_world_name_is_validated(monkeypatch):
    monkeypatch.setenv("FLIGHT_WORLD", "fantasy")
    with pytest.raises(ValueError):
        W.name()


def test_utility_wrapper_remembers_the_report_of_the_last_miss():
    from flight_agent.w01_agents.agents import UtilityBasedAgent

    class _DA:
        def __init__(self):
            self.seen = []

        def decide(self, sit):
            self.seen.append(sit.last_miss_report)
            return type("D", (), {"action": "APPROACH", "alternate": None})()

    class _Pc:
        def __init__(self, missed, t):
            self.dest, self.time, self.fuel_min, self.missed = "KHPN", pd.Timestamp(t), 60, missed
            self.metar = pd.Series({"time": pd.Timestamp("2024-01-10 11:56")})

    da = _DA()
    ag = UtilityBasedAgent(da)
    ag.act(_Pc(0, "2024-01-10 12:00"), None)
    ag.act(_Pc(1, "2024-01-10 12:15"), None)          # the approach at 12:00 was missed under the 11:56 report
    assert da.seen == [None, pd.Timestamp("2024-01-10 11:56")]
    ag.reset()
    ag.act(_Pc(0, "2024-01-10 13:00"), None)
    assert da.seen[-1] is None


def test_missed_approach_fuel_rule():
    from flight_agent.w06_logic.flight_rules import FlightRulebook
    rb = FlightRulebook()
    base = {"ObsAboveMins": True, "FreezingRain": False, "SevereIcing": False, "Windshear": False,
            "HoldFuel": True, "DivertFuel": True, "AltAvailable": True, "Forecast123": False}
    assert rb.evaluate(base).permitted["APPROACH"]                       # older callers: fuel assumed
    v = rb.evaluate({**base, "MissedApproachFuel": False})
    assert not v.permitted["APPROACH"] and all(m.startswith("entailed") for m in v.model_check.values())
    env = _Env(metar(3.0, below=False))
    assert W.approach_permitted(env.store, "KJFK", pd.Timestamp("2024-01-10 12:00"), fuel_min=15)
    assert not W.approach_permitted(env.store, "KJFK", pd.Timestamp("2024-01-10 12:00"), fuel_min=5)
    p = _P(fuel=5)
    assert RuleBookReflexAgent().act(p, env) == ("DIVERT", None)


def test_persistence_borrows_the_nearest_observed_window_of_the_same_spell():
    from flight_agent.data.availability import infer_from_spell
    t0 = pd.Timestamp("2024-01-10 00:00")
    rows = [  # one spell of below-minimums reports, then a legal report, then a new spell
        (0, True, 3, False), (60, True, 0, None), (90, True, 0, None), (300, True, 0, None),
        (330, False, 0, None), (360, True, 0, None), (420, True, 2, True)]
    m = pd.DataFrame({"station": "KBOS", "time": [t0 + pd.Timedelta(minutes=r[0]) for r in rows],
                      "below_mins": [r[1] for r in rows], "freezing": False,
                      "n_due": [r[2] for r in rows], "open": [bool(r[3]) for r in rows]})
    m.loc[[0], "below_mins"] = True
    out = infer_from_spell(m)
    assert out.iloc[1] is False or out.iloc[1] == False           # 60 min after a closed observed window
    assert out.iloc[2] == False
    assert pd.isna(out.iloc[3])                                     # 5 h away: too far
    assert pd.isna(out.iloc[4])                                     # legal report: not inferred
    assert out.iloc[5] == True                                      # new spell, observed open 60 min later
