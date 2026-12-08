"""Week 11 - Probabilistic reasoning over time (hidden Markov models).

Hidden state X_t (here: the destination's flight category), evidence E_t.
  * transition model  T[i, j] = P(X_{t+1} = j | X_t = i)    (first-order Markov)
  * sensor model      O_t[j]  = P(e_t | X_t = j)            (likelihood vector per step;
                                                              several independent sensors
                                                              multiply)
Tasks implemented as matrix-vector messages:
  filtering   P(X_t | e_1:t)          forward message f_{1:t+1} = a O_{t+1} T^T f_{1:t}
  prediction  P(X_{t+k} | e_1:t)      repeated T^T without evidence
  smoothing   P(X_k | e_1:t), k < t   forward-backward, b_{k+1:t} = T O_{k+1} b_{k+2:t}
  most likely explanation             Viterbi (max-product + back-pointers)
  conditioned transitions P(X_{k+1} | X_k, e_{k+1:t}) = T O b / normaliser
              - used by the planner so "nature" moves consistently with future evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence

import numpy as np

Likelihood = Optional[np.ndarray]     # None = no evidence at that step


@dataclass
class HMM:
    T: np.ndarray            # n x n transition matrix, rows sum to 1
    prior: np.ndarray        # P(X_0)

    @property
    def n(self) -> int:
        return len(self.prior)

    # ---------------------------------------------------------------- filtering
    def predict(self, belief: np.ndarray, k: int = 1) -> np.ndarray:
        b = belief
        for _ in range(k):
            b = b @ self.T
        return b

    def update(self, belief: np.ndarray, likelihood: Likelihood) -> np.ndarray:
        if likelihood is None:
            return belief
        b = belief * likelihood
        s = b.sum()
        if s <= 0:
            return belief          # evidence impossible under the model: keep prediction
        return b / s

    def forward(self, evidence: Sequence[Likelihood], prior: Optional[np.ndarray] = None) -> np.ndarray:
        """Return filtered beliefs f_1..f_t (one row per evidence step).  The prior is X_0;
        evidence[0] is observed at X_1, as in the textbook umbrella example."""
        f = self.prior if prior is None else prior
        out = []
        for e in evidence:
            f = self.update(self.predict(f), e)
            out.append(f)
        return np.array(out)

    def backward(self, evidence: Sequence[Likelihood]) -> np.ndarray:
        """b[k] = P(e_{k+1:t} | X_k) (unnormalised, rescaled for stability) for k=0..t."""
        t = len(evidence)
        b = np.ones((t + 1, self.n))
        for k in range(t - 1, -1, -1):
            e = evidence[k]
            like = np.ones(self.n) if e is None else e
            v = self.T @ (like * b[k + 1])
            b[k] = v / v.sum() if v.sum() > 0 else v
        return b

    def smooth(self, evidence: Sequence[Likelihood], prior: Optional[np.ndarray] = None) -> np.ndarray:
        f = self.forward(evidence, prior)
        b = self.backward(evidence)
        s = f * b[1:]
        return s / s.sum(axis=1, keepdims=True)

    def conditioned_transitions(self, evidence: Sequence[Likelihood]) -> List[np.ndarray]:
        """For k = 0..t-1:  M_k[i, j] = P(X_{k+1}=j | X_k=i, e_{k+1:t})."""
        b = self.backward(evidence)
        mats = []
        for k, e in enumerate(evidence):
            like = np.ones(self.n) if e is None else e
            M = self.T * (like * b[k + 1])[None, :]
            M = M / np.where(M.sum(axis=1, keepdims=True) > 0, M.sum(axis=1, keepdims=True), 1)
            mats.append(M)
        return mats

    # ---------------------------------------------------------------- explanation
    def viterbi(self, evidence: Sequence[Likelihood], prior: Optional[np.ndarray] = None):
        """Most likely state sequence x_1..x_t and log P(x_1:t, e_1:t) of that path."""
        f = self.prior if prior is None else prior
        logT = np.log(self.T + 1e-300)
        first = evidence[0] if evidence[0] is not None else np.ones(self.n)
        m = np.log(f @ self.T + 1e-300) + np.log(first + 1e-300)
        back = []
        for e in evidence[1:]:
            like = np.ones(self.n) if e is None else e
            scores = m[:, None] + logT                    # from i to j
            back.append(scores.argmax(axis=0))
            m = scores.max(axis=0) + np.log(like + 1e-300)
        path = [int(m.argmax())]
        for bp in reversed(back):
            path.append(int(bp[path[-1]]))
        return path[::-1], float(m.max())

    # ---------------------------------------------------------------- learning
    @staticmethod
    def count_transitions(sequences: Sequence[Sequence[int]], n: int, alpha: float = 1.0) -> np.ndarray:
        counts = np.full((n, n), alpha, dtype=float)
        for seq in sequences:
            seq = np.asarray(seq, dtype=float)
            ok = ~np.isnan(seq[:-1]) & ~np.isnan(seq[1:])
            a, b = seq[:-1][ok].astype(int), seq[1:][ok].astype(int)
            np.add.at(counts, (a, b), 1)
        return counts / counts.sum(axis=1, keepdims=True)

    def stationary(self) -> np.ndarray:
        w, v = np.linalg.eig(self.T.T)
        s = np.real(v[:, np.argmin(np.abs(w - 1))])
        return s / s.sum()
