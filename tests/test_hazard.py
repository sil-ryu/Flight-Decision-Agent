"""W11 covariate hazard of the below-minimums state (flight_agent/w11_temporal/hazard.py)."""
import numpy as np
import pandas as pd

from flight_agent import config as C
from flight_agent.w11_temporal import hazard as Hz


def _rows(n=4000, seed=0):
    """Synthetic interval table: the hazard falls with spell age and rises with one covariate."""
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, len(Hz.FEATURES)))
    dwell = rng.integers(0, 24, size=n)
    bucket = np.array([Hz.dwell_bucket(int(d)) for d in dwell])
    logit = np.array([-1.6, -2.0, -2.3, -2.6])[bucket] + 0.8 * X[:, 0]
    ended = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df = pd.DataFrame(X, columns=Hz.FEATURES)
    df["station"] = rng.choice(C.STATIONS, size=n)
    df["dwell"], df["bucket"], df["ended"] = dwell, bucket, ended
    return df


def test_age_only_model_reproduces_the_counted_table():
    """With the age buckets alone the logistic hazard equals leave / total per bucket (the semi-Markov table)."""
    rows = _rows()
    des, w = Hz._fit("age", rows)
    fitted = 1 / (1 + np.exp(-w))
    counted = rows.groupby("bucket")["ended"].mean().to_numpy()
    assert np.allclose(fitted, counted, atol=1e-6)


def test_covariate_model_recovers_the_effect_and_beats_age_only():
    rows = _rows(8000)
    des, w = Hz._fit("covariates", rows, airport_l2=100.0)
    slope = w[Hz.NB] / des.sd[0]                        # per raw unit of the first covariate
    assert 0.6 < slope < 1.0
    test = _rows(4000, seed=1)
    y = test["ended"].to_numpy(float)
    p_cov = Hz._sigmoid(des.from_rows(test) @ w)
    da, wa = Hz._fit("age", rows)
    p_age = Hz._sigmoid(da.from_rows(test) @ wa)
    assert Hz.log_loss(p_cov, y) < Hz.log_loss(p_age, y)


def test_p_clear_within_constant_hazard():
    hb = np.full((3, Hz.NB), 0.2)
    p = Hz.p_clear_within(hb, np.array([0, 5, 20]), 4)
    assert np.allclose(p, 1 - 0.8 ** 4)


def test_observed_clear_within_handles_censoring():
    # spell A ends after its third interval (dwell 0, 1, 2 -> ended at 2); spell B is cut by a gap
    rows = pd.DataFrame({"spell": ["A", "A", "A", "B", "B"], "dwell": [0, 1, 2, 0, 1], "ended": [0, 0, 1, 0, 0]})
    cleared, known = Hz.observed_clear_within(rows, 2)
    assert list(cleared) == [False, True, True, False, False]
    assert list(known) == [True, True, True, True, False]     # B at dwell 1: censored within 30 min


def test_round_trip_and_only_the_blm_row_changes():
    rows = _rows()
    des, w = Hz._fit("covariates", rows)
    model = Hz.BLMHazard(des, w, True, {"train_end": "x"})
    back = Hz.BLMHazard.from_dict(model.to_dict())
    Z = des.from_rows(rows.head(50))
    assert np.allclose(Z @ w, back.design.from_rows(rows.head(50)) @ back.w)
    base = np.full((len(C.CATEGORIES), Hz.NB), 0.1)
    model.bucket_hazards = lambda store, station, as_of: np.array([0.3, 0.2, 0.15, 0.1])
    model.applies = lambda store, station, as_of: True
    out = model.hazard_table(base, None, "KBOS", "2026-01-01")
    assert np.allclose(out[Hz.BLM], [0.3, 0.2, 0.15, 0.1])
    assert np.allclose(np.delete(out, Hz.BLM, axis=0), 0.1)


def test_pava_is_isotonic_and_weighted():
    from flight_agent.w12_decisions.venn_abers import pava
    fit = pava(np.array([0.1, 0.5, 0.3, 0.9]), np.array([1.0, 1.0, 3.0, 1.0]))
    assert np.all(np.diff(fit) >= 0)
    assert np.allclose(fit[1:3], (0.5 + 3 * 0.3) / 4)


def test_venn_abers_interval_brackets_and_narrows_with_data():
    from flight_agent.w12_decisions.venn_abers import VennAbers, break_even_hold_probability, flag
    rng = np.random.default_rng(0)
    p = rng.random(5000)
    y = (rng.random(5000) < p).astype(float)
    big, small = VennAbers.from_pairs(p, y), VennAbers.from_pairs(p[:60], y[:60])
    lo, hi = big.interval(0.4)
    assert lo <= hi and abs(VennAbers.merge(lo, hi) - 0.4) < 0.08
    s_lo, s_hi = small.interval(0.4)
    assert (s_hi - s_lo) > (hi - lo)                      # thin calibration data -> wider interval
    back = VennAbers.from_dict(big.to_dict())
    assert np.allclose(back.interval(0.4), (lo, hi))
    p_star = break_even_hold_probability(30, C.CostModel(), 20)
    assert 0 < p_star < 1 and flag((p_star - 0.1, p_star + 0.1), p_star) and not flag((0.9, 0.95), p_star)
