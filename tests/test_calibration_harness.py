"""W12 hold calibration and the evaluation harness (no data needed)."""
import numpy as np
import pytest

from flight_agent.evaluation.harness import block_bootstrap, cvar, mcnemar_exact
from flight_agent.planning.flight_model import FState
from flight_agent.w12_decisions.calibration import (HoldCalibration, apply, fit, grouped_folds, log_loss,
                                                    recalibrated_value, select)


def _data(n=600, sharp=3.0, seed=0):
    """True probabilities t; an overconfident forecaster reports logit p = sharp * logit t."""
    rng = np.random.default_rng(seed)
    t = rng.uniform(0.05, 0.6, n)
    y = (rng.uniform(size=n) < t).astype(int)
    z = sharp * np.log(t / (1 - t))
    p = 1 / (1 + np.exp(-z))
    groups = np.repeat(np.arange(n // 4), 4)
    return p, y, groups, t


def test_platt_undoes_overconfidence():
    p, y, groups, t = _data()
    w = fit(p, y, "platt", l2=0.1)
    assert 0.2 < w[1] < 0.5                      # slope ~ 1/sharp
    assert log_loss(apply(p, "platt", w), y) < log_loss(p, y)


def test_identity_when_already_calibrated():
    p, y, groups, t = _data(sharp=1.0)
    w = fit(p, y, "platt", l2=1.0)
    assert abs(w[1] - 1) < 0.35 and abs(w[0]) < 0.6


def test_select_adopts_only_with_clear_gain():
    p, y, groups, _ = _data()
    res = select(p, y, groups)
    assert res["adopted"] and res["method"] in ("platt", "beta") and res["cv_log_loss"] < res["uncalibrated_log_loss"]
    p2, y2, g2, _ = _data(sharp=1.0, seed=3)
    assert not select(p2, y2, g2)["adopted"] or select(p2, y2, g2)["cv_log_loss"] <= 0.98 * log_loss(p2, y2)


def test_folds_keep_storm_days_together():
    groups = np.repeat(np.arange(20), 3)
    folds = grouped_folds(groups, k=5)
    assert sorted(np.concatenate(folds).tolist()) == list(range(60))
    for f in folds:
        assert all(set(np.flatnonzero(np.isin(groups, groups[f]))) <= set(f) for _ in [0])


def test_recalibrated_value_rescales_landed_mass():
    landed, diverted = FState(1, 0, 0, 30, "LANDED"), FState(1, 4, 0, 30, "DIVERTED")
    dist = [(0.6, landed), (0.4, diverted)]
    u = {"LANDED": -3000.0, "DIVERTED": -40000.0}
    util = lambda s: u[s.terminal]
    assert recalibrated_value(dist, util, "LANDED", 0.6) == pytest.approx(0.6 * -3000 + 0.4 * -40000)
    assert recalibrated_value(dist, util, "LANDED", 0.3) == pytest.approx(0.3 * -3000 + 0.7 * -40000)


def test_calibration_inactive_unless_adopted():
    assert not HoldCalibration.from_artifact(None).active
    assert not HoldCalibration.from_artifact({"adopted": False, "method": "platt", "coef": [0, 1]}).active
    c = HoldCalibration.from_artifact({"adopted": True, "method": "platt", "coef": [0.0, 0.5]})
    assert c.active and 0.5 < c(0.9) < 0.9
    assert c.applies(approach_permitted=False) and not c.applies(approach_permitted=True)


def test_hold_calibration_off_by_default():
    """Rolling-origin evidence: calibration did not pay out of sample, so the agent does not apply it
    unless FLIGHT_HOLD_CALIBRATION=1 (the fitted map is still kept for the ablation)."""
    import subprocess
    import sys
    code = "from flight_agent import config as C; print(C.APPLY_HOLD_CALIBRATION)"
    run = lambda env: subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                     env=env, check=True).stdout.strip()
    import os
    base = {k: v for k, v in os.environ.items() if k != "FLIGHT_HOLD_CALIBRATION"}
    assert run(base) == "False"
    assert run({**base, "FLIGHT_HOLD_CALIBRATION": "1"}) == "True"


def test_harness_statistics():
    assert cvar([0, 0, 0, 100], alpha=0.75) == 100
    assert mcnemar_exact(0, 0) == 1.0 and mcnemar_exact(10, 0) < 0.01 and mcnemar_exact(5, 5) == 1.0
    diff = np.array([1.0, 1.0, -1.0, 3.0]); blocks = np.array(["a", "a", "b", "c"])
    r = block_bootstrap(diff, blocks, n_boot=2000)
    assert r["mean"] == 1.0 and r["ci95"][0] <= 1.0 <= r["ci95"][1]
