"""Week 9 - Ontology: a shared vocabulary with rules about its meaning.

"Cheddar is a kind of cheese" becomes "FZRA is a kind of FreezingPrecipitation, which is a
kind of IcingHazard".  A search for "icing" therefore finds a METAR that only says FZRA -
the inference follows two kind_of arrows, exactly like the toastie -> cheddar -> cheese
example.  "kind_of" is kept separate from relations such as "reported_at" or "near":
being near an icing airport does not make an airport an icing hazard.
"""
from __future__ import annotations

from typing import Dict, List, Set

KIND_OF: Dict[str, str] = {
    # precipitation
    "FZRA": "FreezingPrecipitation", "FZDZ": "FreezingPrecipitation", "PL": "FreezingPrecipitation",
    "FreezingPrecipitation": "IcingHazard",
    "SN": "FrozenPrecipitation", "SG": "FrozenPrecipitation", "GS": "FrozenPrecipitation",
    "GR": "FrozenPrecipitation",
    "FrozenPrecipitation": "RunwayContaminationHazard",
    "RA": "LiquidPrecipitation", "DZ": "LiquidPrecipitation",
    "LiquidPrecipitation": "Precipitation",
    # obscurations
    "FG": "Obscuration", "FZFG": "Obscuration", "BR": "Obscuration", "HZ": "Obscuration",
    "BLSN": "Obscuration", "FU": "Obscuration", "VV": "Obscuration",
    "Obscuration": "VisibilityHazard",
    # convection / wind
    "TS": "Convection", "Convection": "SevereHazard",
    "WS": "WindShear", "LLWS": "WindShear", "WindShear": "WindHazard",
    "StrongCrosswind": "WindHazard",
    # PIREP hazards
    "SevereIcing": "IcingHazard", "ModerateIcing": "IcingHazard", "LightIcing": "IcingHazard",
    "SevereTurbulence": "TurbulenceHazard", "ModerateTurbulence": "TurbulenceHazard",
    # hazard classes
    "IcingHazard": "Hazard", "RunwayContaminationHazard": "Hazard", "VisibilityHazard": "Hazard",
    "WindHazard": "Hazard", "TurbulenceHazard": "Hazard", "SevereHazard": "Hazard",
    # flight categories
    "BLM": "LIFR", "LIFR": "InstrumentConditions", "IFR": "InstrumentConditions",
    "MVFR": "VisualConditions", "VFR": "VisualConditions",
}

# phenomena that make an airport unusable as an ALTERNATE (severe)
SEVERE: Set[str] = {"FreezingPrecipitation", "SevereIcing", "Convection"}


def ancestors(concept: str) -> List[str]:
    out, c = [], concept
    while c in KIND_OF:
        c = KIND_OF[c]
        out.append(c)
    return out


def is_a(concept: str, category: str) -> bool:
    return concept == category or category in ancestors(concept)


def phenomena_from_wxcodes(wxcodes) -> List[str]:
    """'-FZRA BR' -> ['FZRA', 'BR'];  '+SN FZFG' -> ['SN', 'FZFG'];  'RASN' -> ['RA', 'SN']."""
    if not wxcodes or (isinstance(wxcodes, float)):
        return []
    out = []
    for tok in str(wxcodes).split():
        t = tok.lstrip("+-").replace("VC", "")
        if t in KIND_OF:
            out.append(t)
            continue
        if t.startswith("FZ") and t[2:4] in ("RA", "DZ", "FG"):
            out.append(t[:4])
            t = t[4:]
        elif t.startswith(("BL", "SH", "DR", "TS", "MI", "BC", "PR")):
            if t.startswith(("BL", "TS")) and t[:4] in KIND_OF:
                out.append(t[:4])
            if t.startswith("TS"):
                out.append("TS")
            t = t[2:]
        for i in range(0, len(t), 2):
            code = t[i:i + 2]
            if code in KIND_OF:
                out.append(code)
    return list(dict.fromkeys(out))


def severity_concept(kind: str, level: float) -> str:
    if level != level or level < 1:
        return ""
    name = {1: "Light", 2: "Moderate", 3: "Severe"}[int(min(level, 3))]
    return f"{name}{kind}"
