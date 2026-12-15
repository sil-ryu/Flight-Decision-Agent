"""Plain-language labels for the US METAR and TAF groups shown in the dashboard."""

import re


REPORT_LABELS = {
    "METAR": "Routine airport weather observation",
    "SPECI": "Special airport weather observation",
    "TAF": "Airport weather forecast",
    "COR": "Corrected report",
    "AMD NOT SKED": "Forecast amendments are not scheduled",
    "AMD": "Amended forecast",
    "AUTO": "Automated observation",
    "NIL": "Report unavailable",
    "TEMPO": "Temporary conditions during the indicated period",
    "BECMG": "Conditions change during the indicated period",
    "NSW": "No significant weather",
    "SKC": "Clear sky",
    "CLR": "No clouds detected below 12,000 ft by the automated station",
    "RMK": "Start of supplemental remarks",
    "=": "End of report",
}

REMARK_LABELS = {
    "AO1": "Automated station without a precipitation type sensor",
    "AO2": "Automated station with a precipitation type sensor",
    "PRESFR": "Pressure falling rapidly",
    "PRESRR": "Pressure rising rapidly",
    "SLPNO": "Sea-level pressure unavailable",
    "$": "Weather station maintenance needed",
}

WEATHER = {
    "DZ": "drizzle", "RA": "rain", "SN": "snow", "SG": "snow grains",
    "IC": "ice crystals", "PL": "ice pellets", "GR": "hail", "GS": "small hail or snow pellets",
    "UP": "unknown precipitation", "BR": "mist", "FG": "fog", "FU": "smoke",
    "VA": "volcanic ash", "DU": "widespread dust", "SA": "sand", "HZ": "haze",
    "PY": "spray", "PO": "dust or sand whirls", "SQ": "squalls", "FC": "funnel cloud",
    "SS": "sandstorm", "DS": "duststorm",
}
DESCRIPTORS = {
    "MI": "shallow", "PR": "partial", "BC": "patches of", "DR": "low drifting",
    "BL": "blowing", "SH": "showers of", "TS": "thunderstorm with", "FZ": "freezing",
}
CLOUDS = {"FEW": "Few clouds", "SCT": "Scattered clouds", "BKN": "Broken cloud layer", "OVC": "Overcast"}
CLOUD_TYPES = {"CB": "cumulonimbus", "TCU": "towering cumulus"}
LIMITS = {"M": "less than ", "P": "more than ", "": ""}
INTENSITY = {"+": "heavy ", "-": "light ", "": ""}


def _utc(day: str, hour: str, minute: str = "00") -> str:
    return f"{hour}:{minute} UTC on day {int(day)}"


def _wind(direction: str, speed: str, gust: str | None = None) -> str:
    if direction == "000" and int(speed) == 0:
        return "Calm wind"
    bearing = "Variable wind" if direction == "VRB" else f"Wind from {int(direction)}° true"
    gust_text = f", gusting to {int(gust)} kt" if gust else ""
    return f"{bearing} at {int(speed)} kt{gust_text}"


def _visibility(limit: str, distance: str) -> str:
    unit = "statute mile" if distance == "1" else "statute miles"
    return f"{LIMITS[limit]}{distance} {unit}"


def _runway_range(runway: str, low_limit: str, low: str, high_limit: str | None, high: str | None) -> str:
    distance = f"{LIMITS[low_limit]}{int(low):,}"
    if high:
        distance += f" to {LIMITS[high_limit]}{int(high):,}"
    return f"Runway {runway} visual range of {distance} ft"


def _cloud(cover: str, height: str, cloud_type: str | None) -> str:
    kind = f" ({CLOUD_TYPES[cloud_type]})" if cloud_type else ""
    return f"{CLOUDS[cover]} at {int(height) * 100:,} ft above the airport{kind}"


def _temperature(value: str) -> int:
    return int(value.replace("M", "-"))


def _precise_temperature(sign: str, value: str) -> str:
    return f"{'-' if sign == '1' else ''}{int(value) / 10:.1f}°C"


def _precipitation(amount: str, period: str) -> str:
    depth = f"{int(amount) / 100:.2f} in" if int(amount) else "a trace"
    return f"Precipitation {period} amounted to {depth} of liquid equivalent"


def _weather(prefix: str, descriptor: str | None, phenomena: str) -> str:
    if not phenomena:
        weather = {"TS": "thunderstorm", "SH": "showers"}[descriptor]
    elif prefix == "+" and phenomena == "FC":
        return "Tornado or waterspout"
    else:
        weather = " and ".join(WEATHER[phenomena[i:i + 2]] for i in range(0, len(phenomena), 2))
        if descriptor:
            weather = f"{DESCRIPTORS[descriptor]} {weather}"
    if prefix == "VC":
        return f"{weather.capitalize()} in the vicinity"
    return f"{INTENSITY[prefix]}{weather}".capitalize()


