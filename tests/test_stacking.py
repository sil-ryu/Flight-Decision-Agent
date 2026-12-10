"""W9/W10/W12 item 7: stacking the HMM, TAF and JEV probabilities (flight_agent/evaluation/stacking.py)."""
import numpy as np
import pandas as pd

from flight_agent.evaluation import stacking as S


def _frame(n=600, seed=0):
    rng = np.random.default_rng(seed)
    hmm = rng.uniform(0.02, 0.98, n)
    taf = rng.integers(0, 2, n).astype(float)
    z = 1.2 * np.log(hmm / (1 - hmm)) + 1.5 * (taf - 0.5)
    truth = (rng.uniform(size=n) < 1 / (1 + np.exp(-z))).astype(int)
    return pd.DataFrame({"hmm": hmm, "taf": taf, "taf_missing": 0.0, "jev": np.nan, "truth": truth,
                         "day": [f"d{i // 3}" for i in range(n)]})


def test_design_uses_logits_for_probabilities():
    df = _frame(10)
    X = S.design(df, ["HMM", "TAF"])
    assert X.shape == (10, 3) and np.allclose(X[:, 0], np.log(df["hmm"] / (1 - df["hmm"])))


def test_an_informative_taf_is_adopted_and_jev_is_skipped_without_answers():
    r = S.study(_frame())
    by = {row["model"]: row["log_loss"] for row in r["table"]}
    assert by["HMM + TAF (stack)"] < by["HMM recalibrated (Platt)"] < by["constant base rate (CV)"]
    assert r["adopted"] and r["n_jev"] == 0 and r["jev_table"] == []


def test_an_uninformative_taf_is_not_adopted():
    df = _frame(seed=1)
    df["taf"] = np.random.default_rng(9).integers(0, 2, len(df)).astype(float)
    assert not S.study(df)["adopted"]
