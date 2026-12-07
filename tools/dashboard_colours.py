"""Colours used by the dashboard pages and their chart specs, in one place.

Nothing else in ``tools/`` hard-codes a colour. Ramps run light to dark.

* The damage reds come from ``assets/impact_risk_colours.json`` (crc-viz's
  ``IMPACT_RISK_COLOURS``), the ramp the map uses for damage and risk.
* The hazard ramps are copied from crc-viz's ``HAZARD_COLOURS``
  (``src/maps/crc-map/crc-defaults.ts``): heat and fire share one ramp, rain uses the
  default blue, and hurricane wind is the "cyclone" family.
* ``THEME`` is the page itself: text, borders, cards and badges.
"""

from __future__ import annotations

import json
from pathlib import Path

_IMPACT_FILE = (
    Path(__file__).resolve().parents[1] / "assets" / "impact_risk_colours.json"
)

# Damage and risk: pale peach to dark red, as on the map.
IMPACT_REDS: list[str] = list(
    json.loads(_IMPACT_FILE.read_text(encoding="utf-8")).values()
)
RED_EARLY, RED_LATE = IMPACT_REDS[2], IMPACT_REDS[8]

# Hazard families (crc-viz HAZARD_COLOURS).
HEAT_FIRE = [
    "#F2E5D9",
    "#F6BD98",
    "#EF834D",
    "#EC5C27",
    "#CE3812",
    "#A72511",
    "#81160E",
]
WATER_BLUE = [
    "#C4DFEE",
    "#6DAED5",
    "#4A98C9",
    "#2F7FBC",
    "#1764AB",
    "#094A91",
    "#08306B",
]
CYCLONE_TAUPE = [
    "#E4DFDD",
    "#C3B4AC",
    "#A99489",
    "#8E7467",
    "#766156",
    "#5F4D45",
    "#4C382F",
]

# Climate Risk Commons website theme (the :root variables in https://climateriskcommons.org/assets/crc.css).
# Used for switches that do not stand for a hazard or damage; data colours stay on the ramps above.
CRC_THEME = {
    "green": "#1E6B47",
    "green-dark": "#134A31",
    "mint": "#9FD3B5",
    "mint-bg": "#E9F1EB",
    "forest": "#13251C",
    "paper": "#F6F2EA",
    "card": "#FFFDF8",
    "ink": "#1B1F1C",
    "line": "#E2DBCD",
    "highlight": "#FFE9A8",
}

# Colour of a switch button when it is on. Dark enough for white text (about 4.5:1 or better).
SWITCH_ON = {
    "heat": HEAT_FIRE[4],
    "fire": HEAT_FIRE[6],
    "water": WATER_BLUE[4],
    "cyclone": CYCLONE_TAUPE[4],
    "damage": IMPACT_REDS[8],
    "period": CRC_THEME["green"],
    "dry": HEAT_FIRE[4],  # farm: dry days and dry spells (rain uses "water")
}

# Slope chart lines: a site that climbs the exposure ranking, drops down it, or stays put.
# crc-viz's heat/fire orange and default water blue: an orange and a blue stay apart for
# red-green colour blindness, and both have about 5:1 contrast or better as text on white. The
# arrows in the labels carry the meaning without colour as well.
RANK_UP = HEAT_FIRE[4]
RANK_DOWN = WATER_BLUE[4]
RANK_SAME = "#9E9FA2"  # crc-viz's neutrals-mid-gray

# One colour per company hazard, mid-ramp so it reads on white.
HAZARD_COLOUR = {"cyclone": CYCLONE_TAUPE[4], "rx1day": WATER_BLUE[3]}

MEASURED_PAST = "#7a7a7a"  # the weather station's measured past, drawn dashed

# The page itself.
THEME = {
    "ink": "#1b2430",
    "muted": "#5b6675",
    "line": "#dfe4ea",
    "card": "#ffffff",
    "bg": "#f4f6f9",
    "accent": CRC_THEME["green"],
    "on-accent": "#ffffff",
    "soft": CRC_THEME["mint-bg"],
    "badge-ink": CRC_THEME["green-dark"],
    "warn-bg": "#fff3d6",
    "warn-ink": "#7a5200",
    "problem-bg": "#fff3f0",
    "problem-line": "#cc5b38",
    "problem-ink": "#67000d",
}


def css_vars() -> str:
    """The THEME as a ``:root`` block of CSS custom properties."""
    body = " ".join(f"--{name}:{value};" for name, value in THEME.items())
    return f":root {{ {body} }}"
