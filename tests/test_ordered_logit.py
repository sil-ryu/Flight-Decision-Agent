"""W10-11 item 8: ordered-logit tilt of the weather transition rows (flight_agent/w11_temporal/ordered_logit.py)."""
import numpy as np

from flight_agent import config as C
from flight_agent.w11_temporal import ordered_logit as O
from flight_agent.w11_temporal.flight_hmm import WeatherHMM

T = np.array([[0.90, 0.07, 0.02, 0.008, 0.002], [0.08, 0.85, 0.05, 0.015, 0.005], [0.02, 0.06, 0.85, 0.05, 0.02],
              [0.01, 0.02, 0.08, 0.84, 0.05], [0.005, 0.01, 0.02, 0.09, 0.875]])


def test_zero_shift_returns_the_base_rows_and_positive_shift_is_worse():
    assert np.allclose(O.tilt_rows(T, np.zeros(5)), T, atol=1e-6)
    worse = O.tilt_rows(T, np.full(5, 1.0))
    assert np.allclose(worse.sum(1), 1)
    expected = lambda M: M @ np.arange(5)
    assert (expected(worse) > expected(T)).all()


def test_hazard_tilt_follows_the_leave_odds_and_can_skip_a_row():
    Tx = O.tilt_rows(T, np.array([0.0, 0.0, 1.0, 0.0, 1.0]))
    hz = np.full((5, 4), 0.1)
    h2 = O.tilt_hazard(hz, T, Tx, skip=4)
    assert np.allclose(h2[0], 0.1) and np.allclose(h2[4], 0.1) and not np.allclose(h2[2], 0.1)


def test_maximum_likelihood_recovers_a_planted_effect():
    rng = np.random.default_rng(0)
    n = 40_000
    now = rng.integers(0, 5, n)
    X = rng.normal(size=(n, 2))
    true_beta = np.array([0.8, 0.0])
    z = (X - X.mean(0)) / X.std(0)
    zbar = np.array([z[now == c].mean(0) for c in range(5)])
    eta = (z - zbar[now]) @ true_beta
    P = O.TransitionTilt.predicted_rows(T, now, X, true_beta, X.mean(0), X.std(0), zbar)
    nxt = np.array([rng.choice(5, p=p / p.sum()) for p in P])
    beta, *_ = O.TransitionTilt.fit_beta(X, now, nxt, T, l2=1.0)
    assert abs(beta[0] - 0.8) < 0.1 and abs(beta[1]) < 0.1
    assert np.isfinite(eta).all()


def test_only_the_row_reported_now_is_tilted():
    m = O.TransitionTilt(beta=np.ones(len(O.FEATURES)), mean=np.zeros(len(O.FEATURES)), std=np.ones(len(O.FEATURES)),
                         zbar=np.zeros((5, len(O.FEATURES))), adopted=True)
    Tx = m.conditioned(T, np.full(len(O.FEATURES), 0.5), now=3)
    assert np.allclose(np.delete(Tx, 3, axis=0), np.delete(T, 3, axis=0))
    assert not np.allclose(Tx[3], T[3])
    assert m.conditioned(T, None, None) is T


def test_hmm_twin_without_the_tilt():
    hmm = WeatherHMM(T, np.full((4, 5, 5), 0.2), temper=0.5)
    assert not hmm.use_transition_model()
    m = O.TransitionTilt(np.zeros(len(O.FEATURES)), np.zeros(len(O.FEATURES)), np.ones(len(O.FEATURES)),
                         np.zeros((5, len(O.FEATURES))), adopted=True)
    hmm.set_transition_model(m)
    assert hmm.use_transition_model() == C.APPLY_TRANSITION_TILT
    assert not hmm.without_transition_model().use_transition_model() and hmm.transition_model is m


def test_the_cli_saves_the_model_under_its_package_path(monkeypatch, tmp_path):
    """Run as `python -m ...ordered_logit fit` (module = __main__): the saved model must still be an
    instance of the package class, or no other program can unpickle it."""
    import runpy
    import sys
    from flight_agent.data.store import WeatherStore
    from flight_agent.w11_temporal import flight_hmm
    saved = {}

    class FakeHMM:
        train_end = C.TRAIN_END
        def set_transition_model(self, m): saved["model"] = m
        def save(self): saved["saved"] = True

    k = len(O.FEATURES)
    fitted = O.TransitionTilt(np.zeros(k), np.zeros(k), np.ones(k), np.zeros((5, k)),
                              report={"train_end": "x", "n": 1, "cv_untilted": 0.2, "cv_tilted": 0.1,
                                      "winters_better": "1 of 1", "adopted": True,
                                      "per_winter": [{"winter": "w"}], "coefficients": [{"feature": "f"}]},
                              adopted=True)
    monkeypatch.setattr(WeatherStore, "load", classmethod(lambda cls, *a, **kw: None))
    monkeypatch.setattr(flight_hmm.WeatherHMM, "load_or_fit", classmethod(lambda cls, *a, **kw: FakeHMM()))
    monkeypatch.setattr(O.TransitionTilt, "fit", classmethod(lambda cls, *a, **kw: fitted))
    monkeypatch.setattr(C, "REPORTS", tmp_path)
    monkeypatch.setattr(sys, "argv", ["ordered_logit", "fit"])
    runpy.run_module("flight_agent.w11_temporal.ordered_logit", run_name="__main__")
    assert saved["saved"] and type(saved["model"]).__module__ == "flight_agent.w11_temporal.ordered_logit"
