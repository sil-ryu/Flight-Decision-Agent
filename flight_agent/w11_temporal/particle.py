"""Week 11 - Particle filtering: a handful of sampled worlds stands in for the belief.

Each step: (1) propagate every particle through the transition model, (2) weight it by
the evidence likelihood, (3) resample in proportion to weight.  With enough particles the
particle histogram converges to the exact forward message, which the tests verify.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np

from .hmm import HMM, Likelihood


def particle_filter(hmm: HMM, evidence: Sequence[Likelihood], n: int = 2000,
                    seed: int = 0, prior=None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    p0 = hmm.prior if prior is None else prior
    particles = rng.choice(hmm.n, size=n, p=p0)
    out = []
    cdf = np.cumsum(hmm.T, axis=1)
    for e in evidence:
        u = rng.random(n)
        particles = (u[:, None] > cdf[particles]).sum(axis=1).clip(0, hmm.n - 1)   # propagate
        if e is not None:
            w = e[particles]                                                       # weight
            if w.sum() > 0:
                particles = rng.choice(particles, size=n, p=w / w.sum())           # resample
        out.append(np.bincount(particles, minlength=hmm.n) / n)
    return np.array(out)