SM = r"([MP]?)((?:\d+ )?\d+/\d+|\d+)SM"
PHENOMENA = "|".join(WEATHER)
BODY_PATTERNS = (
    (r"(K[A-Z]{3})", lambda station: f"Airport identifier {station}"),
    (r"(\d{2})(\d{2})(\d{2})Z", _utc),
    (r"FM(\d{2})(\d{2})(\d{2})", lambda *time: f"New prevailing forecast from {_utc(*time)}"),
    (r"(\d{2})(\d{2})/(\d{2})(\d{2})",
     lambda d1, h1, d2, h2: f"From {_utc(d1, h1)} through {_utc(d2, h2)}"),
    (r"PROB(30|40)", lambda probability: f"{probability}% chance of the indicated conditions"),
    (r"(\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?KT", _wind),
    (r"(\d{3})V(\d{3})", lambda low, high: f"Wind direction varies from {int(low)}° to {int(high)}° true"),
    (r"WS(\d{3})/(\d{3})(\d{2,3})(?:G(\d{2,3}))?KT",
     lambda h, *wind: f"Low-level wind shear at {int(h) * 100:,} ft above the airport. {_wind(*wind)} at that height."),
    (SM, lambda *distance: f"Visibility of {_visibility(*distance)}"),
    (r"R(\d{2}[LCR]?)/([MP]?)(\d{4})(?:V([MP]?)(\d{4}))?FT", _runway_range),
    (r"(FEW|SCT|BKN|OVC)(\d{3})(CB|TCU)?", _cloud),
    (r"VV(\d{3})", lambda height: f"Vertical visibility of {int(height) * 100:,} ft into the obscured sky"),
    (r"(M?\d{2})/", lambda value: f"Temperature {_temperature(value)}°C with dew point unavailable"),
    (r"(M?\d{2})/(M?\d{2})", lambda t, d: f"Temperature {_temperature(t)}°C and dew point {_temperature(d)}°C"),
    (r"A(\d{4})", lambda pressure: f"Altimeter setting of {int(pressure) / 100:.2f} inHg"),
    (r"([+-]|VC)?(TS|SH)", lambda prefix, descriptor: _weather(prefix or "", descriptor, "")),
    (rf"([+-]|VC)?({'|'.join(DESCRIPTORS)})?((?:{PHENOMENA}){{1,3}})",
     lambda prefix, descriptor, weather: _weather(prefix or "", descriptor, weather)),
)
REMARK_PATTERNS = (
    (r"PK WND (\d{3})(\d{2,3})/(\d{2})?(\d{2})",
     lambda d, s, h, m: f"Peak wind from {int(d)}° true at {int(s)} kt"
     + (f" at {h}:{m} UTC" if h else f" at minute {m} of the observation hour")),
    (r"SLP(\d{3})", lambda pressure: f"Sea-level pressure of {(1000 if int(pressure) < 500 else 900) + int(pressure) / 10:.1f} hPa"),
    (r"P(\d{4})", lambda amount: _precipitation(amount, "since the last routine observation")),
    (r"6(\d{4})", lambda amount: _precipitation(amount, "over the station's 3- or 6-hour reporting period")),
    (r"7(\d{4})", lambda amount: _precipitation(amount, "over the past 24 hours")),
    (r"T([01])(\d{3})(?:([01])(\d{3}))?",
     lambda ts, t, ds, d: f"Precise temperature {_precise_temperature(ts, t)}"
     + (f" and dew point {_precise_temperature(ds, d)}" if d else "")),
)


def _rules(labels, patterns):
    label_patterns = [(f"({re.escape(code)})", labels.__getitem__) for code in labels]
    return tuple((re.compile(rf"{pattern}(?= |$)"), describe)
                 for pattern, describe in (*label_patterns, *patterns))


BODY_RULES = _rules(REPORT_LABELS, BODY_PATTERNS)
REMARK_RULES = _rules(REMARK_LABELS | {"=": REPORT_LABELS["="]}, REMARK_PATTERNS)


def explain_report(report: str) -> list[tuple[str, str]]:
    """Return groups in report order, keeping unrecognized archive entries visible."""
    remaining = " ".join(report.replace("=", " = ").split())
    rows = []
    rules = BODY_RULES
    while remaining:
        for pattern, describe in rules:
            match = pattern.match(remaining)
            if match:
                code = match[0]
                rows.append((code, describe(*match.groups())))
                remaining = remaining[match.end():].lstrip()
                if code == "RMK":
                    rules = REMARK_RULES
                break
        else:
            code, _, remaining = remaining.partition(" ")
            rows.append((code, "No plain-language explanation available for this code"))
    return rows
