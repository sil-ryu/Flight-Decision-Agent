"""Training-progress events.

Learning code takes an optional `progress` callback and reports through `emit`; with no
callback nothing happens, so the models train exactly as before.  The training pipeline
passes a `ProgressLog`, which appends one JSON object per line to a run file that the
training dashboard reads while the run is going.

Event kinds
  run_start / run_end    whole run (run_end carries status "done" or "failed")
  start / end            a stage (start may carry `total` units of work)
  step                   `done` of `total` units in a stage
  metric                 a named measurement (e.g. log-loss of one TAF weight)
  log                    a free-text line
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Callable, Optional

import numpy as np

Progress = Optional[Callable[..., None]]


def emit(progress: Progress, kind: str, stage: Optional[str] = None, **data) -> None:
    if progress is not None:
        progress(kind=kind, stage=stage, **data)


class Throttle:
    """Emit `step` events at most every `every` seconds (and always on the last unit)."""

    def __init__(self, progress: Progress, stage: str, total: int, every: float = 0.5):
        self.progress, self.stage, self.total, self.every = progress, stage, total, every
        self._last = 0.0

    def __call__(self, done: int, **data) -> None:
        now = time.time()
        if self.progress is not None and (done >= self.total or now - self._last >= self.every):
            self._last = now
            emit(self.progress, "step", self.stage, done=done, total=self.total, **data)


def _jsonable(x):
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return str(x)


class ProgressLog:
    """Append-only JSON-lines log of one training run (safe to read while it is written)."""

    def __init__(self, directory: Path, run_id: Optional[str] = None):
        self.run_id = run_id or time.strftime("%Y%m%d-%H%M%S")
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / f"{self.run_id}.jsonl"
        self._fh = open(self.path, "a", encoding="utf-8")

    def __call__(self, kind: str, stage: Optional[str] = None, **data) -> None:
        rec = {"t": time.time(), "run": self.run_id, "pid": os.getpid(), "kind": kind, "stage": stage, **data}
        self._fh.write(json.dumps(rec, default=_jsonable) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


def read_events(path: Path) -> list:
    """Parse a run file, ignoring a partially written last line."""
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out
