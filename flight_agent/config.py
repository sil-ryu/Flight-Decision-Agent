"""Project-wide configuration: paths, .env loading, domain constants.

Every number that is an *assumption* (not learned from the data) lives here so it
can be inspected, cited in the report and varied in sensitivity analysis (Week 12).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is optional at import time
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

ROOT = Path(__file__).resolve().parent.parent
if load_dotenv is not None:
    load_dotenv(ROOT / ".env")

DATASET = ROOT / "dataset" / "data"
RAW = DATASET / "raw"                      # the only input: files exactly as downloaded from IEM / OurAirports
PROCESSED = DATASET / "processed"          # created by flight_agent.data.build
METAR_DIR = RAW / "metar"                  # <STN>_metar_*.csv, one or more per station (e.g. one per winter)
TAF_DIR = RAW / "taf"                      # <ICAO>_taf_*.csv
PIREP_DIR = RAW / "pirep"                  # pireps_*.csv
AIRPORTS_FILE = RAW / "ourairports" / "airports.csv"
RUNWAYS_FILE = RAW / "ourairports" / "runways.csv"

STATIONS = ["KBOS", "KJFK", "KLGA", "KEWR", "KHPN", "KISP",
            "KBDL", "KPVD", "KORH", "KACK", "KMHT", "KALB"]

# Flight categories (FAA AIM 7-1-7) + BLM = below CAT I landing minimums (a subset of
# LIFR in which an approach may not even be started).  Index order = increasing severity.
CATEGORIES = ["VFR", "MVFR", "IFR", "LIFR", "BLM"]
CAT_INDEX = {c: i for i, c in enumerate(CATEGORIES)}

# Chronological train / test split (no look-ahead leakage).  Training = every winter in the data
# before TRAIN_END; test = [TRAIN_END, TEST_END).  The defaults are the headline split (test =
# Feb-Mar 2026).  Rolling-origin folds override them through the environment (hpc/rolling_origin.slurm),
# together with the output folders, so folds never overwrite each other's models or reports.
TRAIN_END = os.getenv("FLIGHT_TRAIN_END", "2026-02-01 00:00")
TEST_END = os.getenv("FLIGHT_TEST_END", "2026-04-01 00:00")
TRAIN_START = os.getenv("FLIGHT_TRAIN_START") or None   # optional: drop older data (learning curves)
MODEL_DIR = Path(os.getenv("FLIGHT_MODEL_DIR", str(PROCESSED)))       # fitted models + course artifacts
REPORTS = Path(os.getenv("FLIGHT_REPORTS_DIR", str(ROOT / "reports")))

# W12 hold calibration: training still fits the map (course_artifacts.json), but the agent applies it only
# when FLIGHT_HOLD_CALIBRATION=1.  Off by default: over five rolling-origin test winters the calibrated agent
# was not cheaper (uncalibrated -$157 per flight, CI [-384, 77]) and agreed less often with the hindsight
# oracle (-4.2 points, McNemar p < 0.001); see reports/rolling_origin/summary.md.
APPLY_HOLD_CALIBRATION = os.getenv("FLIGHT_HOLD_CALIBRATION", "0") == "1"
# W11 covariate hazard of the below-minimums state (w11_temporal/hazard.py): used by the semi-Markov agent
# when the model was adopted (held-out log-loss better than the age-only table); FLIGHT_COVARIATE_HAZARD=0
# switches it off (the age-only ablation).
APPLY_COVARIATE_HAZARD = os.getenv("FLIGHT_COVARIATE_HAZARD", "1") == "1"
# W10-11 partial pooling: per-airport weather transitions and duration hazards shrunk toward the pooled
# model (w11_temporal/pooling.py).  Off by default: the forecasts improve slightly held out, but decisions do
# not (one shared model was $36 per flight cheaper over the rolling folds, reports/pooling_eval/summary.md).
# FLIGHT_POOLING=1 uses the airport models when fitted and adopted.
APPLY_POOLING = os.getenv("FLIGHT_POOLING", "0") == "1"

# W10-11 conditioned transitions: the 15-min transition rows tilted by dew point, trends, precipitation
# and hour (w11_temporal/ordered_logit.py).  Off by default: it predicts the next 15 minutes better in every
# held-out winter, but the agent's full 2-hour forecast got worse in 4 of 6 test folds and decisions did not
# improve (reports/tilt_eval/summary.md).  FLIGHT_ORDERED_LOGIT=1 switches it on.
APPLY_TRANSITION_TILT = os.getenv("FLIGHT_ORDERED_LOGIT", "0") == "1"

# W3/W12 policy tuning: risk tolerance and planning hold penalty chosen on training flights
# (evaluation/policy_tuning.py), applied only if the one-standard-error rule moved them off the defaults.
APPLY_POLICY_TUNING = os.getenv("FLIGHT_POLICY_TUNING", "1") == "1"

# The archive holds winters only (Nov-Mar); April-October are gaps with no reports.
SEASON_MONTHS = (11, 12, 1, 2, 3)


def winter_of(t) -> int:
    """November year of the winter a timestamp belongs to (Feb 2026 -> 2025)."""
    return t.year if t.month >= 7 else t.year - 1

# CAT I ILS approach minimums used as "can the aircraft land" threshold
MIN_CEILING_FT = 200
MIN_VIS_SM = 0.5
# Alternate minimums (standard 600-2 / 800-2 simplified to 600 ft / 2 SM)
ALT_MIN_CEILING_FT = 600
ALT_MIN_VIS_SM = 2.0
# 1-2-3 rule (14 CFR 91.169): alternate required if, from 1 h before to 1 h after
# ETA, forecast ceiling < 2000 ft or visibility < 3 SM.
RULE123_CEILING_FT = 2000
RULE123_VIS_SM = 3.0


@dataclass
class CostModel:
    """Monetary consequences (USD). Defaults are order-of-magnitude industry figures:
    A4A puts the direct cost of aircraft block time near $100/min; published
    narrow-body diversion estimates range $10k-$100k+.  They are assumptions,
    stated so that Week-12 sensitivity analysis can vary them."""
    airborne_per_min: float = 100.0      # fuel + crew + maintenance per airborne minute
    delay_per_min: float = 75.0          # passenger / schedule delay cost per minute late
    diversion_fixed: float = 35_000.0    # re-accommodation, repositioning, crew duty
    missed_approach: float = 1_500.0     # extra fuel/ATC for a go-around (plus its time)
    second_diversion: float = 60_000.0   # alternate also unusable -> second diversion
    emergency: float = 2_000_000.0       # landing below final reserve: safety value placeholder
    risk_tolerance: float = 150_000.0    # R in exponential utility; inf -> risk neutral
    hold_penalty_per_min: float = 0.0    # planning only: extra $ per planned holding minute (never scored)


@dataclass
class AgentConfig:
    hold_step_min: int = 15              # decision epoch length while holding
    missed_approach_min: int = 12        # time consumed by a missed approach + re-sequence
    cruise_speed_kt: float = 300.0       # diversion cruise speed
    required_runway_ft: int = 6000       # aircraft performance requirement
    max_leg_nm: float = 150.0            # airway-leg length when building the route graph
    pirep_radius_nm: float = 50.0
    pirep_window_h: float = 2.0
    pirep_max_alt_ft: float = 12_000     # hazards that matter for approach / hold
    hmm_obs_accuracy: float = 0.97       # METAR treated as a near-perfect sensor
    laplace_alpha: float = 1.0           # Laplace smoothing for learned CPTs
    costs: CostModel = field(default_factory=CostModel)


JEV_DEFAULT_URL = "https://api.typesafe.ai"      # TypeSafe System One API (official docs)
JEV_DEFAULT_MODEL = "jev-latest"


def _env_or(name: str, default: str) -> str:
    """Environment value, or the default when unset or still a placeholder."""
    v = (os.getenv(name) or "").strip()
    return default if (not v or "your-" in v) else v


def _jev_base_url() -> str:
    url = _env_or("JEV_BASE_URL", JEV_DEFAULT_URL).rstrip("/")
    return url[:-3] if url.endswith("/v1") else url          # the client adds /v1/...


@dataclass
class LLMConfig:
    """JEV decision model (TypeSafe System One API). Only the key is required: the base URL
    defaults to https://api.typesafe.ai and the model to jev-latest. JEV_API_KEY or the
    vendor's TYPESAFE_API_KEY are both accepted."""
    api_key: str = field(default_factory=lambda: (os.getenv("JEV_API_KEY") or os.getenv("TYPESAFE_API_KEY") or "").strip())
    base_url: str = field(default_factory=_jev_base_url)
    model: str = field(default_factory=lambda: _env_or("JEV_MODEL", JEV_DEFAULT_MODEL))
    timeout_s: float = field(default_factory=lambda: float(_env_or("JEV_TIMEOUT", "30")))

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and "your-" not in self.api_key)
