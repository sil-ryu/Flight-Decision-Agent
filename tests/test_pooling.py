"""W10-11 partial pooling of the weather model across airports (flight_agent/w11_temporal/pooling.py)."""
import numpy as np

from flight_agent import config as C
from flight_agent.w11_temporal import pooling as P
from flight_agent.w11_temporal.flight_hmm import WeatherHMM


def test_shrinkage_moves_between_no_pooling_and_complete_pooling():
    counts = np.zeros((5, 5)); counts[4, 4], counts[4, 3] = 8, 2
    pooled = np.full((5, 5), 0.2)
    assert np.allclose(P.shrink_rows(counts, pooled, np.inf), pooled)
    tiny = P.shrink_rows(counts, pooled, 1e-9)
    assert np.isclose(tiny[4, 4], 0.8)                               # ~ the airport's own estimate
    mid = P.shrink_rows(counts, pooled, 10.0)
    assert np.isclose(mid[4, 4], (8 + 10 * 0.2) / (10 + 10)) and np.allclose(mid.sum(axis=1), 1)
    h = P.shrink_hazard(np.array([[3.0]]), np.array([[10.0]]), np.array([[0.1]]), 10.0)
    assert np.isclose(h[0, 0], (3 + 1) / 20)


def test_counts_skip_gaps():
    seq = np.array([4, 4, np.nan, 3, 3, 4], float)
    c = P._transition_counts(seq)
    assert c.sum() == 3 and c[4, 4] == 1 and c[3, 3] == 1 and c[3, 4] == 1


def test_station_chains_and_ablation_twin():
    T = np.full((5, 5), 0.2)
    hmm = WeatherHMM(T, np.full((4, 5, 5), 0.2), temper=0.5)
    Ta = np.eye(5) * 0.5 + 0.1
    hmm.set_station_models({"KBOS": Ta}, {"KBOS": hmm.hazard * 0.5}, {"adopted": True})
    if C.APPLY_POOLING:
        assert np.allclose(hmm.T15_for("KBOS"), Ta) and np.allclose(hmm.T15_for("KJFK"), T)
        assert np.allclose(hmm.chain("markov", "KBOS")[0].T, Ta)
    twin = hmm.without_station_models()
    assert not twin.use_station_models() and np.allclose(twin.T15_for("KBOS"), T)
    assert hmm.station_T15                                              # the original keeps its airport models


def test_airport_models_can_be_forced_on_for_the_ablation():
    T = np.full((5, 5), 0.2)
    hmm = WeatherHMM(T, np.full((4, 5, 5), 0.2), temper=0.5)
    Ta = np.eye(5) * 0.5 + 0.1
    hmm.set_station_models({"KBOS": Ta}, {"KBOS": hmm.hazard * 0.5}, {"adopted": True})
    on = hmm.with_station_models()
    assert on.use_station_models() and np.allclose(on.T15_for("KBOS"), Ta)
    assert hmm.use_station_models() == C.APPLY_POOLING                 # the original follows the switch
