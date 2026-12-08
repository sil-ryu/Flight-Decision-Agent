"""Results of the course training pipeline that the agent reuses at decision time.

The pipeline writes dataset/data/processed/course_artifacts.json. The agent reads two
entries if present: the learned Kalman noise parameters (Week 11) and the learned
evaluation-function weights for depth-limited game search (Week 4). The rest of the file
is a record of what was built and verified.
"""
from __future__ import annotations

import json

from .. import config as C

ARTIFACTS = C.PROCESSED / "course_artifacts.json"


def load_artifacts() -> dict:
    try:
        return json.loads(ARTIFACTS.read_text())
    except (OSError, ValueError):
        return {}


def save_artifacts(art: dict) -> None:
    tmp = ARTIFACTS.with_suffix(".tmp")
    tmp.write_text(json.dumps(art, indent=2, default=str))
    tmp.replace(ARTIFACTS)
