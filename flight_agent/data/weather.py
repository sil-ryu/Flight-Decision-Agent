"""Pure weather helpers: flight category, ceiling, precipitation class, PIREP severity."""
from __future__ import annotations

import math
import re
from typing import Iterable, Optional

from ..config import (ALT_MIN_CEILING_FT, ALT_MIN_VIS_SM, CATEGORIES,
                      MIN_CEILING_FT, MIN_VIS_SM)

UNLIMITED_CEILING = 99_999.0
CEILING_COVERS = {"BKN", "OVC", "VV"}
PRECIP_CLASSES = ["none", "rain", "snow", "freezing"]


def ceiling_ft(covers: Iterable[Optional[str]], heights: Iterable[Optional[float]]) -> float:
    """Ceiling = lowest broken/overcast layer or vertical visibility."""
    best = UNLIMITED_CEILING
    for c, h in zip(covers, heights):
        if c is None or (isinstance(c, float) and math.isnan(c)):
            continue
        if str(c).strip() in CEILING_COVERS and h is not None and not _nan(h):
            best = min(best, float(h))
    return best


def flight_category(ceiling: float, vis_sm: float) -> int:
    """FAA flight category index: 0 VFR, 1 MVFR, 2 IFR, 3 LIFR."""
    if _nan(vis_sm):
        vis_sm = 10.0
    if _nan(ceiling):
        ceiling = UNLIMITED_CEILING
    if ceiling < 500 or vis_sm < 1:
        return 3
    if ceiling < 1000 or vis_sm < 3:
        return 2
    if ceiling <= 3000 or vis_sm <= 5:
        return 1
    return 0


def state_category(ceiling: float, vis_sm: float) -> int:
    """Planning state: FAA category, with 4 = BLM when below CAT I minimums."""
    return 4 if below_minimums(ceiling, vis_sm) else flight_category(ceiling, vis_sm)


def category_name(idx: int) -> str:
    return CATEGORIES[int(idx)]


def below_minimums(ceiling: float, vis_sm: float) -> bool:
    """True when below CAT I ILS minimums (200 ft / 1/2 SM): an approach must be missed."""
    vis_sm = 10.0 if _nan(vis_sm) else vis_sm
    ceiling = UNLIMITED_CEILING if _nan(ceiling) else ceiling
    return ceiling < MIN_CEILING_FT or vis_sm < MIN_VIS_SM


def meets_alternate_minimums(ceiling: float, vis_sm: float) -> bool:
    vis_sm = 10.0 if _nan(vis_sm) else vis_sm
    ceiling = UNLIMITED_CEILING if _nan(ceiling) else ceiling
    return ceiling >= ALT_MIN_CEILING_FT and vis_sm >= ALT_MIN_VIS_SM


_FREEZING = re.compile(r"FZRA|FZDZ|PL")
_SNOW = re.compile(r"SN|SG|GS|GR")
_RAIN = re.compile(r"RA|DZ")


def precip_class(wxcodes: Optional[str]) -> int:
    """0 none, 1 rain, 2 snow, 3 freezing.  BLSN (blowing snow) is not precipitation,
    FZFG (freezing fog) is an obscuration, not freezing precipitation."""
    if not wxcodes or _nan(wxcodes):
        return 0
    tokens = [t for t in str(wxcodes).split() if not t.startswith("BL") and t not in ("FZFG",)]
    s = " ".join(tokens)
    if _FREEZING.search(s):
        return 3
    if _SNOW.search(s):
        return 2
    if _RAIN.search(s):
        return 1
    return 0


def severity(text: Optional[str]) -> float:
    """PIREP icing / turbulence intensity: 0 none, 1 light, 2 moderate, 3 severe."""
    if text is None or _nan(text):
        return float("nan")
    t = str(text).upper()
    if t in ("NONE", ""):
        return float("nan")
    if "SEV" in t or "EXTM" in t or "EXTREME" in t:
        return 3.0
    if "MOD" in t:
        return 2.0
    if any(k in t for k in ("LGT", "LT ", "LIGHT", "TRACE", "TRC", "LT")):
        return 1.0
    if "NEG" in t or "SMOOTH" in t or "SMTH" in t:
        return 0.0
    return 1.0


def haversine_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_nm = 3440.065
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r_nm * math.asin(math.sqrt(a))


def _nan(x) -> bool:
    try:
        return x is None or (isinstance(x, float) and math.isnan(x))
    except TypeError:
        return False
